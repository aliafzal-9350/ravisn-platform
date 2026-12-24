<?php

use App\Jobs\ProcessCampaign;
use App\Jobs\SendCampaignMessage;
use App\Models\AuditLog;
use App\Models\Contact;
use App\Models\Tenant;
use App\Models\User;
use App\Models\WhatsappAccount;
use App\Services\WhatsApp\WhatsAppCloudApi;
use App\Support\Csv;
use App\Support\PhoneNumber;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Queue;

beforeEach(function () {
    $this->tenant = Tenant::factory()->create();
    $this->admin = User::factory()->create(['tenant_id' => $this->tenant->id, 'role' => 'client']);
    $this->account = WhatsappAccount::create([
        'tenant_id' => $this->tenant->id, 'phone_number_id' => 'pn-'.uniqid(), 'phone_number' => '+923000000000', 'access_token' => 't', 'status' => 'active',
    ]);
});

function campaignCsv(string $text): UploadedFile
{
    return UploadedFile::fake()->createWithContent('list.csv', $text);
}

function createCampaign(object $test, array $extra = [])
{
    return $test->actingAs($test->admin)->post(route('client.campaigns.store'), [
        'name' => 'Eid sale', 'whatsapp_account_id' => (string) $test->account->id, 'message_type' => 'direct',
        'direct_message_body' => 'Eid sale starts today.', 'opt_in_confirmed' => true, ...$extra,
    ]);
}

test('phone numbers become international digits', function (string $written, ?string $expected) {
    expect(PhoneNumber::normalise($written))->toBe($expected);
})->with([
    ['0300 1234567', '923001234567'], ['+92-300-1234567', '923001234567'], ['0092 300 1234567', '923001234567'],
    ['923001234567', '923001234567'], ['123456789', null], ['1234567890', '1234567890'], ['123456789012345', '123456789012345'],
    ['1234567890123456', null], ['9.23001E+11', null], ['abc', null], ['', null],
]);

test('an uploaded list is checked and every refused row has a reason', function () {
    Contact::create(['tenant_id' => $this->tenant->id, 'phone' => '+923330000000', 'opted_out' => true]);

    $this->actingAs($this->admin)->post(route('client.campaigns.upload-recipients'), ['file' => campaignCsv(
        "\u{FEFF}Name,Phone\nAyesha,0300 1234567\nBilal,923001234567\nSana,0333 0000000\n=HYPERLINK(1),12\n\n"
    )])->assertOk()
        ->assertJsonPath('summary', ['valid' => 1, 'invalid' => 1, 'duplicate' => 1, 'opted_out' => 1])
        ->assertJsonPath('preview.name', 'Ayesha')
        ->assertJsonPath('rejected.0.reason', 'Same number as row 2')
        ->assertJsonPath('rejected.2.cells.1', "'=HYPERLINK(1)");

    $this->post(route('client.campaigns.upload-recipients'), ['file' => campaignCsv("Ayesha,03001234567\n")])->assertStatus(422);
});

test('a campaign from a file keeps names, links contacts and skips opted-out customers', function () {
    $known = Contact::create(['tenant_id' => $this->tenant->id, 'name' => 'Old name', 'phone' => '+923001234567']);
    Contact::create(['tenant_id' => $this->tenant->id, 'phone_number' => '923330000000', 'opted_out' => true]);

    createCampaign($this, ['recipients_file' => campaignCsv("phone,name\n03001234567,Ayesha\n03330000000,Sana\n03217654321,\n"), 'default_name' => 'Dost'])
        ->assertSessionHasNoErrors();

    $campaign = $this->tenant->campaigns()->sole();
    expect($campaign->total_recipients)->toBe(2)
        ->and($campaign->opt_in_confirmed_by)->toBe($this->admin->id)
        ->and($campaign->recipients()->pluck('template_variables', 'phone_number')->all())->toBe(['923001234567' => ['Ayesha'], '923217654321' => ['Dost']])
        ->and($known->refresh()->name)->toBe('Old name')
        ->and($this->tenant->contacts()->count())->toBe(3)
        ->and(AuditLog::sole()->only('event', 'user_id'))->toBe(['event' => 'campaign.created', 'user_id' => $this->admin->id]);
});

test('nothing is sent until someone confirms that customers agreed', function () {
    Queue::fake();
    createCampaign($this, ['opt_in_confirmed' => false, 'recipients' => [['phone_number' => '923001234567']]])->assertSessionHasErrors('opt_in_confirmed');

    createCampaign($this, ['recipients' => [['phone_number' => '923001234567']]]);
    $campaign = $this->tenant->campaigns()->sole();
    $campaign->update(['opt_in_confirmed_at' => null]);
    $this->post(route('client.campaigns.start', $campaign));
    Queue::assertNothingPushed();

    $campaign->update(['opt_in_confirmed_at' => now()]);
    $this->post(route('client.campaigns.start', $campaign));
    $this->post(route('client.campaigns.start', $campaign));
    Queue::assertPushed(ProcessCampaign::class, 1);
});

test('paused messages wait, resumed ones are sent once, cancelled ones are skipped', function () {
    Http::fake(['graph.facebook.com/*' => Http::response(['messages' => [['id' => 'wamid.1']]])]);
    createCampaign($this, ['recipients' => [['phone_number' => '923001234567'], ['phone_number' => '923217654321']]]);
    $campaign = $this->tenant->campaigns()->sole();
    [$first, $second] = $campaign->recipients()->orderBy('id')->get();
    $send = fn ($recipient) => (new SendCampaignMessage($campaign->fresh(), $recipient->fresh()))->withFakeQueueInteractions()->handle(app(WhatsAppCloudApi::class));

    $campaign->update(['status' => 'paused']);
    $send($first);
    expect($first->refresh()->status)->toBe('pending');
    Http::assertNothingSent();

    $campaign->update(['status' => 'processing']);
    $send($first);
    $send($first); // queued before the pause and again on resume
    Http::assertSentCount(1);

    $this->post(route('client.campaigns.cancel', $campaign));
    $send($second);
    Http::assertSentCount(1);
    expect($second->refresh()->status)->toBe('skipped')
        ->and($campaign->refresh()->only('status', 'skipped_count'))->toBe(['status' => 'cancelled', 'skipped_count' => 1]);
});

test('an opt-out after the list was made is respected however the number was saved', function () {
    Http::fake();
    createCampaign($this, ['recipients' => [['phone_number' => '923001234567']]]);
    $campaign = $this->tenant->campaigns()->sole();
    $campaign->update(['status' => 'processing']);
    Contact::where('tenant_id', $this->tenant->id)->sole()->update(['phone' => '+923001234567', 'phone_number' => null, 'opted_out' => true]);

    (new SendCampaignMessage($campaign, $campaign->recipients()->sole()))->withFakeQueueInteractions()->handle(app(WhatsAppCloudApi::class));

    Http::assertNothingSent();
    expect($campaign->recipients()->sole()->status)->toBe('skipped')->and($campaign->refresh()->status)->toBe('completed');
});

test('the report can be downloaded, only by its own workspace, with formulas made harmless', function () {
    createCampaign($this, ['recipients' => [['phone_number' => '923001234567', 'variables' => ['=1+1']]]]);
    $campaign = $this->tenant->campaigns()->sole();

    expect($this->get(route('client.campaigns.export', $campaign))->assertOk()->streamedContent())->toContain("923001234567,'=1+1,pending");

    $other = User::factory()->create(['tenant_id' => Tenant::factory()->create()->id, 'role' => 'client']);
    $this->actingAs($other)->get(route('client.campaigns.export', $campaign))->assertForbidden();
    $this->post(route('client.campaigns.cancel', $campaign))->assertForbidden();
    expect(Csv::row(['+923001234567', '-5', '@x', 'ok']))->toBe(['+923001234567', "'-5", "'@x", 'ok']);
});
