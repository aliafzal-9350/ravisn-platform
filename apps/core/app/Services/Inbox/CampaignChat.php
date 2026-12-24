<?php

namespace App\Services\Inbox;

use App\Models\Campaign;
use App\Models\CampaignRecipient;
use App\Models\ChannelIdentity;
use App\Models\Contact;
use App\Models\Message;
use App\Models\MessageTemplate;
use App\Models\Thread;

/**
 * Puts campaign messages into the customer's conversation, so staff and the AI
 * know what the customer is answering, and counts who answered.
 */
class CampaignChat
{
    /** An answer this many days after the message still counts for the campaign. */
    private const REPLY_DAYS = 7;

    public function save(Campaign $campaign, CampaignRecipient $recipient, ?Contact $contact, string $text, ?string $externalId): void
    {
        $channel = ChannelIdentity::forTenant($campaign->tenant_id)
            ->where('channel_type', 'whatsapp')
            ->where('external_id', $campaign->whatsappAccount->phone_number_id)
            ->first();
        if (! $channel) {
            return;
        }

        // Inbound messages find their contact by these digits.
        $phone = self::digits($recipient->phone_number);
        $contact ??= Contact::create(['tenant_id' => $campaign->tenant_id, 'phone_number' => $phone, 'phone' => $phone]);
        $thread = Thread::firstOrCreate(
            ['contact_id' => $contact->id, 'channel_identity_id' => $channel->id],
            ['channel_type' => 'whatsapp', 'status' => 'open', 'bot_active' => true, 'last_message_at' => now()],
        );

        // last_message_at stays: a broadcast must not push waiting customers down the inbox.
        Message::create([
            'thread_id' => $thread->id, 'contact_id' => $contact->id, 'direction' => 'outbound', 'channel_type' => 'whatsapp',
            'message_type' => $campaign->message_type === 'direct' ? 'text' : 'template', 'content' => $text,
            'external_message_id' => $externalId, 'status' => 'sent', 'campaign_id' => $campaign->id,
            'raw_payload' => ['source' => 'campaign_broadcast'],
        ]);
    }

    /** The template's text as this customer received it. */
    public static function templateText(MessageTemplate $template, array $variables): string
    {
        $components = is_string($template->components) ? json_decode($template->components, true) : $template->components;
        $body = collect($components)->first(fn ($part) => strtoupper($part['type'] ?? '') === 'BODY')['text'] ?? '';
        $values = array_values($variables);
        $next = 0;

        return preg_replace_callback('/\{\{[^}]+\}\}/', function (array $match) use ($values, &$next) {
            return (string) ($values[$next++] ?? $match[0]);
        }, $body);
    }

    /** The customer wrote: credit the newest campaign message they received lately. */
    public function markReplied(Contact $contact): void
    {
        $phone = self::digits($contact->phone_number ?? $contact->phone);
        if ($phone === '') {
            return;
        }

        CampaignRecipient::whereIn('phone_number', [$phone, "+{$phone}"])
            ->whereHas('campaign', fn ($campaign) => $campaign->where('tenant_id', $contact->tenant_id))
            ->where('sent_at', '>', now()->subDays(self::REPLY_DAYS))
            ->latest('sent_at')
            ->first()
            ?->update(['replied_at' => now()]);
    }

    private static function digits(?string $phone): string
    {
        return preg_replace('/\D/', '', (string) $phone);
    }
}
