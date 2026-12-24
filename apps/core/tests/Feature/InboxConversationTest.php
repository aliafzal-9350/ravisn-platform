<?php

use App\Http\Controllers\Api\ChatController;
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
use Inertia\Testing\AssertableInertia;

uses(RefreshDatabase::class);

beforeEach(function () {
    $this->freezeTime();
    $this->tenant = Tenant::create(['name' => 'Shop', 'email' => 'shop@example.com', 'status' => 'active']);
    $this->user = User::factory()->create(['tenant_id' => $this->tenant->id, 'role' => 'client']);
    $this->channel = ChannelIdentity::create([
        'tenant_id' => $this->tenant->id, 'channel_type' => 'whatsapp', 'account_name' => 'Shop',
        'external_id' => 'phone-1', 'access_token' => 'token', 'webhook_verify_token' => 'v', 'is_active' => true,
    ]);
    $this->contact = Contact::create(['tenant_id' => $this->tenant->id, 'name' => 'Sana', 'phone_number' => '923001234567']);
    $this->thread = Thread::create([
        'contact_id' => $this->contact->id, 'channel_identity_id' => $this->channel->id,
        'channel_type' => 'whatsapp', 'status' => 'open', 'bot_active' => true, 'last_message_at' => now(),
    ]);
});

function chatMessage(string $direction, int $minutesAgo, string $content): Message
{
    $message = Message::create([
        'thread_id' => test()->thread->id, 'contact_id' => test()->contact->id, 'direction' => $direction,
        'channel_type' => 'whatsapp', 'message_type' => 'text', 'content' => $content, 'status' => 'received',
    ]);
    $message->forceFill(['created_at' => now()->subMinutes($minutesAgo)])->save();

    return $message;
}

function customerWrites(string $text): void
{
    test()->mock(AiJobQueue::class)->shouldReceive('push')->andReturnUsing(function () {
        test()->queued = true;

        return '1-0';
    });
    (new PushInboundToAiJob(['entry' => [['changes' => [['value' => [
        'metadata' => ['phone_number_id' => 'phone-1'],
        'messages' => [['id' => 'wamid.'.uniqid(), 'from' => '923001234567', 'type' => 'text', 'text' => ['body' => $text]]],
    ]]]]]]))->handle();
}

test('the 24 hour window counts from the newest customer message', function () {
    chatMessage('inbound', 3 * 24 * 60, 'first');
    chatMessage('inbound', 90, 'latest');
    chatMessage('outbound', 5, 'our reply');

    expect(ChatController::computeSessionWindow($this->thread))
        ->session_remaining->toBe(22 * 3600 + 1800)
        ->session_formatted->toBe('22h 30m')
        ->is_session_open->toBeTrue();
});

test('the window closes after 24 hours and our own messages never open it', function () {
    chatMessage('inbound', 24 * 60, 'yesterday');
    chatMessage('outbound', 5, 'a campaign');

    expect(ChatController::computeSessionWindow($this->thread))
        ->session_remaining->toBe(0)->is_session_open->toBeFalse()->session_formatted->toBe('Expired');
});

test('the list previews the newest message', function () {
    chatMessage('inbound', 90, 'oldest');
    chatMessage('outbound', 5, 'newest');

    $this->actingAs($this->user)->get('/dashboard/inbox')
        ->assertInertia(fn (AssertableInertia $page) => $page->where('threads.0.last_message_preview', 'newest'));
    $this->actingAs($this->user)->getJson('/api/v1/threads')->assertJsonPath('data.0.last_message_preview', 'newest');
});

test('staff can take over, return to the AI and resolve', function () {
    $post = fn (string $path, array $data = []) => $this->actingAs($this->user)
        ->postJson("/api/v1/threads/{$this->thread->id}/{$path}", $data)->assertOk();

    $post('toggle-bot', ['bot_active' => false])->assertJson(['bot_active' => false, 'thread_status' => 'human_takeover']);
    $post('toggle-bot', ['bot_active' => true])->assertJson(['bot_active' => true, 'thread_status' => 'open']);
    $post('resolve')->assertJson(['bot_active' => true, 'thread_status' => 'resolved']);
    expect($this->thread->refresh()->resolved_at)->not->toBeNull();
});

test('a resolved conversation reopens with the AI when the customer writes again', function () {
    $this->thread->update(['status' => 'resolved', 'resolved_at' => now(), 'bot_active' => false]);

    customerWrites('salam, delivery kab hogi?');

    expect($this->thread->refresh())->status->toBe('open')->bot_active->toBeTrue()->resolved_at->toBeNull();
    expect($this->queued ?? false)->toBeTrue();
});

test('a conversation a person is handling stays with that person', function () {
    $this->thread->update(['status' => 'human_takeover', 'bot_active' => false]);

    customerWrites('hello?');

    expect($this->thread->refresh())->status->toBe('human_takeover')->bot_active->toBeFalse();
    expect($this->queued ?? false)->toBeFalse();
});

test('opening a conversation marks only that conversation as read', function () {
    chatMessage('inbound', 5, 'hi');

    $this->actingAs($this->user)->getJson('/api/v1/threads')->assertJsonPath('data.0.unread_count', 1);
    $this->actingAs($this->user)->postJson("/api/v1/threads/{$this->thread->id}/read")->assertOk();
    $this->actingAs($this->user)->getJson('/api/v1/threads')->assertJsonPath('data.0.unread_count', 0);
});

test('a reply Meta refuses is shown as failed', function () {
    chatMessage('inbound', 5, 'hi');
    Http::fake(['graph.facebook.com/*' => Http::response(['error' => ['message' => 'nope']], 400)]);

    $this->actingAs($this->user)->postJson("/api/v1/threads/{$this->thread->id}/messages", ['content' => 'hello'])
        ->assertCreated()->assertJsonPath('status', 'failed')->assertJsonPath('message.status', 'failed');
});

test('another workspace cannot resolve or read a conversation', function () {
    $other = Tenant::create(['name' => 'Other', 'email' => 'other@example.com', 'status' => 'active']);
    $stranger = User::factory()->create(['tenant_id' => $other->id, 'role' => 'client']);

    foreach (['resolve', 'read'] as $path) {
        $this->actingAs($stranger)->postJson("/api/v1/threads/{$this->thread->id}/{$path}")->assertNotFound();
    }
});

test('a conversation shows who took it over, and is unassigned again when the AI returns', function () {
    [$user, $thread] = [$this->user, $this->thread];

    $this->actingAs($user)->postJson("/api/v1/threads/{$thread->id}/toggle-bot", ['bot_active' => false])->assertOk();
    expect($thread->refresh()->assignedUser->is($user))->toBeTrue()
        ->and(App\Models\AuditLog::sole()->event)->toBe('conversation.taken_over');

    $this->postJson("/api/v1/threads/{$thread->id}/toggle-bot", ['bot_active' => true])->assertOk();
    expect($thread->refresh()->assigned_user_id)->toBeNull();
});
