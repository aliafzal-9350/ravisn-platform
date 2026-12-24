<?php

namespace App\Services\Inbox;

use App\Jobs\SendAutomaticNotice;
use App\Models\AiAction;
use App\Models\Contact;
use App\Models\Thread;

/** STOP and START: the customer decides whether this business may message them. */
class MessagingConsent
{
    private const STOPPED = "You have been unsubscribed and will not get more messages from us. Reply START to subscribe again.\n\nAap ko ab hamari taraf se messages nahi aayenge. Dobara shuru karne ke liye START likhein.";

    private const STARTED = "You are subscribed again. How can we help?\n\nAap dobara subscribe ho gaye hain. Hum aap ki kya madad kar sakte hain?";

    public function __construct(private ThreadMessenger $messenger) {}

    /** Returns true when the message was only such a word, so nobody else has to answer it. */
    public function handle(Thread $thread, Contact $contact, ?string $text): bool
    {
        $word = mb_strtolower(trim((string) $text, " \t\n\r.!"));

        if (in_array($word, ['stop', 'unsubscribe', 'cancel'], true)) {
            // "cancel" while an order or booking waits for a yes is about that, not about messages.
            if ($word === 'cancel' && $this->answersProposal($thread)) {
                return false;
            }
            $contact->update(['opted_out' => true]);
            $thread->update(['bot_active' => false]);
            $this->messenger->record($thread, 'Customer opted out', ['status' => 'delivered', 'raw_payload' => ['system' => true, 'action' => 'opt_out']]);
            SendAutomaticNotice::dispatch((string) $thread->id, self::STOPPED, 'opt_out_confirmation');

            return true;
        }

        if (in_array($word, ['start', 'subscribe', 'unstop'], true) && $contact->is_opted_out) {
            $contact->update(['opted_out' => false]);
            $thread->update(['bot_active' => true, 'status' => 'open']);
            $this->messenger->record($thread, 'Customer opted in again', ['status' => 'delivered', 'raw_payload' => ['system' => true, 'action' => 'opt_in']]);
            SendAutomaticNotice::dispatch((string) $thread->id, self::STARTED, 'opt_in_confirmation');

            return true;
        }

        return false;
    }

    private function answersProposal(Thread $thread): bool
    {
        return AiAction::where('thread_id', $thread->id)->where('status', 'pending')->where('expires_at', '>', now())->exists();
    }
}
