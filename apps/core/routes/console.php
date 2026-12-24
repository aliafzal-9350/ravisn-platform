<?php

use Illuminate\Foundation\Inspiring;
use Illuminate\Support\Facades\Artisan;
use Illuminate\Support\Facades\Schedule;

Artisan::command('inspire', function () {
    $this->comment(Inspiring::quote());
})->purpose('Display an inspiring quote');

Schedule::command('campaigns:dispatch-scheduled')
    ->everyMinute()
    ->withoutOverlapping(5);

Schedule::command('follow-ups:send-due')
    ->everyMinute()
    ->withoutOverlapping(5);

Schedule::command('data:delete-old')->dailyAt('03:00')->withoutOverlapping();
// Failed jobs hold raw messages too.
Schedule::command('queue:prune-failed', ['--hours' => 24 * (int) config('retention.raw_webhook_days')])->dailyAt('03:10');
// Does nothing unless the embedding model was changed.
Schedule::command('knowledge:reembed')->dailyAt('03:20')->withoutOverlapping();

// Not on the queue: a report takes minutes, and customers' messages wait there.
Schedule::command('insights:run')->everyMinute()->withoutOverlapping(60)->runInBackground();
Schedule::command('insights:run --daily')->dailyAt('02:00');
