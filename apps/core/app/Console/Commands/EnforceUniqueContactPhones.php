<?php

namespace App\Console\Commands;

use Illuminate\Console\Command;
use Illuminate\Support\Facades\DB;

/** Adds the rule "one contact per phone number and business", however the number is written. */
class EnforceUniqueContactPhones extends Command
{
    private const DIGITS = "regexp_replace(coalesce(nullif(phone_number, ''), phone), '\\D', '', 'g')";

    protected $signature = 'contacts:enforce-unique';

    protected $description = 'Allow each phone number once per business, or list the numbers that are there twice';

    public function handle(): int
    {
        $digits = self::DIGITS;
        // Which of two contacts is the right one is for the business to decide.
        $duplicates = DB::select("SELECT tenant_id, {$digits} AS digits, count(*) AS contacts FROM contacts
            WHERE {$digits} <> '' GROUP BY 1, 2 HAVING count(*) > 1 ORDER BY 3 DESC LIMIT 100");
        if ($duplicates !== []) {
            $this->warn('These numbers have more than one contact, so the rule was not added. Delete the extra ones on the Contacts page and run this again.');
            // Not the whole number: this output may end up in a log.
            $this->table(['Business', 'Number ends with', 'Contacts'], array_map(
                fn ($row) => [$row->tenant_id, substr($row->digits, -4), $row->contacts], $duplicates));

            return self::FAILURE;
        }

        DB::statement("CREATE UNIQUE INDEX IF NOT EXISTS contacts_tenant_phone_unique ON contacts (tenant_id, ({$digits})) WHERE {$digits} <> ''");
        $this->info('Each phone number is allowed once per business.');

        return self::SUCCESS;
    }
}
