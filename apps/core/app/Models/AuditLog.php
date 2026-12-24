<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

/** Who did what and when: campaigns, settings, documents and takeovers. */
class AuditLog extends Model
{
    public const UPDATED_AT = null;

    protected $fillable = ['tenant_id', 'user_id', 'event', 'subject', 'details'];

    protected function casts(): array
    {
        return ['details' => 'array'];
    }

    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class);
    }

    /** @param  array<string, mixed>  $details */
    public static function record(User $user, string $event, ?string $subject = null, array $details = []): void
    {
        self::create([
            'tenant_id' => (string) $user->tenant_id, 'user_id' => $user->id, 'event' => $event,
            'subject' => $subject === null ? null : mb_substr($subject, 0, 255), 'details' => $details ?: null,
        ]);
    }
}
