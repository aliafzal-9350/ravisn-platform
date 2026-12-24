<?php

namespace App\Notifications;

use Illuminate\Bus\Queueable;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Notifications\Messages\MailMessage;
use Illuminate\Notifications\Notification;

/** E-mailed outside business hours, when nobody is watching the inbox. */
class CustomerNeedsPerson extends Notification implements ShouldQueue
{
    use Queueable;

    public function __construct(private string $threadId, private string $customer) {}

    /** @return list<string> */
    public function via(object $notifiable): array
    {
        return ['mail'];
    }

    public function toMail(object $notifiable): MailMessage
    {
        // The reason can quote the customer, so it stays in the inbox.
        return (new MailMessage)
            ->subject("{$this->customer} needs a person")
            ->line("{$this->customer} wrote outside your business hours and the AI handed the conversation to your team.")
            ->action('Open the conversation', url('/dashboard/inbox?thread_id='.$this->threadId));
    }
}
