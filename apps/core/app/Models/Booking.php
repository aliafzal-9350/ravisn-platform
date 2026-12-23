<?php

namespace App\Models;

use App\Models\Concerns\BelongsToCustomer;
use Illuminate\Database\Eloquent\Concerns\HasUuids;
use Illuminate\Database\Eloquent\Model;

/** An appointment a customer confirmed in chat. */
class Booking extends Model
{
    use BelongsToCustomer, HasUuids;

    protected $fillable = [
        'tenant_id', 'thread_id', 'contact_id', 'ai_action_id', 'service', 'customer_name', 'starts_at', 'ends_at', 'status',
    ];

    protected function casts(): array
    {
        return ['starts_at' => 'datetime', 'ends_at' => 'datetime'];
    }
}
