<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

/**
 * What the AI does for customers. An ai_action is a proposal shown to the
 * customer; only their yes turns it into a booking, an order or a follow-up.
 * ai_action_events is the permanent record of every step.
 */
return new class extends Migration
{
    public function up(): void
    {
        Schema::create('ai_actions', function (Blueprint $table) {
            $this->owner($table);
            $table->string('type', 20);
            $table->string('status', 20)->default('pending')->comment('pending, confirmed, cancelled, expired, replaced');
            $table->json('details');
            $table->string('language', 20);
            $table->text('summary')->comment('Exactly what the customer was shown');
            // The message that led to the proposal: a retried job never proposes twice.
            $table->uuid('source_message_id')->unique();
            // The message that settled it, and what we answered: a retried job gets the same answer.
            $table->uuid('closed_by_message_id')->nullable()->index();
            $table->json('result')->nullable();
            $table->timestamp('expires_at');
            $table->timestamps();
        });

        // At most one open question per conversation, so a "yes" is never ambiguous.
        DB::statement("CREATE UNIQUE INDEX ai_actions_one_pending_per_thread ON ai_actions (thread_id) WHERE status = 'pending'");

        Schema::create('bookings', function (Blueprint $table) {
            $this->owner($table);
            $table->foreignUuid('ai_action_id')->unique()->constrained('ai_actions')->cascadeOnDelete();
            $table->string('service');
            $table->string('customer_name');
            $table->timestamp('starts_at');
            $table->timestamp('ends_at');
            $table->string('status', 20)->comment('confirmed, cancelled');
            $table->timestamps();
            $table->index(['tenant_id', 'starts_at']);
        });

        Schema::create('orders', function (Blueprint $table) {
            $this->owner($table);
            $table->foreignUuid('ai_action_id')->unique()->constrained('ai_actions')->cascadeOnDelete();
            $table->json('items');
            $table->decimal('total', 12, 2);
            $table->string('customer_name');
            $table->string('phone', 50);
            $table->string('address', 500);
            $table->string('city');
            $table->string('status', 20)->comment('confirmed, needs_approval, cancelled');
            $table->timestamps();
            $table->index(['tenant_id', 'created_at']);
        });

        Schema::create('follow_ups', function (Blueprint $table) {
            $this->owner($table);
            $table->foreignUuid('ai_action_id')->unique()->constrained('ai_actions')->cascadeOnDelete();
            $table->string('topic');
            $table->text('message');
            $table->timestamp('due_at');
            $table->string('status', 20)->comment('scheduled, sending, sent, needs_staff, cancelled');
            $table->timestamps();
            $table->index(['status', 'due_at']);
        });

        // No foreign keys: the record outlives what it describes. It holds no
        // names, phone numbers or addresses.
        Schema::create('ai_action_events', function (Blueprint $table) {
            $table->id();
            $table->string('tenant_id')->index();
            $table->uuid('thread_id')->index();
            $table->uuid('contact_id');
            $table->uuid('ai_action_id')->nullable()->index();
            $table->uuid('message_id')->nullable();
            $table->string('event', 40);
            $table->string('actor', 20)->comment('ai, customer, staff, system');
            $table->string('user_id')->nullable();
            $table->json('data');
            $table->timestamp('created_at');
        });
    }

    private function owner(Blueprint $table): void
    {
        $table->uuid('id')->primary();
        // String, matching the tenant_id convention of channel_identities etc.
        $table->string('tenant_id')->index();
        $table->foreignUuid('thread_id')->constrained('threads')->cascadeOnDelete();
        $table->foreignUuid('contact_id')->constrained('contacts')->cascadeOnDelete();
    }

    public function down(): void
    {
        foreach (['ai_action_events', 'follow_ups', 'orders', 'bookings', 'ai_actions'] as $table) {
            Schema::dropIfExists($table);
        }
    }
};
