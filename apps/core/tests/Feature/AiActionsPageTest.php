<?php

use App\Models\AiAction;
use App\Models\AiActionEvent;
use App\Models\ChannelIdentity;
use App\Models\Contact;
use App\Models\Message;
use App\Models\Order;
use App\Models\Tenant;
use App\Models\Thread;
use App\Models\User;
use Inertia\Testing\AssertableInertia;

function shop(string $name): object
{
    $tenant = Tenant::create(['name' => $name, 'email' => $name.'@example.com', 'status' => 'active', 'settings' => ['system_prompt' => 'Keep me']]);
    $user = User::create(['name' => $name, 'email' => $name.'-owner@example.com', 'password' => bcrypt('password'), 'role' => 'client', 'tenant_id' => $tenant->id]);
    $channel = ChannelIdentity::create(['tenant_id' => $tenant->id, 'channel_type' => 'whatsapp', 'account_name' => $name, 'external_id' => $name, 'access_token' => 't', 'webhook_verify_token' => 'v']);
    $contact = Contact::create(['tenant_id' => $tenant->id, 'name' => $name.' Customer', 'phone_number' => '92300']);
    $thread = Thread::create(['contact_id' => $contact->id, 'channel_identity_id' => $channel->id, 'channel_type' => 'whatsapp']);
    $message = Message::create(['thread_id' => $thread->id, 'contact_id' => $contact->id, 'direction' => 'inbound', 'channel_type' => 'whatsapp', 'content' => 'x']);
    $owner = ['tenant_id' => (string) $tenant->id, 'thread_id' => $thread->id, 'contact_id' => $contact->id];
    $action = AiAction::create([...$owner, 'type' => 'order', 'status' => 'confirmed', 'details' => [], 'language' => 'english', 'summary' => 's', 'source_message_id' => $message->id, 'expires_at' => now()]);
    $order = Order::create([...$owner, 'ai_action_id' => $action->id, 'items' => [['name' => 'Kurta', 'quantity' => 1, 'price' => 25000]], 'total' => 25000, 'customer_name' => $name, 'phone' => '92300', 'address' => 'x', 'city' => 'Lahore', 'status' => 'needs_approval']);

    return (object) compact('tenant', 'user', 'order');
}

const ACTION_SETTINGS = [
    'enabled' => true, 'order_approval_limit' => 15000, 'timezone' => 'Asia/Karachi',
    'products' => [['name' => 'Kurta', 'price' => 2500]],
    'booking' => ['days' => [1, 2, 3], 'open' => '09:00', 'close' => '17:00', 'slot_minutes' => 30],
];

beforeEach(function () {
    $this->a = shop('alpha');
    $this->b = shop('bravo');
});

test('the page only shows the client\'s own records', function () {
    $this->actingAs($this->a->user)->get(route('client.ai-actions.index'))->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page->component('client/ai-actions/index')
            ->has('orders', 1)->where('orders.0.id', $this->a->order->id)->where('settings.enabled', false));
});

test('settings are saved without touching the client\'s other settings', function () {
    $this->actingAs($this->a->user)->put(route('client.ai-actions.settings'), ACTION_SETTINGS)->assertSessionHasNoErrors()->assertRedirect();

    $settings = $this->a->tenant->fresh()->settings;
    expect($settings['system_prompt'])->toBe('Keep me')
        ->and($settings['ai_actions']['products'])->toBe([['name' => 'Kurta', 'price' => 2500]])
        ->and($this->b->tenant->fresh()->settings)->not->toHaveKey('ai_actions');
});

test('impossible settings are refused', function (array $change, string $field) {
    $this->actingAs($this->a->user)->put(route('client.ai-actions.settings'), array_replace_recursive(ACTION_SETTINGS, $change))->assertSessionHasErrors($field);
})->with([
    [['booking' => ['close' => '08:00']], 'booking.close'],
    [['products' => [['price' => -5]]], 'products.0.price'],
    [['timezone' => 'Mars/Base'], 'timezone'],
]);

test('staff can approve or cancel their own records only, and it is recorded', function () {
    $this->actingAs($this->a->user);
    $this->patch(route('client.ai-actions.update', ['type' => 'order', 'id' => $this->b->order->id]), ['status' => 'confirmed'])->assertNotFound();
    $this->patch(route('client.ai-actions.update', ['type' => 'order', 'id' => $this->a->order->id]), ['status' => 'confirmed'])->assertRedirect();
    $this->patch(route('client.ai-actions.update', ['type' => 'order', 'id' => $this->a->order->id]), ['status' => 'needs_approval'])->assertSessionHasErrors('status');

    expect($this->a->order->fresh()->status)->toBe('confirmed')
        ->and($this->b->order->fresh()->status)->toBe('needs_approval')
        ->and(AiActionEvent::sole()->actor)->toBe('staff')
        ->and(AiActionEvent::sole()->user_id)->toBe((string) $this->a->user->id);
});

test('agents cannot open the page', function () {
    $agent = User::create(['name' => 'Agent', 'email' => 'agent@example.com', 'password' => bcrypt('password'), 'role' => 'agent', 'tenant_id' => $this->a->tenant->id]);

    $this->actingAs($agent)->get(route('client.ai-actions.index'))->assertForbidden();
});
