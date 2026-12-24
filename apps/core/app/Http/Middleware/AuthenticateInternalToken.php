<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

/**
 * Only the Python agent may call the internal API: it sends the same shared
 * X-Internal-Token Laravel sends to it. Refuses everything when no token is set.
 */
class AuthenticateInternalToken
{
    public function handle(Request $request, Closure $next): Response
    {
        $expected = (string) config('services.agent.internal_token');

        abort_if($expected === '', 503, 'The internal API is not configured.');
        abort_unless(hash_equals($expected, (string) $request->header('X-Internal-Token')), 401, 'Invalid or missing internal token.');

        return $next($request);
    }
}
