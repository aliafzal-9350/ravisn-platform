<?php

namespace App\Console\Commands;

use App\Events\MessageCreatedEvent;
use App\Models\AiActionEvent;
use App\Models\FollowUp;
use App\Models\Message;
use App\Models\SystemNotification;
use App\Models\Tenant;
use App\Services\AiActions\ActionSettings;
use App\Services\Meta\MetaGraphClient;
use Illuminate\Console\Attributes\Description;
use Illuminate\Console\Attributes\Signature;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\Log;
use Throwable;

#[Signature('follow-ups:send-due')]
#[Description('Send the follow-ups customers asked for, or hand them to staff when the AI may not send them.')]
class SendDueFollowUps extends Command
{
    public function handle(MetaGraphClient $meta): int
    {
        // A previous run stopped half-way: it may have been delivered, so a
        // person checks instead of the customer possibly getting it twice.
        FollowUp::where('status', 'sending')->where('updated_at', '<', now()->subMinutes(10))
            ->eachById(fn (FollowUp $followUp) => $this->giveToStaff($followUp, 'sending was interrupted, so check whether it arrived'));

        FollowUp::where('status', 'scheduled')->where('due_at', '<=', now())->eachById(function (FollowUp $followUp) use ($meta) {
            // Claim it, so an overlapping run cannot send it as well.
            if (FollowUp::whereKey($followUp->id)->where('status', 'scheduled')->update(['status' => 'sending']) === 1) {
                $this->send($followUp->refresh(), $meta);
            }
        });

        return self::SUCCESS;
    }

    private function send(FollowUp $followUp, MetaGraphClient $meta): void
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

        try {
            $response = match ($thread->channel_type) {
                'whatsapp' => $meta->sendWhatsAppMessage($channel->external_id, $contact->phone_number, $followUp->message, $channel->access_token),
                'instagram' => $meta->sendPageMessage($channel->external_id, $contact->instagram_igsid, $followUp->message, $channel->access_token),
                default => $meta->sendPageMessage($channel->external_id, $contact->messenger_psid, $followUp->message, $channel->access_token),
            };
        } catch (Throwable $e) {
            Log::warning('[SendDueFollowUps] Sending failed: '.$e->getMessage());
            $response = [];
        }

        $externalId = $response['messages'][0]['id'] ?? $response['message_id'] ?? null;
        if (! $externalId) {
            $this->giveToStaff($followUp, 'Meta did not accept the message');

            return;
        }

        $message = Message::create([
            'thread_id' => $thread->id, 'contact_id' => $contact->id, 'direction' => 'outbound', 'channel_type' => $thread->channel_type,
            'external_message_id' => $externalId, 'message_type' => 'text', 'content' => $followUp->message, 'status' => 'sent',
            'is_ai_generated' => true, 'ai_model' => 'follow_up',
        ]);
        $followUp->update(['status' => 'sent']);
        $thread->update(['last_message_at' => now()]);
        AiActionEvent::record($followUp, 'follow_up_sent', 'system', [], (string) $message->id);

        try {
            event(new MessageCreatedEvent($message));
        } catch (Throwable $e) {
            Log::warning('[SendDueFollowUps] Live inbox update skipped: '.$e->getMessage());
        }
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
