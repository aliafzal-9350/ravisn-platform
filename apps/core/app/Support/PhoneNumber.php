<?php

namespace App\Support;

final class PhoneNumber
{
    /**
     * International digits, as Meta uses them ("0300 1234567" is 923001234567),
     * or null when it cannot be a phone number.
     */
    public static function normalise(?string $written): ?string
    {
        $written = trim((string) $written);
        // Anything but digits and the usual separators is not a number (and
        // spreadsheets turn long ones into 9.23001E+11).
        if (! preg_match('/^\+?[\d\s().\-]+$/', $written)) {
            return null;
        }

        $digits = preg_replace('/\D/', '', $written);
        if (str_starts_with($digits, '00')) {
            $digits = substr($digits, 2);
        } elseif (str_starts_with($digits, '0')) {
            $digits = '92'.substr($digits, 1);
        }

        return preg_match('/^[1-9]\d{9,14}$/', $digits) ? $digits : null;
    }

    /** The two ways a number is stored: with and without the plus. @return list<string> */
    public static function forms(?string $phone): array
    {
        $digits = preg_replace('/\D/', '', (string) $phone);

        return $digits === '' ? [] : [$digits, "+{$digits}"];
    }
}
