<?php

namespace App\Services\AI;

use App\Models\KnowledgeChunk;
use App\Models\KnowledgeSuggestion;
use App\Models\Message;
use App\Models\MessageReview;
use App\Models\Tenant;
use App\Models\Thread;
use Illuminate\Database\Eloquent\Builder;
use Illuminate\Support\Collection;
use RuntimeException;

/** Looks back at one client's chats: topics, open questions and the quality of replies. */
final class ConversationAnalyst
{
    /** How far back the topics and the questions go, in days. */
    public const DAYS = 30;

    /** Limits for one run, so that a busy client never uses up the AI provider's allowance. */
    private const CHATS = 100;

    private const QUESTIONS = 60;

    private const REPLIES = 100;

    private const REPLIES_PER_REQUEST = 10;

    public function __construct(private readonly AgentClient $agent) {}

    /** @return array{topics: list<array<string, mixed>>, chats_total: int, chats_read: int} */
    public function topics(Tenant $tenant): array
    {
        $recent = fn ($messages) => $messages->reorder()->where('direction', 'inbound')->where('created_at', '>=', now()->subDays(self::DAYS));
        $query = Thread::forTenant($tenant->id)->whereHas('messages', $recent);
        $total = $query->count();
        $threads = $query->with(['messages' => fn ($messages) => $recent($messages)->oldest()])->latest('last_message_at')->limit(self::CHATS)->get();

        $chats = $threads->map(fn (Thread $thread) => [
            'id' => $thread->id,
            'text' => mb_substr($thread->messages->map(fn (Message $m) => $this->text($m))->filter()->implode("\n"), 0, 800),
        ])->filter(fn (array $chat) => $chat['text'] !== '')->values();
        if ($chats->isEmpty()) {
            return ['topics' => [], 'chats_total' => $total, 'chats_read' => 0];
        }

        $unhappy = $threads->filter(fn (Thread $thread) => $thread->messages->max('frustration_score') >= 0.5)->modelKeys();
        $topics = collect($this->ask('topics', ['chats' => $chats->all()])['topics'])->map(fn (array $topic) => [
            'name' => $topic['name'], 'summary' => $topic['summary'], 'chats' => count($topic['ids']),
            'unhappy' => count(array_intersect($topic['ids'], $unhappy)), 'examples' => array_slice($topic['ids'], 0, 3),
        ])->sortByDesc('chats')->values()->all();

        return ['topics' => $topics, 'chats_total' => $total, 'chats_read' => $chats->count()];
    }

    /** Collects what the AI could not answer, with a draft where staff answered it. */
    public function questions(Tenant $tenant): void
    {
        $known = KnowledgeSuggestion::where('tenant_id', (string) $tenant->id)->get();
        $handled = $known->pluck('message_ids')->flatten()->flip();

        $asked = $this->messages($tenant)->where('is_ai_generated', true)->where('created_at', '>=', now()->subDays(self::DAYS))
            ->where(fn (Builder $query) => $query->where('raw_payload->telemetry->abstained', true)
                ->orWhereIn('raw_payload->telemetry->crag_quality', ['NONE', 'LOW']))
            ->latest()->limit(self::QUESTIONS * 3)->get()
            ->map(fn (Message $reply) => $this->around($reply)->where('direction', 'inbound')->where('created_at', '<=', $reply->created_at)->latest()->first())
            ->filter(fn (?Message $question) => $question && $this->text($question) !== '' && ! $handled->has($question->id))
            ->unique('id')->take(self::QUESTIONS)->values();
        if ($asked->isEmpty()) {
            return;
        }

        $groups = $this->ask('questions', ['questions' => $asked->map(fn (Message $question) => [
            'id' => $question->id, 'text' => mb_substr($this->text($question), 0, 1000), 'staff_reply' => $this->staffReply($question),
        ])->all()])['groups'];

        foreach ($groups as $group) {
            $same = $known->first(fn (KnowledgeSuggestion $s) => mb_strtolower($s->question) === mb_strtolower($group['question']));
            if ($same) {
                $same->update(['message_ids' => [...$same->message_ids, ...$group['ids']], 'answer' => $same->answer ?? $group['answer']]);
            } else {
                KnowledgeSuggestion::create(['tenant_id' => (string) $tenant->id, 'question' => $group['question'], 'answer' => $group['answer'], 'message_ids' => $group['ids']]);
            }
        }
    }

    /**
     * Scores the newest replies that have no score yet.
     *
     * @param  callable(int): void  $progress  told after every request how many were scored
     */
    public function quality(Tenant $tenant, callable $progress): void
    {
        $replies = $this->messages($tenant)->where('created_at', '>=', now()->subDays(self::DAYS))
            ->where('direction', 'outbound')->whereNull('campaign_id')->where('status', '!=', 'failed')->whereNotNull('content')->where('content', '!=', '')
            // Fixed texts (greetings, "a person will answer soon") are nobody's writing.
            ->where(fn (Builder $query) => $query
                ->where(fn (Builder $ai) => $ai->where('is_ai_generated', true)->where('ai_model', 'not like', 'rules:%')->where('ai_model', 'not like', 'fallback:%'))
                ->orWhere(fn (Builder $staff) => $staff->where('is_ai_generated', false)->whereNotNull('user_id')))
            ->whereNotIn('id', MessageReview::where('tenant_id', (string) $tenant->id)->select('message_id'))
            ->latest()->limit(self::REPLIES)->get();

        $rules = $this->rules($tenant);
        $scored = 0;
        foreach ($replies->chunk(self::REPLIES_PER_REQUEST) as $part) {
            $answer = $this->ask('quality', ['replies' => $part->map(fn (Message $reply) => [
                'id' => $reply->id, 'conversation' => $this->before($reply), 'reply' => mb_substr($reply->content, 0, 3000),
                'evidence' => $reply->is_ai_generated ? mb_substr($rules."\n".$this->passages($tenant, $reply), 0, 6000) : null,
            ])->values()->all()]);
            foreach ($answer['reviews'] as $review) {
                MessageReview::updateOrCreate(['message_id' => $review['id']], [
                    'tenant_id' => (string) $tenant->id, 'by_ai' => $part->find($review['id'])->is_ai_generated, 'model' => $answer['model'],
                    'accuracy' => $review['accuracy'], 'helpfulness' => $review['helpfulness'], 'tone' => $review['tone'], 'problem' => $review['problem'],
                ]);
                $scored++;
            }
            $progress($scored);
        }
    }

    /** @return array<string, mixed> */
    private function ask(string $path, array $body): array
    {
        // The free Gemini plan allows only a few requests a minute, so a refused one is tried again later.
        $response = $this->agent->request(90)->retry([20_000, 40_000], when: fn ($e) => ($e->response ?? null)?->status() !== 422, throw: false)
            ->post("/api/v1/analysis/{$path}", $body);
        if (! $response->successful()) {
            throw new RuntimeException("The AI service answered {$response->status()} for {$path}");
        }

        return $response->json();
    }

    private function messages(Tenant $tenant): Builder
    {
        return Message::whereIn('thread_id', Thread::forTenant($tenant->id)->select('threads.id'));
    }

    private function around(Message $message): Builder
    {
        return Message::where('thread_id', $message->thread_id);
    }

    private function text(Message $message): string
    {
        return trim((string) ($message->spokenText() ?? $message->content));
    }

    /** What staff wrote next, if they answered within two days. */
    private function staffReply(Message $question): ?string
    {
        $replies = $this->around($question)->where('direction', 'outbound')->where('is_ai_generated', false)->whereNotNull('user_id')
            ->whereBetween('created_at', [$question->created_at, $question->created_at->copy()->addDays(2)])->oldest()->limit(3)->pluck('content');

        return mb_substr($replies->filter()->implode("\n"), 0, 2000) ?: null;
    }

    private function before(Message $reply): string
    {
        $lines = $this->around($reply)->where('id', '!=', $reply->id)->where('created_at', '<=', $reply->created_at)->latest()->limit(6)->get()->reverse()
            ->map(fn (Message $m) => ($m->direction === 'inbound' ? 'Customer: ' : 'Business: ').mb_substr($this->text($m), 0, 900));

        return $lines->implode("\n");
    }

    /** What the AI may say for this client besides the knowledge base. */
    private function rules(Tenant $tenant): string
    {
        $config = $tenant->aiConfig();

        return trim(($config['system_prompt'] ?? '')."\n".(isset($config['ai_actions']) ? json_encode($config['ai_actions'], JSON_UNESCAPED_UNICODE) : ''));
    }

    private function passages(Tenant $tenant, Message $reply): string
    {
        $documents = collect($reply->raw_payload['telemetry']['documents'] ?? []);
        $current = KnowledgeChunk::forTenant($tenant->id)->whereIn('id', $documents->pluck('id')->filter())->pluck('content', 'id');

        // The message keeps only the start of each passage; the whole one is used while it exists.
        return $documents->map(fn (array $document) => $current[$document['id'] ?? ''] ?? $document['snippet'] ?? '')->implode("\n\n");
    }
}
