<?php

namespace App\Services\AI;

use App\Models\Tenant;
use Carbon\CarbonImmutable;

/** When a person is there to answer, set on the Prompt Tuning page. Not set means always. */
final class BusinessHours
{
    public static function isOpen(Tenant $tenant): bool
    {
        $hours = $tenant->settings['business_hours'] ?? null;
        if (! ($hours['enabled'] ?? false)) {
            return true;
        }

        $now = CarbonImmutable::now($hours['timezone']);
        $time = $now->format('H:i');

        return in_array($now->dayOfWeekIso, array_map('intval', $hours['days']), true) && $time >= $hours['open'] && $time < $hours['close'];
    }
}
