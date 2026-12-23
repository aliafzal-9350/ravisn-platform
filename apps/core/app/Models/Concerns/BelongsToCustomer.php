<?php

namespace App\Models\Concerns;

use App\Models\Contact;
use App\Models\Thread;
use Illuminate\Database\Eloquent\Builder;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

/** A record that belongs to one tenant's customer and conversation. */
trait BelongsToCustomer
{
    /** Restrict to one tenant; without a tenant nothing matches. */
    public function scopeForTenant(Builder $query, int|string|null $tenantId): Builder
    {
        return $query->where($this->qualifyColumn('tenant_id'), (string) $tenantId);
    }

    public function contact(): BelongsTo
    {
        return $this->belongsTo(Contact::class);
    }

    public function thread(): BelongsTo
    {
        return $this->belongsTo(Thread::class);
    }
}
