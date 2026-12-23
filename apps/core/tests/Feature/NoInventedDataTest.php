<?php

use App\Jobs\PushInboundToAiJob;
use App\Models\ChannelIdentity;
use App\Models\Contact;
use App\Models\Message;
use App\Models\Tenant;
use App\Models\Thread;
use App\Models\User;
use App\Services\AI\AiJobQueue;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Queue;
use Inertia\Testing\AssertableInertia;

uses(RefreshDatabase::class);

beforeEach(function () {
    $this->tenant = Tenant::create(['name' => 'Honest', 'email' => 'honest@example.com', 'status' => 'active']);
    $this->user = User::factory()->create(['tenant_id' => $this->tenant->id, 'role' => 'client']);
    $this->channel = ChannelIdentity::create([
        'tenant_id' => $this->tenant->id,
        'channel_type' => 'instagram',
        'account_name' => 'honest',
        'external_id' => 'ig-honest-1',
        'access_token' => 'token',
        'webhook_verify_token' => 'verify',
        'is_active' => true,
    ]);
});

function honestLead(array $attributes = [], ?Tenant $tenant = null): Contact
{
    return Contact::create([
        'tenant_id' => ($tenant ?? test()->tenant)->id,
        'name' => 'Lead '.uniqid(),
        'phone_number' => '+1555'.random_int(1000000, 9999999),
        'custom_attributes' => $attributes,
    ]);
}

function agentReply(Contact $contact, array $telemetry, int $minutesAgo = 0): void
{
    $thread = Thread::firstOrCreate(
        ['contact_id' => $contact->id, 'channel_identity_id' => test()->channel->id],
        ['channel_type' => 'instagram', 'status' => 'open']
    );
    $message = Message::create([
        'thread_id' => $thread->id,
        'contact_id' => $contact->id,
        'direction' => 'outbound',
        'channel_type' => 'instagram',
        'message_type' => 'text',
        'content' => 'Reply',
        'status' => 'sent',
        'is_ai_generated' => true,
        'raw_payload' => ['telemetry' => $telemetry],
    ]);
    $message->forceFill(['created_at' => now()->subMinutes($minutesAgo)])->save();
}

function scored(int $score): array
{
    return ['lead_score' => $score, 'lead_category' => 'warm', 'features' => ['pricing_signal' => true]];
}

test('a lead nobody scored has no score, budget, industry or meeting', function () {
    $lead = honestLead();

    $this->actingAs($this->user)->get(route('client.bookings.index'))
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->has('leads', 1)
            ->where('leads.0.lead_score', null)
            ->where('leads.0.lead_classification', null)
            ->where('leads.0.budget', null)
            ->where('leads.0.industry', null)
            ->where('leads.0.meeting_scheduled_at', null)
            ->where('leads.0.channel_type', null)
            ->where('summaryStats.avg_lead_score', null)
            ->where('summaryStats.qualified_count', 0));

    $this->actingAs($this->user)->getJson(route('client.bookings.summary', $lead->id))
        ->assertOk()
        ->assertJsonPath('contact.lead_score', null)
        ->assertJsonPath('contact.classification', null)
        ->assertJsonPath('executive_summary', null)
        ->assertJsonPath('key_discussion_points', []);
});

test('the bookings page shows recorded values and averages scored leads only', function () {
    honestLead();
    $lead = honestLead(['lead_score' => 90, 'budget' => '$700', 'meeting_scheduled_at' => '2027-01-05 10:00']);

    $this->actingAs($this->user)->get(route('client.bookings.index'))
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->where('summaryStats.avg_lead_score', 90)
            ->where('summaryStats.qualified_count', 1));

    $this->actingAs($this->user)->getJson(route('client.bookings.summary', $lead->id))
        ->assertJsonPath('contact.lead_score', 90)
        ->assertJsonPath('contact.classification', 'Qualified')
        ->assertJsonPath('key_discussion_points', ['Budget: $700', 'Consultation: 2027-01-05 10:00']);
});

test('the score comes from the latest message the agent really scored', function () {
    $lead = honestLead();
    agentReply($lead, ['lead_scoring' => scored(25)], minutesAgo: 60);
    agentReply($lead, ['lead_scoring' => scored(65)], minutesAgo: 30);
    // Never real: a failed scoring, an older agent's fixed fallback score, and
    // the score of the sentence that used to stand in for a failed voice note.
    agentReply($lead, ['lead_scoring' => null], minutesAgo: 20);
    agentReply($lead, ['lead_scoring' => ['lead_score' => 30, 'lead_category' => 'cold', 'confidence' => 0.5]], minutesAgo: 10);
    agentReply($lead, ['asr_provider' => 'fallback_mock', 'lead_scoring' => scored(83)]);

    $this->actingAs($this->user)->getJson(route('client.bookings.summary', $lead->id))
        ->assertJsonPath('contact.lead_score', 65)
        ->assertJsonPath('contact.classification', 'Hot');
});

test('another workspace\'s leads are never listed or opened', function () {
    $other = Tenant::create(['name' => 'Other', 'email' => 'other@example.com', 'status' => 'active']);
    $foreign = honestLead(['lead_score' => 90], $other);

    $this->actingAs($this->user)->get(route('client.bookings.index'))
        ->assertInertia(fn (AssertableInertia $page) => $page->has('leads', 0));
    $this->actingAs($this->user)->getJson(route('client.bookings.summary', $foreign->id))->assertNotFound();
});

test('the simulator reports an AI outage instead of the fixed fallback reply', function () {
    Http::fake(['*/api/v1/agent/execute' => Http::response([
        'final_response' => 'Thank you for contacting us!',
        'decision' => 'reply',
        'rag_context' => '',
        'telemetry' => ['model' => 'fallback:rules_engine'],
    ])]);

    $this->actingAs($this->user)
        ->postJson('/dashboard/simulator/query', ['message' => 'Hi', 'channel' => 'whatsapp'])
        ->assertStatus(503)
        ->assertJsonMissingPath('response');
});

test('a WhatsApp number is saved without a quality rating when Meta reports none', function () {
    Http::fake(['*' => Http::response([], 500)]);

    $this->actingAs($this->user)->post(route('client.whatsapp-accounts.request-code'), [
        'phone_number_id' => '123456',
        'waba_id' => '654321',
        'access_token' => 'token',
    ])->assertRedirect();

    $account = $this->tenant->whatsappAccounts()->sole();
    expect($account->quality_rating)->toBeNull()
        ->and($account->messaging_limit_tier)->toBeNull();
});

test('an Instagram voice note reaches the agent as audio, not as an empty text', function () {
    Queue::fake();
    $jobs = [];
    $this->mock(AiJobQueue::class)->shouldReceive('push')->once()
        ->andReturnUsing(function (string $payload) use (&$jobs) {
            $jobs[] = json_decode($payload, true);

            return '1-0';
        });

    (new PushInboundToAiJob([
        'object' => 'instagram',
        'entry' => [['messaging' => [[
            'sender' => ['id' => 'igsid-1'],
            'recipient' => ['id' => 'ig-honest-1'],
            'message' => ['mid' => 'mid-voice-1', 'attachments' => [['type' => 'audio', 'payload' => ['url' => 'https://cdn.example.com/a.mp4']]]],
        ]]]],
    ]))->handle();

    expect($jobs)->toHaveCount(1)
        ->and($jobs[0]['message_type'])->toBe('audio')
        ->and($jobs[0]['content'])->toBeNull();
});
