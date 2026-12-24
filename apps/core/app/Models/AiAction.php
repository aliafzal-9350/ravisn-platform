<?php

namespace App\Models;

use App\Models\Concerns\BelongsToCustomer;
use Illuminate\Database\Eloquent\Concerns\HasUuids;
use Illuminate\Database\Eloquent\Model;

/** Something the AI offered to do; it only happens once the customer says yes. */
class AiAction extends Model
{
    use BelongsToCustomer, HasUuids;

    protected $fillable = [
        'tenant_id', 'thread_id', 'contact_id', 'type', 'status', 'details', 'language', 'summary',
        'source_message_id', 'closed_by_message_id', 'result', 'expires_at',
    ];

    protected function casts(): array
    {
        return ['details' => 'array', 'result' => 'array', 'expires_at' => 'datetime'];
    }
}
