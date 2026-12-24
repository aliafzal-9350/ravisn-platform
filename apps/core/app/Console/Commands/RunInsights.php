<?php

namespace App\Console\Commands;

use App\Models\InsightReport;
use App\Models\Tenant;
use App\Services\AI\ConversationAnalyst;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\Log;
use Throwable;

class RunInsights extends Command
{
    protected $signature = 'insights:run {--daily : Only ask for the reports of clients who want one every day}';

    protected $description = 'Look back at chats: topics, open questions and the quality of replies';

    public function handle(ConversationAnalyst $analyst): int
    {
        if ($this->option('daily')) {
            Tenant::where('status', 'active')->where('settings->insights_daily', true)->pluck('id')
                ->each(fn ($id) => InsightReport::request((string) $id));

            return self::SUCCESS;
        }

        // A run that was killed can never finish its report.
        InsightReport::where('status', 'running')->where('updated_at', '<', now()->subHour())
            ->update(['status' => 'failed', 'problem' => 'The last run was interrupted.', 'finished_at' => now()]);

        foreach (InsightReport::where('status', 'waiting')->oldest()->get() as $report) {
            // Only one process gets it.
            if (InsightReport::whereKey($report->id)->where('status', 'waiting')->update(['status' => 'running'])) {
                $this->fill($report->refresh(), $analyst);
            }
        }

        return self::SUCCESS;
    }

    /** What was found before a problem is kept. */
    private function fill(InsightReport $report, ConversationAnalyst $analyst): void
    {
        $tenant = Tenant::find($report->tenant_id);
        $steps = [
            'topics' => fn () => $report->update($analyst->topics($tenant)),
            'open questions' => fn () => $analyst->questions($tenant),
            'reply quality' => fn () => $analyst->quality($tenant, fn (int $scored) => $report->update(['replies_checked' => $scored])),
        ];

        $problems = [];
        foreach ($tenant ? $steps : [] as $part => $step) {
            try {
                $step();
            } catch (Throwable $e) {
                Log::warning("[RunInsights] {$part}: {$e->getMessage()}", ['tenant_id' => $report->tenant_id]);
                $problems[] = $part;
            }
        }

        $report->update([
            'status' => count($problems) === count($steps) ? 'failed' : 'done', 'finished_at' => now(),
            'problem' => $problems ? 'The AI service did not answer for: '.implode(', ', $problems).'.' : null,
        ]);
    }
}
