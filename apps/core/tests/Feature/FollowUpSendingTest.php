<?php

use App\Models\AiAction;
use App\Models\AiActionEvent;
use App\Models\ChannelIdentity;
use App\Models\Contact;
use App\Models\FollowUp;
use App\Models\Message;
use App\Models\SystemNotification;
use App\Models\Tenant;
use App\Models\Thread;
use Illuminate\Support\Facades\Http;

beforeEach(function () {
    Http::preventStrayRequests();
    $this->tenant = Tenant::create(['name' => 'Alpha', 'email' => 'alpha@example.com', 'status' => 'active', 'settings' => ['ai_actions' => ['enabled' => true]]]);
    $channel = ChannelIdentity::create([
        'tenant_id' => $this->tenant->id, 'channel_type' => 'whatsapp', 'account_name' => 'A', 'external_id' => 'phone-1',
        'access_token' => 'token-1', 'webhook_verify_token' => 'v', 'is_active' => true,
    ]);
    $this->contact = Contact::create(['tenant_id' => $this->tenant->id, 'phone_number' => '923001234567', 'name' => 'Sana', 'last_inbound_at' => now()]);
    $this->thread = Thread::create(['contact_id' => $this->contact->id, 'channel_identity_id' => $channel->id, 'channel_type' => 'whatsapp', 'status' => 'open', 'bot_active' => true]);
    $request = Message::create(['thread_id' => $this->thread->id, 'contact_id' => $this->contact->id, 'direction' => 'inbound', 'channel_type' => 'whatsapp', 'content' => 'x']);
    $owner = ['tenant_id' => (string) $this->tenant->id, 'thread_id' => $this->thread->id, 'contact_id' => $this->contact->id];
    $action = AiAction::create([...$owner, 'type' => 'follow_up', 'status' => 'confirmed', 'details' => [], 'language' => 'english', 'summary' => 's', 'source_message_id' => $request->id, 'expires_at' => now()]);
    $this->followUp = FollowUp::create([...$owner, 'ai_action_id' => $action->id, 'topic' => 'sale', 'message' => 'The sale is on', 'due_at' => now()->addHour(), 'status' => 'scheduled']);
});

test('a due follow-up is sent once, from the client\'s own number, and saved in the conversation', function () {
    Http::fake(['graph.facebook.com/*/phone-1/messages' => Http::response(['messages' => [['id' => 'wamid.1']]])]);

    $this->artisan('follow-ups:send-due')->assertSuccessful();
    Http::assertNothingSent();

    $this->travel(61)->minutes();
    $this->artisan('follow-ups:send-due')->assertSuccessful();
    $this->artisan('follow-ups:send-due')->assertSuccessful();

    Http::assertSentCount(1);
    Http::assertSent(fn ($request) => $request['to'] === '923001234567' && $request['text']['body'] === 'The sale is on' && $request->hasHeader('Authorization', 'Bearer token-1'));
    expect($this->followUp->fresh()->status)->toBe('sent')
        ->and(Message::where('external_message_id', 'wamid.1')->sole()->content)->toBe('The sale is on')
        ->and(AiActionEvent::where('event', 'follow_up_sent')->count())->toBe(1);
});

test('a follow-up the AI may not send goes to staff instead', function (Closure $change) {
    Http::fake(['*' => Http::response(['error' => ['message' => 'closed']], 400)]);
    $this->followUp->update(['due_at' => now()->subMinute()]);
    $change($this);

    $this->artisan('follow-ups:send-due')->assertSuccessful();

    expect($this->followUp->fresh()->status)->toBe('needs_staff')
        ->and(SystemNotification::sole()->message)->toContain('Sana')
        ->and(Message::where('direction', 'outbound')->count())->toBe(0);
})->with([
    'outside the 24-hour window' => [fn ($t) => $t->contact->update(['last_inbound_at' => now()->subHours(25)])],
    'staff took over' => [fn ($t) => $t->thread->update(['bot_active' => false])],
    'actions switched off' => [fn ($t) => $t->tenant->update(['settings' => []])],
    'Meta refused it' => [fn ($t) => null],
    'interrupted while sending' => [function ($t) {
        $t->followUp->update(['status' => 'sending']);
        $t->travel(11)->minutes();
    }],
]);

test('a customer who opted out is never followed up', function () {
    $this->contact->update(['opted_out' => true]);
    $this->followUp->update(['due_at' => now()->subMinute()]);

    $this->artisan('follow-ups:send-due')->assertSuccessful();

    Http::assertNothingSent();
    expect($this->followUp->fresh()->status)->toBe('cancelled');
});
