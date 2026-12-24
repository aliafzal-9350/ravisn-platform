<?php

use App\Models\AuditLog;
use App\Models\Campaign;
use App\Models\CampaignRecipient;
use App\Models\ChannelIdentity;
use App\Models\Contact;
use App\Models\KnowledgeBase;
use App\Models\KnowledgeChunk;
use App\Models\Message;
use App\Models\MessageTemplate;
use App\Models\Tenant;
use App\Models\Thread;
use App\Models\User;
use App\Models\WhatsappAccount;
use App\Services\WhatsApp\WebhookHandler;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Storage;

beforeEach(function () {
    $this->tenant = Tenant::factory()->create();
    $this->admin = User::factory()->create(['tenant_id' => $this->tenant->id]);
    $this->channel = ChannelIdentity::create([
        'tenant_id' => $this->tenant->id, 'channel_type' => 'whatsapp', 'external_id' => 'phone-'.uniqid(), 'account_name' => 'Shop', 'webhook_verify_token' => 'v', 'access_token' => 'token', 'is_active' => true,
    ]);
});

function conversation(object $test, array $thread = [], array $message = []): Message
{
    $contact = Contact::create(['tenant_id' => $test->tenant->id, 'phone_number' => '92300'.random_int(1000000, 9999999)]);
    $thread = Thread::create(['contact_id' => $contact->id, 'channel_identity_id' => $test->channel->id, 'channel_type' => 'whatsapp', 'status' => 'open', 'bot_active' => true, ...$thread]);
    $created = $message['created_at'] ?? now();
    $row = Message::create(['thread_id' => $thread->id, 'contact_id' => $contact->id, 'direction' => 'inbound', 'channel_type' => 'whatsapp', 'message_type' => 'text', 'content' => 'hi', ...$message]);
    DB::table('messages')->where('id', $row->id)->update(['created_at' => $created]);

    return $row->fresh();
}

// --- Data that is past its keeping time ---------------------------------------------------------------------

test('raw webhook data goes after 90 days and the conversation stays', function () {
    $old = conversation($this, message: ['raw_payload' => ['from' => '923001234567', 'transcript' => 'salam'], 'created_at' => now()->subDays(91)]);
    $new = conversation($this, message: ['raw_payload' => ['from' => '923001234567'], 'created_at' => now()->subDays(89)]);
    $reply = conversation($this, message: ['direction' => 'outbound', 'raw_payload' => ['telemetry' => ['model' => 'x']], 'created_at' => now()->subDays(91)]);

    $this->artisan('data:delete-old')->assertSuccessful();

    expect($old->fresh()->raw_payload)->toEqual(['transcript' => 'salam', 'raw_deleted' => true])
        ->and($old->fresh()->content)->toBe('hi')
        ->and($new->fresh()->raw_payload)->toHaveKey('from')
        ->and($reply->fresh()->raw_payload['telemetry']['model'])->toBe('x');
});

test('voice recordings go after 30 days, their transcript and other files stay', function () {
    config(['services.meta.media_disk' => 'local']);
    Storage::fake('local');
    foreach (['old.ogg', 'new.ogg', 'photo.jpg', 'kb-uploads/left.pdf'] as $file) {
        Storage::disk('local')->put($file, 'x');
    }
    touch(Storage::disk('local')->path('kb-uploads/left.pdf'), now()->subDays(8)->getTimestamp());
    $old = conversation($this, message: ['message_type' => 'audio', 'media_path' => 'old.ogg', 'media_url' => 'm', 'transcript' => 'kurta?', 'created_at' => now()->subDays(31)]);
    $new = conversation($this, message: ['message_type' => 'audio', 'media_path' => 'new.ogg', 'created_at' => now()->subDays(29)]);
    conversation($this, message: ['message_type' => 'image', 'media_path' => 'photo.jpg', 'created_at' => now()->subDays(31)]);

    $this->artisan('data:delete-old')->assertSuccessful();

    expect(Storage::disk('local')->allFiles())->toEqualCanonicalizing(['new.ogg', 'photo.jpg'])
        ->and($old->fresh()->insight())->toMatchArray(['whisper_transcript' => 'kurta?', 'media_deleted' => true])
        ->and($new->fresh()->insight()['media_deleted'])->toBeFalse();
});

// --- Changing the embedding model ---------------------------------------------------------------------------

test('documents of an earlier embedding model are indexed again', function () {
    $base = KnowledgeBase::create(['tenant_id' => (string) $this->tenant->id, 'name' => 'KB', 'embedding_model' => 'text-embedding-3-small', 'dimension' => 1536]);
    $old = KnowledgeChunk::create(['knowledge_base_id' => $base->id, 'content' => 'old', 'metadata' => ['title' => 'A']]);
    $current = KnowledgeChunk::create(['knowledge_base_id' => $base->id, 'content' => 'current', 'metadata' => ['embedding_model' => 'gemini-embedding-2']]);
    $sent = [];
    Http::fake(['*/knowledge/embed-batch' => function ($request) use (&$sent) {
        $sent[] = $request['texts'];

        return Http::response(['embeddings' => array_map(fn () => array_fill(0, 1536, 0.5), $request['texts']), 'model' => 'gemini-embedding-2']);
    }]);

    $this->artisan('knowledge:reembed')->assertSuccessful();

    expect($sent)->toBe([['model check'], ['old']])
        ->and($old->fresh()->metadata)->toEqual(['title' => 'A', 'embedding_model' => 'gemini-embedding-2'])
        ->and(DB::table('knowledge_chunks')->where('id', $old->id)->value('embedding'))->toStartWith('[0.5,')
        ->and(DB::table('knowledge_chunks')->where('id', $current->id)->value('embedding'))->toBeNull();
});

// --- Test message before a campaign -------------------------------------------------------------------------

function campaign(object $test, array $overrides = []): Campaign
{
    $account = WhatsappAccount::create(['tenant_id' => $test->tenant->id, 'phone_number_id' => 'p-'.uniqid(), 'access_token' => 'token', 'status' => 'active']);
    $template = MessageTemplate::create(['tenant_id' => $test->tenant->id, 'whatsapp_account_id' => $account->id, 'name' => 'eid', 'language' => 'en', 'category' => 'MARKETING',
        'status' => 'approved', 'components' => [['type' => 'BODY', 'text' => 'Salam {{1}}!']]]);

    return Campaign::create(['tenant_id' => $test->tenant->id, 'whatsapp_account_id' => $account->id, 'message_template_id' => $template->id, 'message_type' => 'template',
        'name' => 'Eid', 'status' => 'draft', 'total_recipients' => 1, 'opt_in_confirmed_at' => now(), ...$overrides]);
}

test('a test message looks like the first customer\'s and counts nowhere', function () {
    Http::fake(['graph.facebook.com/*' => Http::response(['messages' => [['id' => 'wamid.1']]])]);
    $campaign = campaign($this);
    CampaignRecipient::create(['campaign_id' => $campaign->id, 'phone_number' => '923009999999', 'template_variables' => ['Ayesha'], 'status' => 'pending']);

    $this->actingAs($this->admin)->postJson("/dashboard/campaigns/{$campaign->id}/test", ['phone_number' => '0300 1234567'])->assertOk();

    Http::assertSent(fn ($request) => $request['to'] === '923001234567' && $request['template']['components'][0]['parameters'][0]['text'] === 'Ayesha');
    expect($campaign->fresh())->status->toBe('draft')->sent_count->toBe(0)
        ->and(AuditLog::where('event', 'campaign.tested')->count())->toBe(1);
});

test('a test message is refused with the reason', function () {
    Http::fake(['graph.facebook.com/*' => Http::response(['error' => ['message' => 'Template paused']], 400)]);
    $campaign = campaign($this);
    Contact::create(['tenant_id' => $this->tenant->id, 'phone_number' => '+923007777777', 'opted_out' => true]);
    $this->actingAs($this->admin);

    $this->postJson("/dashboard/campaigns/{$campaign->id}/test", ['phone_number' => 'abc'])->assertStatus(422);
    $this->postJson("/dashboard/campaigns/{$campaign->id}/test", ['phone_number' => '03007777777'])->assertStatus(422)->assertJsonPath('message', 'This number has opted out of messages.');
    Http::assertNothingSent();
    $this->postJson("/dashboard/campaigns/{$campaign->id}/test", ['phone_number' => '03001234567'])->assertStatus(422)->assertJsonPath('message', 'WhatsApp refused the message: Template paused');

    $stranger = User::factory()->create(['tenant_id' => Tenant::factory()->create()->id]);
    $this->actingAs($stranger)->postJson("/dashboard/campaigns/{$campaign->id}/test", ['phone_number' => '03001234567'])->assertForbidden();
});

// --- Delivery receipts --------------------------------------------------------------------------------------

test('receipts move the counters without counting all recipients again', function () {
    $campaign = campaign($this, ['status' => 'processing', 'total_recipients' => 3, 'sent_count' => 2]);
    foreach (['a', 'b'] as $id) {
        CampaignRecipient::create(['campaign_id' => $campaign->id, 'phone_number' => '92300111111'.ord($id), 'whatsapp_message_id' => $id, 'status' => 'sent']);
    }
    $update = new ReflectionMethod(WebhookHandler::class, 'updateRecipientStatus');
    $receive = fn (string $id, string $status) => $update->invoke(app(WebhookHandler::class), CampaignRecipient::firstWhere('whatsapp_message_id', $id), $status, null);

    $queries = [];
    DB::listen(function ($query) use (&$queries) {
        $queries[] = $query->sql;
    });
    foreach ([['a', 'read'], ['a', 'delivered'], ['a', 'read'], ['b', 'delivered'], ['b', 'failed']] as [$id, $status]) {
        $receive($id, $status);
    }

    expect($campaign->fresh())->sent_count->toBe(1)->delivered_count->toBe(1)->read_count->toBe(1)->failed_count->toBe(1)
        ->and(array_filter($queries, fn ($sql) => str_contains($sql, 'count(*)')))->toBe([]);
});

test('two receipts at the same moment are both counted right', function () {
    $campaign = campaign($this, ['status' => 'processing', 'total_recipients' => 5, 'sent_count' => 1]);
    CampaignRecipient::create(['campaign_id' => $campaign->id, 'phone_number' => '923001111111', 'whatsapp_message_id' => 'a', 'status' => 'sent']);
    $update = new ReflectionMethod(WebhookHandler::class, 'updateRecipientStatus');
    // Both workers read "sent" before either has written.
    [$first, $second] = [CampaignRecipient::firstWhere('whatsapp_message_id', 'a'), CampaignRecipient::firstWhere('whatsapp_message_id', 'a')];

    $update->invoke(app(WebhookHandler::class), $first, 'read', null);
    $update->invoke(app(WebhookHandler::class), $second, 'delivered', null);

    expect($campaign->fresh())->sent_count->toBe(1)->delivered_count->toBe(1)->read_count->toBe(1)
        ->and($first->fresh()->status)->toBe('read');
});

// --- Inbox and contacts -------------------------------------------------------------------------------------

test('conversations that wait for a person come first', function () {
    conversation($this, ['last_message_at' => now()]);
    $waiting = conversation($this, ['last_message_at' => now()->subDay(), 'status' => 'human_takeover', 'bot_active' => false]);

    $this->actingAs($this->admin)->getJson('/api/v1/inbox')->assertOk()->assertJsonPath('data.0.id', $waiting->thread_id);
});

test('a business has one contact per number, however it is written', function () {
    $this->actingAs($this->admin);
    $contact = ['name' => 'Ayesha', 'email' => null, 'notes' => null];

    $this->post('/dashboard/contacts', [...$contact, 'phone' => '0300 1234567'])->assertSessionHasNoErrors();
    $this->post('/dashboard/contacts', [...$contact, 'phone' => '+92 300 1234567'])->assertSessionHasErrors('phone');
    $this->post('/dashboard/contacts', [...$contact, 'phone' => '123'])->assertSessionHasErrors('phone');

    expect(Contact::where('tenant_id', $this->tenant->id)->pluck('phone_number')->all())->toBe(['+923001234567']);
    // The database refuses it too, for two messages that arrive at once.
    expect(fn () => DB::transaction(fn () => Contact::create(['tenant_id' => $this->tenant->id, 'phone_number' => '923001234567'])))
        ->toThrow(Illuminate\Database\UniqueConstraintViolationException::class);
    Contact::create(['tenant_id' => Tenant::factory()->create()->id, 'phone_number' => '923001234567']);
});
