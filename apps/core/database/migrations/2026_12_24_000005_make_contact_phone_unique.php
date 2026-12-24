<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\Artisan;
use Illuminate\Support\Facades\DB;

/** Leaves everything as it is when there are duplicates; the command says which. */
return new class extends Migration
{
    public function up(): void
    {
        Artisan::call('contacts:enforce-unique', [], new Symfony\Component\Console\Output\ConsoleOutput);
    }

    public function down(): void
    {
        DB::statement('DROP INDEX IF EXISTS contacts_tenant_phone_unique');
    }
};
