<?php

namespace App\Jobs;

use App\Models\Thread;
use App\Services\Inbox\ThreadMessenger;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;

/** A fixed text to one customer: opt-out and opt-in confirmations, and "a person will reply". */
class SendAutomaticNotice implements ShouldQueue
{
    use Queueable;

    /** Never twice: a repeated notice is worse than a missing one. */
    public int $tries = 1;

    public function __construct(public string $threadId, public string $text, public string $kind)
    {
        $this->afterCommit();
    }

    public function handle(ThreadMessenger $messenger): void
    {
        $thread = Thread::with(['channelIdentity', 'contact'])->find($this->threadId);
        if (! $thread?->channelIdentity) {
            return;
        }

        $externalId = $messenger->deliver($thread, $this->text);
        $messenger->record($thread, $this->text, [
            'external_message_id' => $externalId,
            'status' => $externalId ? 'sent' : 'failed',
            'raw_payload' => ['system' => true, 'action' => $this->kind],
        ]);
    }
}
