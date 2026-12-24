<?php

use App\Services\Http\PublicHttp;
use Illuminate\Support\Facades\Http;

function httpResolvingTo(array $addresses): PublicHttp
{
    return new class($addresses) extends PublicHttp
    {
        public function __construct(private array $addresses) {}

        protected function resolve(string $host): array
        {
            return $this->addresses;
        }
    };
}

test('internal and plain http addresses are refused', function (string $url, array $resolvesTo = []) {
    expect(fn () => httpResolvingTo($resolvesTo)->to($url))->toThrow(InvalidArgumentException::class);
})->with([
    'http' => ['http://example.com'],
    'loopback' => ['https://127.0.0.1/'],
    'ipv6 loopback' => ['https://[::1]/'],
    'mapped loopback' => ['https://[::ffff:127.0.0.1]/'],
    'cloud metadata' => ['https://169.254.169.254/latest'],
    'service name' => ['https://redis:6379', ['172.18.0.4']],
    'one private address among public ones' => ['https://example.com', ['93.184.215.14', '10.0.0.5']],
    'carrier network' => ['https://example.com', ['100.64.0.1']],
    'unknown host' => ['https://nowhere.example', []],
    'login in the address' => ['https://a:b@example.com', ['93.184.215.14']],
]);

test('a public https address is called', function () {
    Http::fake(['https://example.com/hook' => Http::response('ok')]);

    expect(httpResolvingTo(['93.184.215.14'])->to('https://example.com/hook')->post('https://example.com/hook')->body())->toBe('ok');
});
