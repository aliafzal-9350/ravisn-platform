<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::table('campaigns', function (Blueprint $table) {
            $table->unsignedInteger('skipped_count')->default(0);
            // Who confirmed that these customers agreed to be messaged.
            $table->timestamp('opt_in_confirmed_at')->nullable();
            $table->foreignId('opt_in_confirmed_by')->nullable()->constrained('users')->nullOnDelete();
        });

        // Rows are only ever added.
        Schema::create('audit_logs', function (Blueprint $table) {
            $table->id();
            $table->string('tenant_id')->index();
            $table->foreignId('user_id')->nullable()->constrained()->nullOnDelete();
            $table->string('event', 60);
            $table->string('subject')->nullable();
            $table->json('details')->nullable();
            $table->timestamp('created_at')->useCurrent();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('audit_logs');
        Schema::table('campaigns', function (Blueprint $table) {
            $table->dropConstrainedForeignId('opt_in_confirmed_by');
            $table->dropColumn(['skipped_count', 'opt_in_confirmed_at']);
        });
    }
};
