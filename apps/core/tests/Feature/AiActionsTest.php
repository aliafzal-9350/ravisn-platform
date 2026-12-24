<?php

use App\Models\AiAction;
use App\Models\AiActionEvent;
use App\Models\Booking;
use App\Models\ChannelIdentity;
use App\Models\Contact;
use App\Models\FollowUp;
use App\Models\Message;
use App\Models\Order;
use App\Models\SystemNotification;
use App\Models\Tenant;
use App\Models\Thread;
use Illuminate\Support\Carbon;
use Illuminate\Support\Facades\Http;

/** A workspace with AI actions switched on, and one WhatsApp customer. */
function actionWorld(string $name, array $settings = [], array $tenantAttributes = []): object
{
    $tenant = Tenant::create([
        'name' => $name, 'email' => strtolower($name).'@example.com', 'status' => 'active',
        'settings' => ['ai_actions' => [
            'enabled' => true,
            'products' => [['name' => 'Blue Kurta', 'price' => 2500], ['name' => 'Khussa', 'price' => 3000]],
            ...$settings,
        ]],
        ...$tenantAttributes,
    ]);
    $channel = ChannelIdentity::create([
        'tenant_id' => $tenant->id, 'channel_type' => 'whatsapp', 'account_name' => $name,
        'external_id' => 'phone-'.$name, 'access_token' => 'token-'.$name, 'webhook_verify_token' => 'v', 'is_active' => true,
    ]);

    return (object) ['tenant' => $tenant, 'channel' => $channel, ...(array) actionCustomer($tenant, $channel, '92300000'.random_int(1000, 9999))];
}

function actionCustomer(Tenant $tenant, ChannelIdentity $channel, string $phone): object
{
    $contact = Contact::create([
        'tenant_id' => $tenant->id, 'phone' => $phone, 'phone_number' => $phone, 'name' => 'Customer', 'last_inbound_at' => now(),
    ]);
    $thread = Thread::create([
        'contact_id' => $contact->id, 'channel_identity_id' => $channel->id, 'channel_type' => 'whatsapp',
        'status' => 'open', 'bot_active' => true, 'last_message_at' => now(),
    ]);

    return (object) compact('contact', 'thread');
}

function says(object $world, string $text): Message
{
    test()->travel(5)->seconds();

    return Message::create([
        'thread_id' => $world->thread->id, 'contact_id' => $world->contact->id, 'direction' => 'inbound',
        'channel_type' => 'whatsapp', 'message_type' => 'text', 'content' => $text, 'status' => 'received',
    ]);
}

/** What the agent worker does after a reply went out. */
function botSent(object $world, string $text, string $status = 'sent'): Message
{
    test()->travel(5)->seconds();

    return Message::create([
        'thread_id' => $world->thread->id, 'contact_id' => $world->contact->id, 'direction' => 'outbound',
        'channel_type' => 'whatsapp', 'message_type' => 'text', 'content' => $text, 'status' => $status, 'is_ai_generated' => true,
    ]);
}

function internalPost(string $path, object $world, Message $message, array $data = [])
{
    return test()->withHeaders(['X-Internal-Token' => 'test-internal-token'])->postJson("/api/internal/ai-actions/{$path}", [
        'tenant_id' => (string) $world->tenant->id,
        'thread_id' => (string) $world->thread->id,
        'message_id' => (string) $message->id,
        ...$data,
    ]);
}

function propose(object $world, string $type, array $details, ?Message $message = null)
{
    return internalPost('propose', $world, $message ?? says($world, 'request'), compact('type', 'details') + ['language' => 'roman_urdu']);
}

function customerReplies(object $world, string $text)
{
    return internalPost('turn', $world, says($world, $text));
}

/** Propose, show the summary to the customer, and return it. */
function proposeAndShow(object $world, string $type, array $details): string
{
    $summary = propose($world, $type, $details)->assertOk()->assertJsonPath('status', 'proposed')->json('reply');
    botSent($world, $summary);

    return $summary;
}

const ORDER = [
    'items' => [['product' => 'blue kurta', 'quantity' => 2]],
    'customer_name' => 'Sana Khan', 'address' => 'House 12, Street 4, G-10', 'city' => 'Islamabad',
];

beforeEach(function () {
    Http::preventStrayRequests();
    config(['services.agent.internal_token' => 'test-internal-token']);
    // Wednesday 23 December 2026, 11:00 in Karachi.
    $this->travelTo(Carbon::parse('2026-12-23 11:00', 'Asia/Karachi')->utc());
    $this->a = actionWorld('Alpha');
    $this->b = actionWorld('Bravo');
});

// ------------------------------------------------------------ the three actions

test('a booking is only created after the customer confirms it', function () {
    $summary = proposeAndShow($this->a, 'booking', ['service' => 'Haircut', 'starts_at' => '2026-12-24T15:00', 'customer_name' => 'Sana Khan']);

    expect($summary)->toContain('Haircut')->toContain('24 Dec 2026')->toContain('3:00 PM')->toContain('HAAN')
        ->and(Booking::count())->toBe(0);

    customerReplies($this->a, 'Haan ji')->assertOk()->assertJsonPath('outcome', 'confirmed')->assertJsonPath('handoff', false);

    $booking = Booking::sole();
    expect($booking->tenant_id)->toBe((string) $this->a->tenant->id)
        ->and($booking->contact_id)->toBe($this->a->contact->id)
        ->and($booking->starts_at->toIso8601String())->toBe('2026-12-24T10:00:00+00:00')
        ->and($booking->status)->toBe('confirmed')
        // The existing Bookings page reads the meeting time from the contact.
        ->and($this->a->contact->fresh()->custom_attributes['meeting_scheduled_at'])->toBe('2026-12-24 15:00')
        ->and(SystemNotification::where('tenant_id', $this->a->tenant->id)->count())->toBe(1);
});

test('the details and the confirmation are in the customer\'s own script', function () {
    $summary = internalPost('propose', $this->a, says($this->a, 'request'), ['type' => 'order', 'details' => ORDER, 'language' => 'urdu'])->assertOk()->json('reply');
    botSent($this->a, $summary);

    expect($summary)->toContain('آپ کے آرڈر کی تفصیل')->toContain('*ہاں*')->not->toContain('HAAN');
    expect(customerReplies($this->a, 'جی ہاں')->assertJsonPath('outcome', 'confirmed')->json('reply'))->toContain('کنفرم ہو گیا');
});

test('an order is only created after the customer confirms it, priced from the price list', function () {
    $summary = proposeAndShow($this->a, 'order', [...ORDER, 'total' => 1, 'items' => [['product' => 'blue kurta', 'quantity' => 2, 'price' => 1]]]);

    expect($summary)->toContain('2 x Blue Kurta')->toContain('Rs 5,000')->toContain('G-10')
        ->and(Order::count())->toBe(0);

    customerReplies($this->a, 'confirm')->assertJsonPath('outcome', 'confirmed');

    $order = Order::sole();
    expect($order->tenant_id)->toBe((string) $this->a->tenant->id)
        ->and((float) $order->total)->toBe(5000.0)
        ->and($order->phone)->toBe($this->a->contact->phone_number)
        ->and($order->status)->toBe('confirmed');
});

test('a follow-up is only scheduled after the customer confirms it', function () {
    proposeAndShow($this->a, 'follow_up', ['topic' => 'the winter sale', 'due_at' => '2026-12-23T18:00']);
    expect(FollowUp::count())->toBe(0);

    customerReplies($this->a, 'جی ہاں')->assertJsonPath('outcome', 'confirmed');

    $followUp = FollowUp::sole();
    expect($followUp->status)->toBe('scheduled')
        ->and($followUp->due_at->toIso8601String())->toBe('2026-12-23T13:00:00+00:00')
        ->and($followUp->message)->toContain('the winter sale');
});

// ------------------------------------------------------------ confirmation

test('only a clear yes confirms', function (string $text) {
    proposeAndShow($this->a, 'order', ORDER);

    customerReplies($this->a, $text)->assertJsonPath('outcome', 'none')->assertJsonPath('pending.type', 'order');

    expect(Order::count())->toBe(0)->and(AiAction::sole()->status)->toBe('pending');
})->with(['haan lekin address change karo', 'confirm mat karo', 'ok?', 'kitne ka hai', 'haan nahi', 'confirm kab hoga', '👍👎']);

test('a no cancels the proposal', function (string $text) {
    proposeAndShow($this->a, 'order', ORDER);

    customerReplies($this->a, $text)->assertJsonPath('outcome', 'cancelled');
    customerReplies($this->a, 'haan')->assertJsonPath('outcome', 'none');

    expect(Order::count())->toBe(0)->and(AiAction::sole()->status)->toBe('cancelled');
})->with(['nahi', 'No', 'nahi chahiye', 'نہیں']);

test('a yes does not count when the customer never received the details', function () {
    $summary = propose($this->a, 'order', ORDER)->json('reply');

    customerReplies($this->a, 'haan')->assertJsonPath('outcome', 'resend')->assertJsonPath('reply', $summary);
    foreach (['failed', 'queued'] as $notDelivered) {
        botSent($this->a, $summary, $notDelivered);
        customerReplies($this->a, 'haan')->assertJsonPath('outcome', 'resend');
    }

    expect(Order::count())->toBe(0);
});

test('a yes written before the details were sent does not count', function () {
    $summary = propose($this->a, 'order', ORDER)->json('reply');
    $early = says($this->a, 'haan');
    botSent($this->a, $summary);

    internalPost('turn', $this->a, $early)->assertJsonPath('outcome', 'resend');

    expect(Order::count())->toBe(0);
});

test('an old proposal expires instead of being confirmed', function () {
    proposeAndShow($this->a, 'order', ORDER);
    $this->travel(25)->hours();

    customerReplies($this->a, 'haan')->assertJsonPath('outcome', 'none')->assertJsonPath('pending', null);

    expect(Order::count())->toBe(0)->and(AiAction::sole()->status)->toBe('expired');
});

test('a corrected proposal replaces the previous one', function () {
    proposeAndShow($this->a, 'order', ORDER);
    proposeAndShow($this->a, 'order', [...ORDER, 'city' => 'Lahore']);

    customerReplies($this->a, 'haan')->assertJsonPath('outcome', 'confirmed');

    expect(Order::sole()->city)->toBe('Lahore')
        ->and(AiAction::pluck('status')->sort()->values()->all())->toBe(['confirmed', 'replaced']);
});

test('a retried message neither proposes nor commits twice', function () {
    $request = says($this->a, '2 blue kurta');
    $first = propose($this->a, 'order', ORDER, $request)->json('reply');
    $second = propose($this->a, 'order', [...ORDER, 'city' => 'Lahore'], $request)->json('reply');
    expect($second)->toBe($first)->and(AiAction::count())->toBe(1);
    internalPost('turn', $this->a, $request)->assertJsonPath('outcome', 'proposed')->assertJsonPath('reply', $first);
    botSent($this->a, $first);

    $yes = says($this->a, 'haan');
    $one = internalPost('turn', $this->a, $yes)->json();
    $two = internalPost('turn', $this->a, $yes)->json();

    expect($two)->toBe($one)->and($one['outcome'])->toBe('confirmed')->and(Order::count())->toBe(1);
});

// ------------------------------------------------------------ client isolation

test('the internal API needs the shared token and refuses to run without one configured', function () {
    $message = says($this->a, 'hi');
    $body = ['tenant_id' => (string) $this->a->tenant->id, 'thread_id' => $this->a->thread->id, 'message_id' => $message->id];

    $this->postJson('/api/internal/ai-actions/turn', $body)->assertUnauthorized();
    $this->withHeaders(['X-Internal-Token' => 'wrong'])->postJson('/api/internal/ai-actions/turn', $body)->assertUnauthorized();

    config(['services.agent.internal_token' => '']);
    $this->withHeaders(['X-Internal-Token' => ''])->postJson('/api/internal/ai-actions/turn', $body)->assertStatus(503);
});

test('a client cannot act on another client\'s conversation', function () {
    $foreign = (object) ['tenant' => $this->a->tenant, 'thread' => $this->b->thread, 'contact' => $this->b->contact];
    propose($foreign, 'order', ORDER)->assertNotFound();
    internalPost('turn', $foreign, says($foreign, 'haan'))->assertNotFound();
    internalPost('handoff', $foreign, says($foreign, 'x'), ['reason' => 'x'])->assertNotFound();

    expect(AiAction::count())->toBe(0)->and($this->b->thread->fresh()->bot_active)->toBeTrue();
});

test('a message from another conversation cannot confirm anything', function () {
    proposeAndShow($this->a, 'order', ORDER);

    internalPost('turn', $this->a, says($this->b, 'haan'))->assertNotFound();

    expect(Order::count())->toBe(0);
});

test('two clients can book the same time, one client cannot double-book it', function () {
    $slot = ['service' => 'Haircut', 'starts_at' => '2026-12-24T15:00', 'customer_name' => 'Sana'];
    $second = (object) ['tenant' => $this->a->tenant, 'channel' => $this->a->channel, ...(array) actionCustomer($this->a->tenant, $this->a->channel, '923111111111')];

    proposeAndShow($this->a, 'booking', $slot);
    proposeAndShow($second, 'booking', $slot);
    proposeAndShow($this->b, 'booking', $slot);

    customerReplies($this->a, 'haan')->assertJsonPath('outcome', 'confirmed');
    customerReplies($this->b, 'haan')->assertJsonPath('outcome', 'confirmed');
    customerReplies($second, 'haan')->assertJsonPath('outcome', 'cancelled');

    expect(Booking::count())->toBe(2);
    propose($second, 'booking', $slot)->assertJsonPath('status', 'invalid');
});

// ------------------------------------------------------------ validation and hand over

test('details that are missing or impossible are sent back as a question', function (string $type, array $details, string $problem) {
    $response = propose($this->a, $type, $details)->assertOk()->assertJsonPath('status', 'invalid');

    expect($response->json('problem'))->toContain($problem)->and(AiAction::count())->toBe(0);
})->with([
    'no address' => ['order', [...ORDER, 'address' => ''], 'address'],
    'made-up name' => ['order', [...ORDER, 'customer_name' => 'Customer'], 'customer_name is missing'],
    'made-up address' => ['order', [...ORDER, 'address' => '[Not provided]'], 'address is missing'],
    'unknown product' => ['order', [...ORDER, 'items' => [['product' => 'Red Shoes', 'quantity' => 1]]], 'Blue Kurta'],
    'zero quantity' => ['order', [...ORDER, 'items' => [['product' => 'Khussa', 'quantity' => 0]]], 'quantity'],
    'malformed items' => ['order', [...ORDER, 'items' => 'kurta'], 'items'],
    'past booking' => ['booking', ['service' => 'X', 'customer_name' => 'S', 'starts_at' => '2026-12-22T15:00'], 'future'],
    'closed day' => ['booking', ['service' => 'X', 'customer_name' => 'S', 'starts_at' => '2026-12-27T15:00'], 'open'],
    'after hours' => ['booking', ['service' => 'X', 'customer_name' => 'S', 'starts_at' => '2026-12-24T17:30'], 'open'],
    'unreadable time' => ['booking', ['service' => 'X', 'customer_name' => 'S', 'starts_at' => 'kal'], 'starts_at'],
    'follow-up too far away' => ['follow_up', ['topic' => 'X', 'due_at' => '2027-06-01T15:00'], '30 days'],
]);

test('an order goes to staff when the client has no price list', function () {
    $world = actionWorld('Charlie', ['products' => []]);

    propose($world, 'order', ORDER)->assertJsonPath('status', 'needs_staff');

    expect($world->thread->fresh()->bot_active)->toBeFalse()
        ->and(AiActionEvent::where('event', 'handed_over')->count())->toBe(1);
});

test('an order above the client\'s limit waits for staff approval', function () {
    proposeAndShow($this->a, 'order', [...ORDER, 'items' => [['product' => 'Khussa', 'quantity' => 7]]]);

    customerReplies($this->a, 'haan')->assertJsonPath('outcome', 'confirmed')->assertJsonPath('handoff', true);

    expect(Order::sole()->status)->toBe('needs_approval')
        ->and($this->a->thread->fresh()->bot_active)->toBeFalse();
});

test('a conversation that keeps going around in circles goes to staff', function () {
    foreach (range(1, 4) as $i) {
        $response = propose($this->a, 'order', ORDER);
    }

    $response->assertJsonPath('status', 'needs_staff');
    expect($this->a->thread->fresh()->bot_active)->toBeFalse();
});

test('the AI can hand over with a reason', function () {
    internalPost('handoff', $this->a, says($this->a, 'custom size?'), ['reason' => 'Asked for a custom size'])->assertOk();

    expect($this->a->thread->fresh()->status)->toBe('human_takeover')
        ->and(AiActionEvent::sole()->data['reason'])->toBe('Asked for a custom size')
        ->and(SystemNotification::sole()->message)->toContain('custom size');
});

test('nothing happens once staff took over, the customer opted out or the client switched actions off', function (Closure $change) {
    proposeAndShow($this->a, 'order', ORDER);
    $change($this->a);

    customerReplies($this->a, 'haan')->assertJsonPath('outcome', 'disabled');
    propose($this->a, 'order', ORDER)->assertJsonPath('status', 'unavailable');

    expect(Order::count())->toBe(0);
})->with([
    'staff took over' => [fn ($w) => $w->thread->update(['bot_active' => false])],
    'opted out' => [fn ($w) => $w->contact->update(['opted_out' => true])],
    'actions off' => [fn ($w) => $w->tenant->update(['settings' => ['ai_actions' => ['enabled' => false]]])],
    'manual only' => [fn ($w) => $w->tenant->update(['ai_strategy' => 'pure_manual'])],
]);

test('AI actions are off until a client switches them on', function () {
    $tenant = Tenant::create(['name' => 'New', 'email' => 'new@example.com', 'status' => 'active']);
    expect($tenant->aiConfig())->not->toHaveKey('ai_actions')
        ->and($this->a->tenant->aiConfig()['ai_actions']['products'][0]['name'])->toBe('Blue Kurta');
});

// ------------------------------------------------------------ record of what happened

test('every step is recorded and the record cannot be changed', function () {
    proposeAndShow($this->a, 'order', ORDER);
    customerReplies($this->a, 'haan');

    $events = AiActionEvent::orderBy('id')->get();
    expect($events->pluck('event')->all())->toBe(['proposed', 'confirmed'])
        ->and($events->pluck('actor')->all())->toBe(['ai', 'customer'])
        ->and($events->pluck('tenant_id')->unique()->all())->toBe([(string) $this->a->tenant->id])
        ->and(fn () => $events[0]->update(['event' => 'x']))->toThrow(LogicException::class)
        ->and(fn () => $events[0]->delete())->toThrow(LogicException::class);
});
