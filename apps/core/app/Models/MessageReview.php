<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Concerns\HasUuids;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

/** How good one reply was, from 1 (bad) to 5 (very good). */
class MessageReview extends Model
{
    use HasUuids;

    protected $fillable = ['tenant_id', 'message_id', 'by_ai', 'accuracy', 'helpfulness', 'tone', 'problem', 'model'];

    protected function casts(): array
    {
        return ['by_ai' => 'boolean'];
    }

    public function message(): BelongsTo
    {
        return $this->belongsTo(Message::class);
    }
}
