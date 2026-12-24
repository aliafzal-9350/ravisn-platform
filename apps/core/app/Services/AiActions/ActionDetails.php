<?php

namespace App\Services\AiActions;

use App\Models\Booking;
use App\Models\Contact;
use Carbon\CarbonImmutable;
use Throwable;

/**
 * Checks what the AI collected and turns it into the exact details, and the
 * exact text, the customer is asked to confirm. Nothing the model says is
 * trusted: prices come from the client's price list, times from its hours.
 */
final class ActionDetails
{
    public const TYPES = ['booking', 'order', 'follow_up'];

    public const CONFIRM = [
        'roman_urdu' => 'Agar sab theek hai to *HAAN* likhein. Nahi chahiye to *NAHI* likhein.',
        'english' => 'If this is right, reply *YES*. If you do not want it, reply *NO*.',
    ];

    public function __construct(private string $tenantId, private ActionSettings $settings, private Contact $contact) {}

    /**
     * @param  array<string, mixed>  $input
     * @return array<string, mixed>
     *
     * @throws InvalidDetails
     */
    public function check(string $type, array $input): array
    {
        return match ($type) {
            'booking' => $this->booking($input),
            'order' => $this->order($input),
            'follow_up' => $this->followUp($input),
        };
    }

    /** @param  array<string, mixed>  $details */
    public function summary(string $type, array $details, string $language): string
    {
        $urdu = $language === 'roman_urdu';
        $lines = match ($type) {
            'booking' => [
                $urdu ? 'Aap ki booking ki tafseel:' : 'Your booking details:',
                "• Service: {$details['service']}",
                ($urdu ? '• Waqt: ' : '• Time: ').$this->localTime($details['starts_at']),
                ($urdu ? '• Naam: ' : '• Name: ').$details['customer_name'],
            ],
            'order' => [
                $urdu ? 'Aap ke order ki tafseel:' : 'Your order details:',
                ...array_map(fn ($item) => "• {$item['quantity']} x {$item['name']} = ".self::rupees($item['quantity'] * $item['price']), $details['items']),
                '• Total: *'.self::rupees($details['total']).'* '.($urdu ? '(cash on delivery; delivery charges shamil nahi)' : '(cash on delivery; delivery charges not included)'),
                ($urdu ? '• Naam: ' : '• Name: ').$details['customer_name'],
                '• Phone: '.$details['phone'],
                ($urdu ? '• Pata: ' : '• Address: ')."{$details['address']}, {$details['city']}",
            ],
            'follow_up' => [
                $urdu ? 'Hum aap ko dobara message karenge:' : 'We will message you again:',
                ($urdu ? '• Waqt: ' : '• Time: ').$this->localTime($details['due_at']),
                ($urdu ? '• Baat: ' : '• About: ').$details['topic'],
            ],
        };

        return implode("\n", [...$lines, '', self::CONFIRM[$language]]);
    }

    public function localTime(string|\DateTimeInterface $utc): string
    {
        return CarbonImmutable::parse($utc)->setTimezone($this->settings->timezone)->format('D j M Y, g:i A');
    }

    public static function rupees(int|float $amount): string
    {
        return 'Rs '.number_format($amount, fmod($amount, 1) == 0.0 ? 0 : 2);
    }

    public function slotIsFree(CarbonImmutable $start): bool
    {
        return ! Booking::forTenant($this->tenantId)
            ->where('status', 'confirmed')
            ->where('starts_at', '<', $start->addMinutes($this->settings->slotMinutes))
            ->where('ends_at', '>', $start)
            ->exists();
    }

    private function booking(array $input): array
    {
        $service = $this->text($input, 'service', 120);
        $name = $this->text($input, 'customer_name', 120);
        $start = $this->futureTime($input, 'starts_at', 90);
        $end = $start->addMinutes($this->settings->slotMinutes);

        $local = $start->setTimezone($this->settings->timezone);
        $opens = $local->setTimeFromTimeString($this->settings->open);
        $closes = $local->setTimeFromTimeString($this->settings->close);
        if (! in_array($local->dayOfWeekIso, $this->settings->days, true) || $local < $opens || $end > $closes) {
            $days = implode(', ', array_map(fn ($day) => CarbonImmutable::now()->startOfWeek()->addDays($day - 1)->format('l'), $this->settings->days));
            throw new InvalidDetails("We are only open {$days}, {$this->settings->open} to {$this->settings->close}, and a booking takes {$this->settings->slotMinutes} minutes. Ask for another time.");
        }

        if (! $this->slotIsFree($start)) {
            $free = [];
            for ($slot = $opens; $slot->addMinutes($this->settings->slotMinutes) <= $closes && count($free) < 5; $slot = $slot->addMinutes($this->settings->slotMinutes)) {
                if ($slot->isFuture() && $this->slotIsFree($slot->utc())) {
                    $free[] = $slot->format('g:i A');
                }
            }
            throw new InvalidDetails('That time is already booked. '.($free ? 'Free that day: '.implode(', ', $free).'.' : 'That day is full; ask for another day.'));
        }

        return ['service' => $service, 'customer_name' => $name, 'starts_at' => $start->toIso8601String(), 'ends_at' => $end->toIso8601String()];
    }

    private function order(array $input): array
    {
        $lines = $input['items'] ?? null;
        if (! is_array($lines) || ! array_is_list($lines) || $lines === [] || count($lines) > 10) {
            throw new InvalidDetails('items must be a list of 1 to 10 products, each with product and quantity. Ask which products they want.');
        }

        $catalogue = [];
        foreach ($this->settings->products as $product) {
            $catalogue[mb_strtolower(trim($product['name']))] = $product;
        }

        $items = [];
        foreach ($lines as $line) {
            $wanted = is_array($line) && is_string($line['product'] ?? null) ? trim($line['product']) : '';
            $product = $catalogue[mb_strtolower($wanted)] ?? null;
            if ($product === null) {
                throw new InvalidDetails("\"{$wanted}\" is not on the price list. Available: ".implode(', ', array_column($this->settings->products, 'name')).'. Ask which one they mean, or hand over if none fits.');
            }
            if (! ($product['available'] ?? true)) {
                throw new InvalidDetails("{$product['name']} is not available right now. Tell the customer and ask if they want something else.");
            }
            $quantity = filter_var($line['quantity'] ?? null, FILTER_VALIDATE_INT);
            $quantity = $quantity === false ? 0 : $quantity + ($items[$product['name']]['quantity'] ?? 0);
            if ($quantity < 1 || $quantity > 100 || (int) $line['quantity'] < 1) {
                throw new InvalidDetails("The quantity of {$product['name']} must be between 1 and 100. Ask how many they want.");
            }
            $items[$product['name']] = ['name' => $product['name'], 'quantity' => $quantity, 'price' => $product['price']];
        }

        $phone = trim((string) ($input['phone'] ?? '')) ?: (string) ($this->contact->phone_number ?? $this->contact->phone);
        if (! preg_match('/^\+?[\d\s-]{7,20}$/', $phone)) {
            throw new InvalidDetails('A phone number for the delivery is missing. Ask for it.');
        }

        return [
            'items' => array_values($items),
            'total' => array_sum(array_map(fn ($item) => $item['quantity'] * $item['price'], $items)),
            'customer_name' => $this->text($input, 'customer_name', 120),
            'phone' => $phone,
            'address' => $this->text($input, 'address', 250),
            'city' => $this->text($input, 'city', 80),
        ];
    }

    private function followUp(array $input): array
    {
        return [
            'topic' => $this->text($input, 'topic', 200),
            'due_at' => $this->futureTime($input, 'due_at', 30)->toIso8601String(),
        ];
    }

    private function text(array $input, string $field, int $max): string
    {
        $value = $input[$field] ?? null;
        $value = is_string($value) ? trim(preg_replace('/\s+/u', ' ', $value)) : '';
        if ($value === '' || mb_strlen($value) > $max) {
            throw new InvalidDetails($value === '' ? "{$field} is missing. Ask the customer for it." : "{$field} is too long (at most {$max} characters).");
        }

        return $value;
    }

    /** A time in the client's own timezone, returned in UTC. */
    private function futureTime(array $input, string $field, int $maxDays): CarbonImmutable
    {
        $value = $input[$field] ?? null;
        try {
            // The model writes local time; an offset it adds would be a guess, so it is not accepted.
            $time = is_string($value) && preg_match('/^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:00)?$/', $value)
                ? CarbonImmutable::parse($value, $this->settings->timezone)->utc()
                : null;
        } catch (Throwable) {
            $time = null;
        }

        if ($time === null) {
            throw new InvalidDetails("{$field} must be a local date and time like 2026-12-24T15:00. Ask for the exact day and time.");
        }
        if ($time->isPast()) {
            throw new InvalidDetails("{$field} must be in the future. Ask for another time.");
        }
        if ($time > now()->addDays($maxDays)) {
            throw new InvalidDetails("{$field} can be at most {$maxDays} days away. Ask for an earlier time.");
        }

        return $time;
    }
}
