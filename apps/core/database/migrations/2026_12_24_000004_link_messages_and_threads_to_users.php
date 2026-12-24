<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * These columns were UUIDs while users have numeric ids, so they could never
 * hold a user and are always empty. Give them the type of users.id.
 */
return new class extends Migration
{
    private const COLUMNS = ['messages' => 'user_id', 'threads' => 'assigned_user_id'];

    public function up(): void
    {
        foreach (self::COLUMNS as $table => $column) {
            if (Schema::getColumnType('users', 'id') !== 'int8' || Schema::getColumnType($table, $column) !== 'uuid') {
                continue;
            }
            Schema::table($table, fn (Blueprint $blueprint) => $blueprint->dropColumn($column));
            Schema::table($table, fn (Blueprint $blueprint) => $blueprint->foreignId($column)->nullable()->constrained('users')->nullOnDelete());
        }
    }

    public function down(): void
    {
        foreach (self::COLUMNS as $table => $column) {
            Schema::table($table, fn (Blueprint $blueprint) => $blueprint->dropConstrainedForeignId($column));
            Schema::table($table, fn (Blueprint $blueprint) => $blueprint->uuid($column)->nullable());
        }
    }
};
