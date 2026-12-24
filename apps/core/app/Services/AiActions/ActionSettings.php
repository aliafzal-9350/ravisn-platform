<?php

namespace App\Services\AiActions;

use App\Models\Tenant;

/** What one client lets the AI do, set on the AI Actions page. Off by default. */
final readonly class ActionSettings
{
    /**
     * @param  list<array{name: string, price: int|float, available?: bool}>  $products
     * @param  list<int>  $days  ISO weekdays the client takes bookings on (1 = Monday)
     */
    private function __construct(
        public bool $enabled,
        public string $timezone,
        public float $orderApprovalLimit,
        public array $products,
        public array $days,
        public string $open,
        public string $close,
        public int $slotMinutes,
    ) {}

    public static function for(Tenant $tenant): self
    {
        $saved = $tenant->settings['ai_actions'] ?? [];
        $booking = $saved['booking'] ?? [];

        return new self(
            enabled: (bool) ($saved['enabled'] ?? false),
            timezone: $saved['timezone'] ?? 'Asia/Karachi',
            orderApprovalLimit: (float) ($saved['order_approval_limit'] ?? 20000),
            products: array_values($saved['products'] ?? []),
            days: array_map('intval', $booking['days'] ?? [1, 2, 3, 4, 5, 6]),
            open: $booking['open'] ?? '10:00',
            close: $booking['close'] ?? '18:00',
            slotMinutes: (int) ($booking['slot_minutes'] ?? 60),
        );
    }

    /** @return array<string, mixed> */
    public function toArray(): array
    {
        return [
            'enabled' => $this->enabled,
            'timezone' => $this->timezone,
            'order_approval_limit' => $this->orderApprovalLimit,
            'products' => $this->products,
            'booking' => ['days' => $this->days, 'open' => $this->open, 'close' => $this->close, 'slot_minutes' => $this->slotMinutes],
        ];
    }
}
