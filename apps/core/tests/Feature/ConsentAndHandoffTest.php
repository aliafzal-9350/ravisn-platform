<?php

use App\Jobs\PushInboundToAiJob;
use App\Jobs\SendAutomaticNotice;
use App\Jobs\SendCampaignMessage;
use App\Models\AiAction;
use App\Models\AiActionEvent;
use App\Models\Campaign;
use App\Models\ChannelIdentity;
use App\Models\Contact;
use App\Models\Message;
use App\Models\SystemNotification;
use App\Models\Tenant;
use App\Models\Thread;
use App\Models\User;
use App\Models\WhatsappAccount;
use App\Notifications\CustomerNeedsPerson;
use App\Services\AI\AiIntelligenceEngine;
use App\Services\AI\AiJobQueue;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Notification;

uses(RefreshDatabase::class);

beforeEach(function () {
    Notification::fake();
    Http::fake(['graph.facebook.com/*' => fn () => Http::response(['messages' => [['id' => 'wamid.'.uniqid()]]])]);
    $this->queue = Mockery::mock(AiJobQueue::class);
    $this->app->instance(AiJobQueue::class, $this->queue);

    $this->tenant = Tenant::create(['name' => 'Zoya Boutique', 'email' => 'zoya@example.com', 'status' => 'active']);
    $this->channel = ChannelIdentity::create([
        'tenant_id' => (string) $this->tenant->id, 'channel_type' => 'whatsapp', 'account_name' => 'Zoya', 'external_id' => 'phone-77',
        'access_token' => 'token', 'webhook_verify_token' => 'v', 'is_active' => true,
    ]);
});

function inboundText(string $text): void
{
    PushInboundToAiJob::dispatchSync(['entry' => [['changes' => [['value' => [
        'metadata' => ['phone_number_id' => 'phone-77'],
        'messages' => [['id' => 'wamid.in.'.uniqid('', true), 'from' => '923001112233', 'type' => 'text', 'text' => ['body' => $text]]],
    ]]]]]]);
}

test('STOP is confirmed to the customer and START switches messages on again', function () {
    $this->queue->shouldReceive('push')->once()->andReturn('1-0');

    inboundText('Stop.');
    $thread = Thread::first();
    expect($thread->contact->opted_out)->toBeTrue()->and($thread->bot_active)->toBeFalse();
    expect(Message::where('content', 'like', '%Reply START%')->first()->status)->toBe('sent');

    inboundText('START');
    expect($thread->contact->fresh()->opted_out)->toBeFalse()->and($thread->fresh()->bot_active)->toBeTrue();
    expect(Message::where('content', 'like', 'You are subscribed again%')->exists())->toBeTrue();

    inboundText('price?');
});

test('START from someone who never opted out is an ordinary message', function () {
    $this->queue->shouldReceive('push')->once()->andReturn('1-0');

    inboundText('start');
});

test('cancel while an order waits for a yes is not an opt-out', function () {
    $this->queue->shouldReceive('push')->twice()->andReturn('1-0');
    inboundText('2 kurta');
    $thread = Thread::first();
    AiAction::create([
        'tenant_id' => (string) $this->tenant->id, 'thread_id' => $thread->id, 'contact_id' => $thread->contact_id, 'type' => 'order', 'status' => 'pending',
        'details' => [], 'language' => 'english', 'summary' => 's', 'source_message_id' => Message::first()->id, 'expires_at' => now()->addHour(),
    ]);

    inboundText('cancel');

    expect($thread->contact->fresh()->opted_out)->toBeFalse();
});

test('asking for a person in Roman Urdu pauses the AI, and the customer is told once', function () {
    $this->queue->shouldNotReceive('push');

    inboundText('mujhe manager se baat karni hai');
    inboundText('manager se baat karwa');

    expect(Thread::first()->status)->toBe('human_takeover');
    expect(Message::where('content', 'like', '%human support team%')->count())->toBe(1);
    Notification::assertNothingSent();
});

test('outside business hours the customer reads that you are closed and the admins get an e-mail', function () {
    $this->queue->shouldNotReceive('push');
    $this->travelTo('2026-12-24 20:00:00'); // Thursday, 1 AM Friday in Karachi
    $this->tenant->update(['settings' => ['business_hours' => ['enabled' => true, 'days' => [1, 2, 3, 4, 5], 'open' => '09:00', 'close' => '18:00', 'timezone' => 'Asia/Karachi']]]);
    $admin = User::factory()->create(['tenant_id' => $this->tenant->id, 'role' => 'admin']);
    $agent = User::factory()->create(['tenant_id' => $this->tenant->id, 'role' => 'agent']);

    inboundText('I want to talk to a human');

    expect(Message::where('content', 'like', '%We are closed right now%')->exists())->toBeTrue();
    Notification::assertSentTo($admin, CustomerNeedsPerson::class);
    Notification::assertNotSentTo($agent, CustomerNeedsPerson::class);
    expect($this->tenant->fresh()->aiConfig()['open_now'])->toBeFalse();
});

test('a campaign message is kept in the chat, without filling the inbox, and an answer is counted', function () {
    $this->queue->shouldReceive('push')->once()->andReturn('1-0');
    $user = User::factory()->create(['tenant_id' => $this->tenant->id, 'role' => 'admin']);
    $account = WhatsappAccount::factory()->create(['tenant_id' => $this->tenant->id, 'phone_number_id' => 'phone-77']);
    $campaign = Campaign::factory()->create(['tenant_id' => $this->tenant->id, 'whatsapp_account_id' => $account->id, 'message_type' => 'direct', 'direct_message_body' => 'Eid sale!', 'name' => 'Eid', 'status' => 'processing']);
    $recipient = $campaign->recipients()->create(['phone_number' => '+923001112233', 'status' => 'pending']);

    SendCampaignMessage::dispatchSync($campaign, $recipient);

    $message = Message::where('campaign_id', $campaign->id)->sole();
    expect($message->content)->toBe('Eid sale!')->and($message->insight()['campaign_name'])->toBe('Eid');
    expect($this->actingAs($user)->getJson('/api/v1/threads')->json('total'))->toBe(0);

    inboundText('kitne ka hai?');

    expect(Thread::count())->toBe(1)->and($recipient->fresh()->replied_at)->not->toBeNull();
    expect($this->actingAs($user)->getJson('/api/v1/threads')->json('total'))->toBe(1);
});

test('the AI moves a lead forward only, and never to a won deal', function () {
    config(['services.agent.token' => 'secret']);
    $contact = Contact::create(['tenant_id' => (string) $this->tenant->id, 'phone_number' => '1', 'lead_stage' => 'Qualified Opportunity']);
    $thread = Thread::create(['contact_id' => $contact->id, 'channel_identity_id' => $this->channel->id, 'channel_type' => 'whatsapp', 'status' => 'open', 'bot_active' => true]);
    $message = Message::create(['thread_id' => $thread->id, 'contact_id' => $contact->id, 'direction' => 'inbound', 'channel_type' => 'whatsapp', 'content' => 'x']);
    $actions = app(App\Services\AiActions\ActionService::class);

    expect($actions->setLeadStage($this->tenant, $thread, $message, 'New Lead', 'r'))->toBe('Qualified Opportunity');
    expect($actions->setLeadStage($this->tenant, $thread, $message, 'Discovery Call Booked', 'r'))->toBe('Discovery Call Booked');
    $contact->update(['lead_stage' => 'Closed Won']);
    expect($actions->setLeadStage($this->tenant, $thread->fresh(), $message, 'Discovery Call Booked', 'r'))->toBe('Closed Won');
    expect(AiActionEvent::where('event', 'lead_stage_changed')->count())->toBe(1);
});

test('a handover by the agent leaves an alert for staff', function () {
    $contact = Contact::create(['tenant_id' => (string) $this->tenant->id, 'phone_number' => '1', 'name' => 'Sana']);
    $thread = Thread::create(['contact_id' => $contact->id, 'channel_identity_id' => $this->channel->id, 'channel_type' => 'whatsapp', 'status' => 'open', 'bot_active' => false]);

    app(AiIntelligenceEngine::class)->notifyStaff($thread, 'The customer is upset');

    expect(SystemNotification::sole()->message)->toContain('Sana', 'The customer is upset');
});
