<?php

namespace App\Services\Inbox;

use App\Events\MessageCreatedEvent;
use App\Models\Message;
use App\Models\Thread;
use App\Services\Meta\MetaGraphClient;
use Illuminate\Support\Facades\Log;
use Throwable;

/** Sends plain text into a conversation, on whichever channel it runs. */
class ThreadMessenger
{
    public function __construct(private MetaGraphClient $meta) {}

    /** Hands the text to Meta. Returns Meta's message id, or null when it was not accepted. */
    public function deliver(Thread $thread, string $text): ?string
    {
        $channel = $thread->channelIdentity;
        $contact = $thread->contact;

        try {
            $response = match ($thread->channel_type) {
                'whatsapp' => $this->meta->sendWhatsAppMessage($channel->external_id, $contact->phone_number ?? $contact->phone, $text, $channel->access_token),
                'instagram' => $this->meta->sendPageMessage($channel->external_id, $contact->instagram_igsid, $text, $channel->access_token),
                default => $this->meta->sendPageMessage($channel->external_id, $contact->messenger_psid, $text, $channel->access_token),
            };
        } catch (Throwable $e) {
            Log::warning('[ThreadMessenger] Sending failed: '.$e->getMessage());

            return null;
        }

        return $response['messages'][0]['id'] ?? $response['message_id'] ?? null;
    }

    /**
     * Saves an outbound message in the conversation and shows it in open inboxes.
     *
     * @param  array<string, mixed>  $attributes
     */
    public function record(Thread $thread, string $text, array $attributes): Message
    {
        $message = Message::create([
            'thread_id' => $thread->id, 'contact_id' => $thread->contact_id, 'direction' => 'outbound',
            'channel_type' => $thread->channel_type, 'message_type' => 'text', 'content' => $text, ...$attributes,
        ]);
        $thread->update(['last_message_at' => now()]);

        try {
            event(new MessageCreatedEvent($message));
        } catch (Throwable $e) {
            Log::warning('[ThreadMessenger] Live inbox update skipped: '.$e->getMessage());
        }

        return $message;
    }
}
