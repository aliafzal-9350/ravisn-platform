<?php

namespace App\Console\Commands;

use App\Models\AiActionEvent;
use App\Models\FollowUp;
use App\Models\SystemNotification;
use App\Models\Tenant;
use App\Services\AiActions\ActionSettings;
use App\Services\Inbox\ThreadMessenger;
use Illuminate\Console\Attributes\Description;
use Illuminate\Console\Attributes\Signature;
use Illuminate\Console\Command;

#[Signature('follow-ups:send-due')]
#[Description('Send the follow-ups customers asked for, or hand them to staff when the AI may not send them.')]
class SendDueFollowUps extends Command
{
    public function handle(ThreadMessenger $messenger): int
    {
        // A previous run stopped half-way: it may have been delivered, so a
        // person checks instead of the customer possibly getting it twice.
        FollowUp::where('status', 'sending')->where('updated_at', '<', now()->subMinutes(10))
            ->eachById(fn (FollowUp $followUp) => $this->giveToStaff($followUp, 'sending was interrupted, so check whether it arrived'));

        FollowUp::where('status', 'scheduled')->where('due_at', '<=', now())->eachById(function (FollowUp $followUp) use ($messenger) {
            // Claim it, so an overlapping run cannot send it as well.
            if (FollowUp::whereKey($followUp->id)->where('status', 'scheduled')->update(['status' => 'sending']) === 1) {
                $this->send($followUp->refresh(), $messenger);
            }
        });

        return self::SUCCESS;
    }

    private function send(FollowUp $followUp, ThreadMessenger $messenger): void
    {
        $contact = $followUp->contact;
        $thread = $followUp->thread;
        $channel = $thread->channelIdentity;
        $tenant = Tenant::find($followUp->tenant_id);

        if ($contact->is_opted_out) {
            $followUp->update(['status' => 'cancelled']);
            AiActionEvent::record($followUp, 'follow_up_cancelled', 'system', ['reason' => 'opted_out']);

            return;
        }

        $obstacle = match (true) {
            ! $tenant || ! $tenant->aiRepliesEnabled() || ! ActionSettings::for($tenant)->enabled => 'AI actions are switched off',
            ! $thread->bot_active => 'your team is handling this conversation',
            // Meta only allows free text within 24 hours of the customer's last message.
            ! $contact->last_inbound_at || $contact->last_inbound_at->lt(now()->subHours(24)) => 'the 24-hour messaging window has closed, so it needs an approved template',
            ! $channel?->is_active => 'the channel is not connected',
            default => null,
        };
        if ($obstacle) {
            $this->giveToStaff($followUp, $obstacle);

            return;
        }

        $externalId = $messenger->deliver($thread, $followUp->message);
        if (! $externalId) {
            $this->giveToStaff($followUp, 'Meta did not accept the message');

            return;
        }

        $message = $messenger->record($thread, $followUp->message, [
            'external_message_id' => $externalId, 'status' => 'sent', 'is_ai_generated' => true, 'ai_model' => 'follow_up',
        ]);
        $followUp->update(['status' => 'sent']);
        AiActionEvent::record($followUp, 'follow_up_sent', 'system', [], (string) $message->id);
    }

    private function giveToStaff(FollowUp $followUp, string $why): void
    {
        $followUp->update(['status' => 'needs_staff']);
        AiActionEvent::record($followUp, 'follow_up_needs_staff', 'system', ['reason' => $why]);
        SystemNotification::create([
            'tenant_id' => $followUp->tenant_id,
            'title' => 'Follow-up needs you',
            'message' => "Please follow up with {$followUp->contact->full_name} about \"{$followUp->topic}\": {$why}.",
            'type' => 'warning',
        ]);
    }
}
