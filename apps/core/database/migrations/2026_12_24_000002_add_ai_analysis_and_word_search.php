<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::table('messages', function (Blueprint $table) {
            $table->text('transcript')->nullable()->comment('What was said in an inbound voice note');
            $table->decimal('frustration_score', 4, 3)->nullable()->comment('0 calm to 1 furious, inbound only');
            $table->foreignId('campaign_id')->nullable()->index()->constrained('campaigns')->nullOnDelete();
        });

        Schema::table('campaign_recipients', function (Blueprint $table) {
            $table->timestamp('replied_at')->nullable();
        });

        Schema::create('tool_executions', function (Blueprint $table) {
            $table->uuid('id')->primary();
            $table->string('tenant_id')->nullable()->index();
            $table->foreignUuid('thread_id')->constrained('threads')->cascadeOnDelete();
            $table->uuid('message_id')->nullable()->index();
            $table->string('tool', 100);
            $table->jsonb('arguments')->comment('Without names, phone numbers and addresses');
            $table->text('result')->nullable();
            $table->string('status', 20)->comment('ok, invalid, failed');
            $table->integer('duration_ms')->default(0);
            $table->timestamp('created_at')->nullable();
        });

        // The word half of the AI's document search (BM25), kept current by PostgreSQL.
        DB::statement("ALTER TABLE knowledge_chunks ADD COLUMN tsv_content tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED");
        DB::statement('CREATE INDEX knowledge_chunks_tsv_content_idx ON knowledge_chunks USING gin (tsv_content)');
    }

    public function down(): void
    {
        DB::statement('ALTER TABLE knowledge_chunks DROP COLUMN tsv_content');
        Schema::dropIfExists('tool_executions');
        Schema::table('campaign_recipients', fn (Blueprint $table) => $table->dropColumn('replied_at'));
        Schema::table('messages', function (Blueprint $table) {
            $table->dropConstrainedForeignId('campaign_id');
            $table->dropColumn(['transcript', 'frustration_score']);
        });
    }
};
