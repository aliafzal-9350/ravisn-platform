<?php

namespace App\Services\AiActions;

use App\Models\AiAction;
use App\Models\AiActionEvent;
use App\Models\Booking;
use App\Models\FollowUp;
use App\Models\Message;
use App\Models\Order;
use App\Models\SystemNotification;
use App\Models\Tenant;
use App\Models\Thread;
use App\Services\AI\AiIntelligenceEngine;
use Carbon\CarbonImmutable;
use Illuminate\Support\Facades\DB;

/**
 * Lets the AI act for a customer, in two steps: it proposes, the customer says
 * yes. The AI can only propose. The commit happens here, and only for a clear
 * yes the customer wrote after receiving the exact details.
 */
class ActionService
{
    /** Stages the AI may set, in order. Also in apps/agent action_nodes.py. */
    public const LEAD_STAGES = ['New Lead', 'Qualified Opportunity', 'Enterprise Lead (High Priority)', 'Discovery Call Booked'];

    private const PENDING_HOURS = 24;

    /** Proposals in one hour without a yes before a person should take over. */
    private const MAX_OPEN_PROPOSALS = 3;

    public function __construct(private AiIntelligenceEngine $escalation) {}

    /**
     * A customer message arrived: settle the open proposal if it answers it.
     *
     * @return array<string, mixed> outcome is one of disabled, none, proposed,
     *                              resend, confirmed, cancelled
     */
    public function turn(Tenant $tenant, Thread $thread, Message $message): array
    {
        $result = DB::transaction(function () use ($tenant, $thread, $message) {
            $thread = $this->lock($thread);

            $settled = AiAction::where('thread_id', $thread->id)->where('closed_by_message_id', $message->id)->first();
            if ($settled) {
                return $settled->result;
            }
            if (! $this->mayAct($tenant, $thread)) {
                return ['outcome' => 'disabled'];
            }

            $action = $this->pending($thread);
            if ($action === null) {
                return ['outcome' => 'none', 'pending' => null, 'recent' => $this->recent($tenant, $thread)];
            }
            if ($action->source_message_id === $message->id) {
                return ['outcome' => 'proposed', 'reply' => $action->summary, 'handoff' => false];
            }

            return match (CustomerAnswer::read($message->content)) {
                'yes' => $this->customerSaw($action, $message)
                    ? $this->commit($tenant, $action, $message)
                    : ['outcome' => 'resend', 'reply' => $action->summary, 'handoff' => false],
                'no' => $this->close($action, $message, 'cancelled', 'customer', $this->say($action,
                    'Theek hai, yeh nahi kiya. Kuch aur chahiye to batayein.', 'No problem, I did not go ahead. Let me know if you need anything else.',
                    'ٹھیک ہے، یہ نہیں کیا۔ کچھ اور چاہیے تو بتائیں۔')),
                default => [
                    'outcome' => 'none',
                    'pending' => ['type' => $action->type, 'summary' => $action->summary],
                    'recent' => $this->recent($tenant, $thread),
                ],
            };
        });

        if (($result['handoff'] ?? false) && $thread->fresh()->bot_active) {
            $this->escalate($thread, 'An order above the approval limit is waiting for your decision.');
        }

        return $result;
    }

    /**
     * The AI collected everything: save the proposal and return the text the
     * customer must confirm. Replaces an earlier open proposal.
     *
     * @param  array<string, mixed>  $input
     * @return array<string, mixed> status is one of proposed, invalid, needs_staff, unavailable
     */
    public function propose(Tenant $tenant, Thread $thread, Message $message, string $type, array $input, string $language): array
    {
        $result = DB::transaction(function () use ($tenant, $thread, $message, $type, $input, $language) {
            $thread = $this->lock($thread);
            if (! $this->mayAct($tenant, $thread)) {
                return ['status' => 'unavailable'];
            }

            $existing = AiAction::where('source_message_id', $message->id)->first();
            if ($existing) {
                return ['status' => 'proposed', 'reply' => $existing->summary];
            }

            $settings = ActionSettings::for($tenant);
            if ($type === 'order' && $settings->products === []) {
                return ['status' => 'needs_staff', 'reason' => 'The customer wants to order, but there is no price list on the AI Actions page.'];
            }

            $open = AiAction::where('thread_id', $thread->id)->whereIn('status', ['pending', 'replaced'])->where('created_at', '>', now()->subHour())->count();
            if ($open >= self::MAX_OPEN_PROPOSALS) {
                return ['status' => 'needs_staff', 'reason' => 'The AI could not agree the details with the customer.'];
            }

            $details = new ActionDetails((string) $tenant->id, $settings, $thread->contact);
            try {
                $checked = $details->check($type, $input);
            } catch (InvalidDetails $problem) {
                return ['status' => 'invalid', 'problem' => $problem->getMessage()];
            }

            $summary = $details->summary($type, $checked, $language);
            // Instagram cuts messages at 1000 characters; never ask for a yes to half the details.
            if (mb_strlen($summary) > 950) {
                return ['status' => 'needs_staff', 'reason' => 'The details are too long for the AI to confirm in one message.'];
            }

            if ($previous = $this->pending($thread)) {
                $previous->update(['status' => 'replaced']);
                AiActionEvent::record($previous, 'replaced', 'ai', [], $message->id);
            }

            $action = AiAction::create([
                'tenant_id' => (string) $tenant->id, 'thread_id' => $thread->id, 'contact_id' => $thread->contact_id,
                'type' => $type, 'status' => 'pending', 'details' => $checked, 'language' => $language, 'summary' => $summary,
                'source_message_id' => $message->id, 'expires_at' => now()->addHours(self::PENDING_HOURS),
            ]);
            AiActionEvent::record($action, 'proposed', 'ai', $this->facts($action), $message->id);

            return ['status' => 'proposed', 'reply' => $summary];
        });

        if ($result['status'] === 'needs_staff') {
            $this->handOver($tenant, $thread, $message, $result['reason']);
        }

        return $result;
    }

    public function handOver(Tenant $tenant, Thread $thread, Message $message, string $reason): void
    {
        // Staff already have it: do not alert them twice.
        if (! $thread->fresh()->bot_active) {
            return;
        }
        AiActionEvent::record($thread, 'handed_over', 'ai', ['reason' => $reason], $message->id);
        $this->escalate($thread, $reason);
    }

    /**
     * Note how far the AI thinks this lead is. Only forward, and only up to a
     * booked call: contracts and won deals are for staff to record.
     */
    public function setLeadStage(Tenant $tenant, Thread $thread, Message $message, string $stage, string $reason): string
    {
        $contact = $thread->contact;
        $from = $contact->lead_stage;
        $position = array_search($from, self::LEAD_STAGES, true);
        if ($position === false || array_search($stage, self::LEAD_STAGES, true) <= $position) {
            return $from;
        }

        $contact->update(['lead_stage' => $stage]);
        AiActionEvent::record($thread, 'lead_stage_changed', 'ai', ['from' => $from, 'to' => $stage, 'reason' => $reason], $message->id);

        return $stage;
    }

    private function escalate(Thread $thread, string $reason): void
    {
        $this->escalation->triggerHumanEscalation($thread->fresh(), $reason);
    }

    /** One step at a time per conversation. */
    private function lock(Thread $thread): Thread
    {
        return Thread::whereKey($thread->id)->lockForUpdate()->firstOrFail();
    }

    private function mayAct(Tenant $tenant, Thread $thread): bool
    {
        return ActionSettings::for($tenant)->enabled
            && $tenant->aiRepliesEnabled()
            && $thread->bot_active
            && ! $thread->contact->is_opted_out;
    }

    private function pending(Thread $thread): ?AiAction
    {
        $action = AiAction::where('thread_id', $thread->id)->where('status', 'pending')->first();

        if ($action?->expires_at->isPast()) {
            $action->update(['status' => 'expired']);
            AiActionEvent::record($action, 'expired', 'system');

            return null;
        }

        return $action;
    }

    /** Did the exact details reach the customer before they wrote this? */
    private function customerSaw(AiAction $action, Message $message): bool
    {
        return Message::where('thread_id', $action->thread_id)
            ->where('direction', 'outbound')
            ->where('content', $action->summary)
            ->whereIn('status', ['sent', 'delivered', 'read'])
            // The agent stores microseconds, Laravel whole seconds.
            ->where('created_at', '<', $message->created_at->copy()->addSecond())
            ->exists();
    }

    /** @return array<string, mixed> */
    private function commit(Tenant $tenant, AiAction $action, Message $message): array
    {
        $settings = ActionSettings::for($tenant);
        $details = $action->details;
        $owner = [
            'tenant_id' => $action->tenant_id, 'thread_id' => $action->thread_id,
            'contact_id' => $action->contact_id, 'ai_action_id' => $action->id,
        ];
        $handoff = false;

        if ($action->type === 'booking') {
            // Two customers of one client can say yes at the same moment.
            Tenant::whereKey($tenant->id)->lockForUpdate()->first();
            $checker = new ActionDetails($action->tenant_id, $settings, $action->contact);
            $start = CarbonImmutable::parse($details['starts_at']);
            if ($start->isPast() || ! $checker->slotIsFree($start)) {
                return $this->close($action, $message, 'cancelled', 'system', $this->say($action,
                    'Maazrat, yeh waqt ab available nahi raha. Koi aur waqt batayein.', 'Sorry, that time is no longer available. Which other time suits you?',
                    'معذرت، یہ وقت اب دستیاب نہیں رہا۔ کوئی اور وقت بتائیں۔'));
            }

            Booking::create([...$owner, ...$details, 'status' => 'confirmed']);
            // The Bookings page shows the contact's next meeting from here.
            $contact = $action->contact;
            $contact->update(['custom_attributes' => [
                ...($contact->custom_attributes ?? []),
                'meeting_scheduled_at' => $start->setTimezone($settings->timezone)->format('Y-m-d H:i'),
            ]]);
            $when = $checker->localTime($start);
            $reply = $this->say($action, "Aap ki booking confirm ho gayi: {$when}. Shukriya!", "Your booking is confirmed: {$when}. Thank you!", "آپ کی بکنگ کنفرم ہو گئی: {$when}۔ شکریہ!");
            $notice = "{$contact->full_name} booked {$details['service']} for {$when}.";
        } elseif ($action->type === 'order') {
            $handoff = $details['total'] > $settings->orderApprovalLimit;
            Order::create([...$owner, ...$details, 'status' => $handoff ? 'needs_approval' : 'confirmed']);
            $total = ActionDetails::rupees($details['total']);
            $reply = $handoff
                ? $this->say($action, "Shukriya! Aap ka order ({$total}) hamari team ko mil gaya hai. Woh jald aap se final confirmation ke liye raabta karegi.", "Thank you! Our team has your order ({$total}) and will contact you soon with the final confirmation.", "شکریہ! آپ کا آرڈر ({$total}) ہماری ٹیم کو مل گیا ہے۔ وہ جلد حتمی تصدیق کے لیے آپ سے رابطہ کرے گی۔")
                : $this->say($action, "Aap ka order confirm ho gaya. Total {$total}, cash on delivery. Shukriya!", "Your order is confirmed. Total {$total}, cash on delivery. Thank you!", "آپ کا آرڈر کنفرم ہو گیا۔ کل رقم {$total}، کیش آن ڈیلیوری۔ شکریہ!");
            $notice = "{$action->contact->full_name} ordered for {$total}.".($handoff ? ' It needs your approval.' : '');
        } else {
            FollowUp::create([...$owner, ...$details, 'status' => 'scheduled', 'message' => $this->say($action,
                "Assalam o Alaikum! Aap ne kaha tha ke hum aap ko is baare mein message karein: {$details['topic']}. Kya hum madad kar sakte hain?",
                "Hello! You asked us to message you about: {$details['topic']}. How can we help?",
                "السلام علیکم! آپ نے کہا تھا کہ ہم آپ کو اس بارے میں میسج کریں: {$details['topic']}۔ کیا ہم مدد کر سکتے ہیں؟")]);
            $when = (new ActionDetails($action->tenant_id, $settings, $action->contact))->localTime($details['due_at']);
            $reply = $this->say($action, "Theek hai, hum {$when} par aap se raabta karenge.", "Done, we will contact you on {$when}.", "ٹھیک ہے، ہم {$when} پر آپ سے رابطہ کریں گے۔");
            $notice = "{$action->contact->full_name} asked for a follow-up on {$when}.";
        }

        SystemNotification::create([
            'tenant_id' => $action->tenant_id, 'title' => 'New '.str_replace('_', '-', $action->type).' from the AI', 'message' => $notice, 'type' => 'info',
        ]);

        return $this->close($action, $message, 'confirmed', 'customer', $reply, $handoff);
    }

    /** @return array<string, mixed> */
    private function close(AiAction $action, Message $message, string $status, string $actor, string $reply, bool $handoff = false): array
    {
        $result = ['outcome' => $status, 'reply' => $reply, 'handoff' => $handoff];
        $action->update(['status' => $status, 'closed_by_message_id' => $message->id, 'result' => $result]);
        AiActionEvent::record($action, $status, $actor, $this->facts($action), $message->id);

        return $result;
    }

    private function say(AiAction $action, string $romanUrdu, string $english, string $urdu): string
    {
        return match ($action->language) {
            'english' => $english, 'urdu' => $urdu, default => $romanUrdu,
        };
    }

    /** What the record keeps about a proposal: no names, numbers or addresses. */
    private function facts(AiAction $action): array
    {
        return ['type' => $action->type, ...array_intersect_key($action->details, array_flip(['starts_at', 'due_at', 'items', 'total']))];
    }

    /**
     * This customer's latest records, so the AI can answer "mera order kahan hai".
     *
     * @return list<string>
     */
    private function recent(Tenant $tenant, Thread $thread): array
    {
        $details = new ActionDetails((string) $tenant->id, ActionSettings::for($tenant), $thread->contact);
        $latest = fn (string $model) => $model::forTenant($tenant->id)->where('contact_id', $thread->contact_id)->latest()->limit(3)->get();

        return [
            ...$latest(Booking::class)->map(fn ($b) => "Booking: {$b->service}, {$details->localTime($b->starts_at)}, {$b->status}"),
            ...$latest(Order::class)->map(fn ($o) => 'Order: '.implode(', ', array_map(fn ($i) => "{$i['quantity']} x {$i['name']}", $o->items)).', '.ActionDetails::rupees((float) $o->total).", {$o->status}"),
            ...$latest(FollowUp::class)->map(fn ($f) => "Follow-up: {$f->topic}, {$details->localTime($f->due_at)}, {$f->status}"),
        ];
    }
}
