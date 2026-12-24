<?php

namespace App\Http\Controllers\Client;

use App\Http\Controllers\Controller;
use App\Models\AiActionEvent;
use App\Models\AuditLog;
use App\Models\Booking;
use App\Models\FollowUp;
use App\Models\Order;
use App\Models\Tenant;
use App\Services\AiActions\ActionSettings;
use Illuminate\Http\RedirectResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Validation\Rule;
use Inertia\Inertia;
use Inertia\Response;

/** Where a client switches AI actions on and sees what the AI did. */
class AiActionController extends Controller
{
    private const RECORDS = ['booking' => Booking::class, 'order' => Order::class, 'follow_up' => FollowUp::class];

    /** Which status staff may give a record, and from which ones. */
    private const CHANGES = [
        'booking' => ['cancelled' => ['confirmed']],
        'order' => ['confirmed' => ['needs_approval'], 'cancelled' => ['needs_approval', 'confirmed']],
        'follow_up' => ['cancelled' => ['scheduled', 'needs_staff']],
    ];

    public function index(Request $request): Response
    {
        $tenant = $this->tenant($request);
        $settings = ActionSettings::for($tenant);
        $local = fn ($time) => $time->copy()->setTimezone($settings->timezone)->format('D j M Y, g:i A');
        $latest = fn (string $model) => $model::forTenant($tenant->id)->with('contact')->latest()->limit(50)->get();

        return Inertia::render('client/ai-actions/index', [
            'settings' => $settings->toArray(),
            'bookings' => $latest(Booking::class)->map(fn (Booking $b) => [
                'id' => $b->id, 'customer' => $b->customer_name, 'details' => $b->service, 'when' => $local($b->starts_at), 'status' => $b->status,
            ]),
            'orders' => $latest(Order::class)->map(fn (Order $o) => [
                'id' => $o->id, 'customer' => "{$o->customer_name}, {$o->phone}",
                'details' => implode(', ', array_map(fn ($i) => "{$i['quantity']} x {$i['name']}", $o->items)).' · Rs '.number_format((float) $o->total)." · {$o->address}, {$o->city}",
                'when' => $local($o->created_at), 'status' => $o->status,
            ]),
            'followUps' => $latest(FollowUp::class)->map(fn (FollowUp $f) => [
                'id' => $f->id, 'customer' => $f->contact->full_name, 'details' => $f->topic, 'when' => $local($f->due_at), 'status' => $f->status,
            ]),
            'events' => AiActionEvent::where('tenant_id', (string) $tenant->id)->latest('id')->limit(50)->get()->map(fn (AiActionEvent $e) => [
                'id' => $e->id, 'event' => $e->event, 'actor' => $e->actor, 'type' => $e->data['type'] ?? null,
                'reason' => $e->data['reason'] ?? null, 'when' => $local($e->created_at),
            ]),
        ]);
    }

    public function updateSettings(Request $request): RedirectResponse
    {
        $validated = $request->validate([
            'enabled' => ['required', 'boolean'],
            'timezone' => ['required', 'timezone'],
            'order_approval_limit' => ['required', 'numeric', 'min:0', 'max:100000000'],
            'products' => ['present', 'array', 'max:100'],
            'products.*.name' => ['required', 'string', 'max:80', 'distinct:ignore_case'],
            'products.*.price' => ['required', 'numeric', 'gt:0', 'max:100000000'],
            'products.*.available' => ['boolean'],
            'booking.days' => ['present', 'array'],
            'booking.days.*' => ['integer', 'between:1,7', 'distinct'],
            'booking.open' => ['required', 'date_format:H:i'],
            'booking.close' => ['required', 'date_format:H:i', 'after:booking.open'],
            'booking.slot_minutes' => ['required', 'integer', 'between:5,480'],
        ]);

        // Under a lock, because other pages save into the same settings column.
        DB::transaction(function () use ($request, $validated) {
            $tenant = Tenant::whereKey($this->tenant($request)->id)->lockForUpdate()->first();
            $tenant->update(['settings' => [...($tenant->settings ?? []), 'ai_actions' => $validated]]);
        });

        AuditLog::record($request->user(), 'settings.ai_actions_changed');

        return back()->with('toast', ['type' => 'success', 'message' => 'AI action settings saved.']);
    }

    public function update(Request $request, string $type, string $id): RedirectResponse
    {
        $status = $request->validate(['status' => ['required', Rule::in(array_keys(self::CHANGES[$type]))]])['status'];

        DB::transaction(function () use ($request, $type, $id, $status) {
            $record = self::RECORDS[$type]::forTenant($this->tenant($request)->id)->lockForUpdate()->findOrFail($id);
            abort_unless(in_array($record->status, self::CHANGES[$type][$status], true), 409, 'This record has changed. Reload the page.');
            $record->update(['status' => $status]);
            AiActionEvent::record($record, "{$type}_{$status}", 'staff', ['type' => $type], userId: (string) $request->user()->id);
        });

        return back()->with('toast', ['type' => 'success', 'message' => 'Saved. The customer is not messaged automatically, so let them know in the inbox.']);
    }

    private function tenant(Request $request): Tenant
    {
        return $request->user()->tenant ?? abort(403, 'Your account is not attached to a workspace.');
    }
}
