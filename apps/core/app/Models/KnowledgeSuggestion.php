<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Concerns\HasUuids;
use Illuminate\Database\Eloquent\Model;

/** A question customers asked that the knowledge base could not answer. */
class KnowledgeSuggestion extends Model
{
    use HasUuids;

    protected $fillable = ['tenant_id', 'question', 'answer', 'message_ids', 'status'];

    protected function casts(): array
    {
        return ['message_ids' => 'array'];
    }
}
