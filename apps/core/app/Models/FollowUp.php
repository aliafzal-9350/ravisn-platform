<?php

namespace App\Models;

use App\Models\Concerns\BelongsToCustomer;
use Illuminate\Database\Eloquent\Concerns\HasUuids;
use Illuminate\Database\Eloquent\Model;

/** A message the customer asked us to send later. */
class FollowUp extends Model
{
    use BelongsToCustomer, HasUuids;

    protected $fillable = [
        'tenant_id', 'thread_id', 'contact_id', 'ai_action_id', 'topic', 'message', 'due_at', 'status',
    ];

    protected function casts(): array
    {
        return ['due_at' => 'datetime'];
    }
}
