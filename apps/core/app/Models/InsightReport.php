<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Concerns\HasUuids;
use Illuminate\Database\Eloquent\Model;

/** One look back at a client's chats. */
class InsightReport extends Model
{
    use HasUuids;

    protected $fillable = [
        'tenant_id', 'status', 'topics', 'chats_total', 'chats_read', 'replies_checked', 'problem', 'finished_at',
    ];

    protected function casts(): array
    {
        return ['topics' => 'array', 'finished_at' => 'datetime'];
    }

    /** Asks for a new report. The scheduler makes it; nothing happens while another one is open. */
    public static function request(string $tenantId): bool
    {
        return (bool) self::insertOrIgnore([
            'id' => (new self)->newUniqueId(), 'tenant_id' => $tenantId, 'status' => 'waiting', 'created_at' => now(), 'updated_at' => now(),
        ]);
    }
}
