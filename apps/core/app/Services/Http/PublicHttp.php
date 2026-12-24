<?php

namespace App\Services\Http;

use Illuminate\Http\Client\PendingRequest;
use Illuminate\Support\Facades\Http;

/**
 * Requests to addresses that a client typed in (automations, webhooks). Only
 * public HTTPS hosts are allowed, so nobody can reach the database, Redis or
 * the server's own network through the app.
 */
class PublicHttp
{
    /** @throws \InvalidArgumentException when the address is not allowed */
    public function to(string $url): PendingRequest
    {
        $parts = parse_url($url);
        $host = trim($parts['host'] ?? '', '[]');
        if (strtolower($parts['scheme'] ?? '') !== 'https' || $host === '' || isset($parts['user'])) {
            throw new \InvalidArgumentException('Only https:// addresses are allowed.');
        }

        $addresses = filter_var($host, FILTER_VALIDATE_IP) ? [$host] : $this->resolve($host);
        foreach ($addresses as $address) {
            if (! filter_var($address, FILTER_VALIDATE_IP, FILTER_FLAG_GLOBAL_RANGE)) {
                throw new \InvalidArgumentException('Internal addresses are not allowed.');
            }
        }
        if ($addresses === []) {
            throw new \InvalidArgumentException("The address {$host} could not be found.");
        }

        // Connect to the address that was checked: a second lookup could give
        // another one, and a redirect could lead back inside.
        $pinned = implode(',', array_map(fn ($ip) => str_contains($ip, ':') ? "[{$ip}]" : $ip, $addresses));

        return Http::timeout(10)->connectTimeout(5)->withoutRedirecting()
            ->withOptions(['curl' => [CURLOPT_RESOLVE => ["{$host}:".($parts['port'] ?? 443).":{$pinned}"]]]);
    }

    /** @return list<string> */
    protected function resolve(string $host): array
    {
        $records = @dns_get_record($host, DNS_A | DNS_AAAA) ?: [];

        return array_values(array_filter(array_map(fn ($record) => $record['ip'] ?? $record['ipv6'] ?? null, $records)))
            ?: (@gethostbynamel($host) ?: []);
    }
}
