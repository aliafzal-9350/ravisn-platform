<?php

namespace App\Services\Campaigns;

use App\Models\Contact;
use App\Models\Tenant;
use App\Support\PhoneNumber;
use Illuminate\Support\Str;

/** Checks a list of customers before a campaign: who is sent to, and who is not and why. */
final class RecipientList
{
    public const MAX_ROWS = 20000;

    private const PHONE_HEADERS = ['phone', 'phone_number', 'phone number', 'number', 'mobile', 'whatsapp', 'whatsapp number'];

    /** @var list<array{phone_number: string, name: string, variables: list<string>}> */
    public array $valid = [];

    /** @var list<array{row: int, name: string, phone: string, reason: string}> */
    public array $rejected = [];

    /** @var array{valid: int, invalid: int, duplicate: int, opted_out: int} */
    public array $summary = ['valid' => 0, 'invalid' => 0, 'duplicate' => 0, 'opted_out' => 0];

    /**
     * A CSV with a header row: "name" and "phone", then any further columns for
     * further template placeholders.
     *
     * @throws \InvalidArgumentException with a message for the person who uploaded it
     */
    public static function fromCsv(Tenant $tenant, string $path): self
    {
        $handle = fopen($path, 'r');
        $header = fgetcsv($handle, escape: '') ?: [];
        $header = array_map(fn ($cell) => mb_strtolower(trim(preg_replace('/^\x{FEFF}/u', '', (string) $cell) ?? '')), $header);
        $phoneAt = array_find_key($header, fn ($cell) => in_array($cell, self::PHONE_HEADERS, true));
        $nameAt = array_search('name', $header, true);
        if ($phoneAt === null) {
            throw new \InvalidArgumentException('The first row must name the columns "name" and "phone". Download the sample file to see the format.');
        }

        $rows = [];
        while (($cells = fgetcsv($handle, escape: '')) !== false) {
            if (trim(implode('', $cells)) === '') {
                continue;
            }
            if (count($rows) === self::MAX_ROWS) {
                throw new \InvalidArgumentException('A list can hold up to '.number_format(self::MAX_ROWS).' customers. Split this file and create one campaign for each part.');
            }
            if (! mb_check_encoding(implode('', $cells), 'UTF-8')) {
                throw new \InvalidArgumentException('This file is not saved as UTF-8. In Excel, choose "CSV UTF-8" when saving.');
            }
            $cells = array_map(trim(...), $cells);
            $name = $nameAt === false ? '' : ($cells[$nameAt] ?? '');
            $others = array_values(array_filter($cells, fn ($at) => $at !== $phoneAt && $at !== $nameAt, ARRAY_FILTER_USE_KEY));
            $rows[] = ['phone_number' => $cells[$phoneAt] ?? '', 'name' => $name, 'variables' => $nameAt === false ? $others : [$name, ...$others]];
        }
        fclose($handle);

        return new self($tenant, $rows, firstRow: 2);
    }

    /** @param  iterable<array{phone_number: string, name?: string, variables?: ?array}>  $rows */
    public function __construct(Tenant $tenant, iterable $rows, int $firstRow = 1)
    {
        $optedOut = Contact::where('tenant_id', $tenant->id)->where('opted_out', true)->get(['phone', 'phone_number'])
            ->flatMap(fn (Contact $contact) => [PhoneNumber::normalise($contact->phone), PhoneNumber::normalise($contact->phone_number)])
            ->filter()->flip();
        $seen = [];
        $row = $firstRow;

        foreach ($rows as $entry) {
            $name = (string) ($entry['name'] ?? '');
            $phone = PhoneNumber::normalise($entry['phone_number']);
            [$result, $reason] = match (true) {
                $phone === null => ['invalid', 'Not a valid phone number'],
                isset($seen[$phone]) => ['duplicate', "Same number as row {$seen[$phone]}"],
                $optedOut->has($phone) => ['opted_out', 'This customer opted out'],
                default => ['valid', null],
            };

            $this->summary[$result]++;
            if ($reason === null) {
                $seen[$phone] = $row;
                $this->valid[] = ['phone_number' => $phone, 'name' => $name, 'variables' => array_values($entry['variables'] ?? [])];
            } else {
                $this->rejected[] = ['row' => $row, 'name' => $name, 'phone' => (string) $entry['phone_number'], 'reason' => $reason];
            }
            $row++;
        }
    }

    /** Gives every customer on the list a contact; existing ones are left as they are. */
    public function saveContacts(Tenant $tenant): void
    {
        foreach (array_chunk($this->valid, 500) as $part) {
            $forms = array_merge(...array_map(fn ($entry) => PhoneNumber::forms($entry['phone_number']), $part));
            $known = Contact::where('tenant_id', $tenant->id)
                ->where(fn ($query) => $query->whereIn('phone', $forms)->orWhereIn('phone_number', $forms))
                ->get(['phone', 'phone_number'])
                ->flatMap(fn (Contact $contact) => [PhoneNumber::normalise($contact->phone), PhoneNumber::normalise($contact->phone_number)])
                ->filter()->flip();

            Contact::insert(array_map(fn ($entry) => [
                'id' => (string) Str::uuid7(), 'tenant_id' => (string) $tenant->id, 'name' => $entry['name'] ?: null,
                'phone' => $entry['phone_number'], 'phone_number' => $entry['phone_number'], 'created_at' => now(), 'updated_at' => now(),
            ], array_filter($part, fn ($entry) => ! $known->has($entry['phone_number']))));
        }
    }
}
