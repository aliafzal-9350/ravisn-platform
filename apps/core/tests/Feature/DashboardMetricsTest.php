<?php

use App\Models\ChannelIdentity;
use App\Models\Contact;
use App\Models\Message;
use App\Models\Tenant;
use App\Models\Thread;
use App\Models\User;
use Illuminate\Support\Carbon;
use Inertia\Testing\AssertableInertia;

test('service figures come from stored conversations, and say nothing when there are none', function () {
    $tenant = Tenant::factory()->create();
    $admin = User::factory()->create(['tenant_id' => $tenant->id, 'role' => 'client']);
    $telemetry = function () use ($admin) {
        $this->actingAs($admin)->get('/dashboard')->assertOk()->assertInertia(function (AssertableInertia $page) use (&$props) {
            $props = $page->toArray()['props']['telemetry'];
        });

        return $props;
    };

    expect($telemetry())->toMatchArray(['resolution_rate' => null, 'median_first_reply_seconds' => null, 'waiting_for_person' => 0]);

    $channel = ChannelIdentity::create(['tenant_id' => $tenant->id, 'channel_type' => 'whatsapp', 'account_name' => 'Shop', 'external_id' => 'x', 'access_token' => 't', 'webhook_verify_token' => 'v']);
    $asked = Carbon::parse('2026-12-20 10:00:00');
    $thread = function (string $status, bool $bot, ?int $replyAfter, array $reply = []) use ($tenant, $channel, $asked) {
        $contact = Contact::create(['tenant_id' => $tenant->id]);
        $thread = Thread::create(['contact_id' => $contact->id, 'channel_identity_id' => $channel->id, 'channel_type' => 'whatsapp', 'status' => $status, 'bot_active' => $bot]);
        $write = fn (string $direction, Carbon $at, array $more = []) => Message::forceCreate([
            'thread_id' => $thread->id, 'contact_id' => $contact->id, 'direction' => $direction, 'channel_type' => 'whatsapp', 'message_type' => 'text',
            'content' => 'x', 'status' => 'sent', 'raw_payload' => [], 'created_at' => $at, 'updated_at' => $at, ...$more,
        ]);
        $write('inbound', $asked);
        if ($replyAfter !== null) {
            $write('outbound', $asked->copy()->addSeconds($replyAfter), $reply);
        }
    };
    $thread('resolved', true, 4, ['is_ai_generated' => true]);
    $thread('resolved', false, 600, ['user_id' => $admin->id]);
    $thread('human_takeover', false, 10, ['is_ai_generated' => true]);
    $thread('open', true, null);

    expect($telemetry())->toMatchArray([
        'resolution_rate' => 50.0, 'median_first_reply_seconds' => 10, 'waiting_for_person' => 1, 'ai_replies' => 2, 'staff_replies' => 1,
    ]);
});

test('a chat link opens that chat, not the newest one, and never one from another business', function () {
    $chat = function (Tenant $tenant, string $name, Carbon $at) {
        $channel = ChannelIdentity::firstOrCreate(
            ['tenant_id' => $tenant->id, 'channel_type' => 'whatsapp'],
            ['account_name' => 'Shop', 'external_id' => "x{$tenant->id}", 'access_token' => 't', 'webhook_verify_token' => 'v'],
        );
        $contact = Contact::create(['tenant_id' => $tenant->id, 'full_name' => $name]);

        return Thread::create(['contact_id' => $contact->id, 'channel_identity_id' => $channel->id, 'channel_type' => 'whatsapp', 'status' => 'open', 'last_message_at' => $at]);
    };
    $tenant = Tenant::factory()->create();
    $admin = User::factory()->create(['tenant_id' => $tenant->id, 'role' => 'client']);
    $older = $chat($tenant, 'Older', Carbon::parse('2026-12-20 10:00:00'));
    $chat($tenant, 'Newest', Carbon::parse('2026-12-21 10:00:00'));
    $foreign = $chat(Tenant::factory()->create(), 'Foreign', Carbon::parse('2026-12-21 10:00:00'));

    $this->actingAs($admin)->get("/dashboard/inbox?thread_id={$older->id}")->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page->component('Chat/Inbox')->where('initialThread.thread.id', (string) $older->id));
    $this->actingAs($admin)->get("/dashboard/inbox?thread_id={$foreign->id}")->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page->where('initialThread', null));
});
