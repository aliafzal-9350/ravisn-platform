<?php

namespace App\Http\Controllers\Client;

use App\Exceptions\EmbeddingUnavailableException;
use App\Http\Controllers\Controller;
use App\Models\AuditLog;
use App\Models\InsightReport;
use App\Models\KnowledgeBase;
use App\Models\KnowledgeSuggestion;
use App\Models\MessageReview;
use App\Models\Tenant;
use App\Models\Thread;
use App\Services\AI\ConversationAnalyst;
use App\Services\AI\KnowledgeWriter;
use Illuminate\Http\RedirectResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;
use Inertia\Inertia;
use Inertia\Response;

/** What customers write about, what the AI could not answer, and how good the replies were. */
class InsightController extends Controller
{
    /** Replies with a score of this or less are shown for a closer look. */
    private const WEAK = 3;

    public function index(Request $request): Response
    {
        $tenant = $this->tenant($request);
        $id = (string) $tenant->id;
        $reports = fn () => InsightReport::where('tenant_id', $id)->latest();
        $open = $reports()->whereIn('status', ['waiting', 'running'])->first();
        $latest = $reports()->whereIn('status', ['done', 'failed'])->first();
        // A failed topics step leaves topics empty; the last good ones stay visible.
        $topics = $reports()->whereNotNull('topics')->first();
        $examples = Thread::forTenant($id)->whereIn('id', collect($topics?->topics)->pluck('examples')->flatten())->with('contact')->get()->keyBy('id');

        $reviews = fn () => MessageReview::where('tenant_id', $id)
            ->whereHas('message', fn ($message) => $message->where('created_at', '>=', now()->subDays(ConversationAnalyst::DAYS)));

        return Inertia::render('client/insights/index', [
            'days' => ConversationAnalyst::DAYS,
            'daily' => (bool) ($tenant->settings['insights_daily'] ?? false),
            'running' => $open !== null,
            'last' => $latest ? ['finished_at' => $latest->finished_at?->toISOString(), 'problem' => $latest->problem, 'replies_checked' => $latest->replies_checked] : null,
            'topics' => collect($topics?->topics)->map(fn (array $topic) => [
                ...$topic, 'examples' => collect($topic['examples'])->map(fn ($thread) => $examples->get($thread))->filter()
                    ->map(fn (Thread $thread) => ['id' => $thread->id, 'name' => $thread->contact?->full_name ?: 'Customer'])->values(),
            ]),
            'chats' => ['read' => $topics?->chats_read ?? 0, 'total' => $topics?->chats_total ?? 0],
            'suggestions' => KnowledgeSuggestion::where(['tenant_id' => $id, 'status' => 'open'])->get()
                ->map(fn (KnowledgeSuggestion $s) => ['id' => $s->id, 'question' => $s->question, 'answer' => $s->answer, 'asked' => count($s->message_ids)])
                ->sortByDesc('asked')->values(),
            'quality' => $reviews()->groupBy('by_ai')->selectRaw('by_ai, count(*) as replies, avg(accuracy) as accuracy, avg(helpfulness) as helpfulness, avg(tone) as tone')->get()
                ->map(fn ($row) => ['by_ai' => $row->by_ai, 'replies' => (int) $row->replies, 'accuracy' => round((float) $row->accuracy, 1), 'helpfulness' => round((float) $row->helpfulness, 1), 'tone' => round((float) $row->tone, 1)]),
            'weak' => $reviews()->whereRaw('least(accuracy, helpfulness, tone) <= ?', [self::WEAK])->with('message.user')
                ->orderByRaw('least(accuracy, helpfulness, tone)')->latest()->limit(20)->get()
                ->map(fn (MessageReview $r) => [
                    'id' => $r->id, 'thread_id' => $r->message->thread_id, 'text' => mb_substr($r->message->content, 0, 300),
                    'author' => $r->by_ai ? 'AI' : ($r->message->user?->name ?? 'Staff'), 'problem' => $r->problem,
                    'accuracy' => $r->accuracy, 'helpfulness' => $r->helpfulness, 'tone' => $r->tone, 'sent_at' => $r->message->created_at?->toISOString(),
                ]),
        ]);
    }

    public function run(Request $request): RedirectResponse
    {
        $started = InsightReport::request((string) $this->tenant($request)->id);

        return back()->with('toast', ['type' => 'success', 'message' => $started ? 'The AI starts reading your chats within a minute.' : 'A report is already being made.']);
    }

    public function daily(Request $request): RedirectResponse
    {
        $daily = $request->validate(['daily' => ['required', 'boolean']])['daily'];
        // Under a lock, because other pages save into the same settings column.
        DB::transaction(function () use ($request, $daily) {
            $tenant = Tenant::whereKey($this->tenant($request)->id)->lockForUpdate()->first();
            $tenant->update(['settings' => [...($tenant->settings ?? []), 'insights_daily' => (bool) $daily]]);
        });
        AuditLog::record($request->user(), $daily ? 'insights.daily_on' : 'insights.daily_off');

        return back()->with('toast', ['type' => 'success', 'message' => $daily ? 'A new report is made every night.' : 'Reports are only made when you ask for one.']);
    }

    /** A person decides what enters the knowledge base, with their own wording if they like. */
    public function resolve(Request $request, KnowledgeWriter $writer, string $id): RedirectResponse
    {
        $data = $request->validate([
            'status' => ['required', 'in:added,dismissed'],
            'question' => ['required_if:status,added', 'string', 'max:500'],
            'answer' => ['required_if:status,added', 'string', 'max:2000'],
        ]);
        abort_unless(Str::isUuid($id), 404);
        $tenantId = (string) $this->tenant($request)->id;

        try {
            DB::transaction(function () use ($data, $id, $request, $tenantId, $writer) {
                $suggestion = KnowledgeSuggestion::where('tenant_id', $tenantId)->lockForUpdate()->findOrFail($id);
                abort_unless($suggestion->status === 'open', 409, 'This question was already handled. Reload the page.');
                if ($data['status'] === 'added') {
                    $base = KnowledgeBase::forTenantOrCreate($this->tenant($request));
                    $writer->store($base, [['content' => "Question: {$data['question']}\n\nAnswer: {$data['answer']}", 'metadata' => [
                        'type' => 'qa', 'question' => $data['question'], 'answer' => $data['answer'], 'title' => $data['question'], 'source' => 'insights',
                    ]]]);
                    AuditLog::record($request->user(), 'document.entry_added', $data['question']);
                }
                $suggestion->update($data);
            });
        } catch (EmbeddingUnavailableException) {
            return back()->with('toast', ['type' => 'error', 'message' => 'The AI service is not available, so the answer was not saved. Please try again shortly.']);
        }

        return back()->with('toast', ['type' => 'success', 'message' => $data['status'] === 'added' ? 'Added. The AI can use this answer from now on.' : 'Removed from the list.']);
    }

    private function tenant(Request $request): Tenant
    {
        return $request->user()->tenant ?? abort(403, 'Your account is not attached to a workspace.');
    }
}
