<?php

namespace App\Models;

use App\Models\Concerns\BelongsToCustomer;
use Illuminate\Database\Eloquent\Concerns\HasUuids;
use Illuminate\Database\Eloquent\Model;

/** A cash-on-delivery order a customer confirmed in chat. */
class Order extends Model
{
    use BelongsToCustomer, HasUuids;

    protected $fillable = [
        'tenant_id', 'thread_id', 'contact_id', 'ai_action_id', 'items', 'total', 'customer_name', 'phone', 'address', 'city', 'status',
    ];

    protected function casts(): array
    {
        return ['items' => 'array', 'total' => 'decimal:2'];
    }
}
