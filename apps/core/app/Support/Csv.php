<?php

namespace App\Support;

final class Csv
{
    /**
     * Makes cells safe to open in a spreadsheet, which would run a cell that
     * starts like a formula.
     *
     * @param  array<int, mixed>  $cells
     * @return list<string>
     */
    public static function row(array $cells): array
    {
        return array_map(function ($cell) {
            $text = (string) $cell;

            // A phone number with its plus is harmless and must stay readable.
            return preg_match('/^[=+\-@\t\r]/', $text) && ! preg_match('/^\+\d+$/', $text) ? "'".$text : $text;
        }, array_values($cells));
    }
}
