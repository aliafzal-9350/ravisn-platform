<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;
use LogicException;

/** One line in the permanent record of what the AI, customers and staff did. */
class AiActionEvent extends Model
{
    public const UPDATED_AT = null;

    protected $fillable = [
        'tenant_id', 'thread_id', 'contact_id', 'ai_action_id', 'message_id', 'event', 'actor', 'user_id', 'data',
    ];

    protected function casts(): array
    {
        return ['data' => 'array', 'created_at' => 'datetime'];
    }

    protected static function booted(): void
    {
        $refuse = fn () => throw new LogicException('The AI action record cannot be changed.');
        static::updating($refuse);
        static::deleting($refuse);
    }

    /**
     * @param  AiAction|Booking|Order|FollowUp|Thread  $subject
     * @param  array<string, mixed>  $data  never names, phone numbers or addresses
     */
    public static function record(Model $subject, string $event, string $actor, array $data = [], ?string $messageId = null, ?string $userId = null): self
    {
        $isThread = $subject instanceof Thread;

        return self::create([
            'tenant_id' => $isThread ? $subject->tenantId() : $subject->tenant_id,
            'thread_id' => $isThread ? $subject->id : $subject->thread_id,
            'contact_id' => $subject->contact_id,
            'ai_action_id' => $subject instanceof AiAction ? $subject->id : $subject->ai_action_id,
            'message_id' => $messageId,
            'event' => $event,
            'actor' => $actor,
            'user_id' => $userId,
            'data' => $data,
        ]);
    }
}
