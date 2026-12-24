<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

/** What the AI finds when it looks back at a client's chats. */
return new class extends Migration
{
    public function up(): void
    {
        Schema::create('insight_reports', function (Blueprint $table) {
            $table->uuid('id')->primary();
            $table->string('tenant_id')->index();
            $table->string('status', 20)->default('waiting')->comment('waiting, running, done, failed');
            $table->json('topics')->nullable()->comment('name, summary, chats, unhappy, examples (thread ids)');
            $table->unsignedInteger('chats_total')->default(0);
            $table->unsignedInteger('chats_read')->default(0);
            $table->unsignedInteger('replies_checked')->default(0);
            $table->string('problem')->nullable();
            $table->timestamp('finished_at')->nullable();
            $table->timestamps();
        });
        DB::statement("CREATE UNIQUE INDEX insight_reports_one_open ON insight_reports (tenant_id) WHERE status IN ('waiting', 'running')");

        // Questions the AI had no answer to. Written without personal details, so they may outlive the chat.
        Schema::create('knowledge_suggestions', function (Blueprint $table) {
            $table->uuid('id')->primary();
            $table->string('tenant_id');
            $table->text('question');
            $table->text('answer')->nullable()->comment('Draft from what staff replied');
            $table->json('message_ids')->comment('The customer messages that asked this');
            $table->string('status', 20)->default('open')->comment('open, added, dismissed');
            $table->timestamps();
            $table->index(['tenant_id', 'status']);
        });

        Schema::create('message_reviews', function (Blueprint $table) {
            $table->uuid('id')->primary();
            $table->string('tenant_id');
            $table->foreignUuid('message_id')->unique()->constrained('messages')->cascadeOnDelete();
            $table->boolean('by_ai')->comment('Written by the AI, otherwise by staff');
            $table->unsignedTinyInteger('accuracy');
            $table->unsignedTinyInteger('helpfulness');
            $table->unsignedTinyInteger('tone');
            $table->string('problem', 300)->nullable();
            $table->string('model');
            $table->timestamps();
            $table->index(['tenant_id', 'created_at']);
        });
    }

    public function down(): void
    {
        foreach (['message_reviews', 'knowledge_suggestions', 'insight_reports'] as $table) {
            Schema::dropIfExists($table);
        }
    }
};
