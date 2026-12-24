<?php

use App\Models\ChannelIdentity;
use App\Models\Contact;
use App\Models\InsightReport;
use App\Models\KnowledgeChunk;
use App\Models\KnowledgeSuggestion;
use App\Models\Message;
use App\Models\MessageReview;
use App\Models\Tenant;
use App\Models\Thread;
use App\Models\User;
use Illuminate\Http\Client\Request;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Sleep;
use Inertia\Testing\AssertableInertia;

/** A client with one chat: a question the AI could not answer, and what staff said later. */
function insightClient(string $name): object
{
    $tenant = Tenant::factory()->create(['name' => $name, 'settings' => ['system_prompt' => "Rules of {$name}"]]);
    $user = User::factory()->create(['name' => "{$name} Owner", 'role' => 'admin', 'tenant_id' => $tenant->id]);
    $channel = ChannelIdentity::create(['tenant_id' => $tenant->id, 'channel_type' => 'whatsapp', 'account_name' => $name, 'external_id' => $name, 'access_token' => 't', 'webhook_verify_token' => 'v']);
    $contact = Contact::create(['tenant_id' => $tenant->id, 'name' => "{$name} Customer", 'phone_number' => '92300'.$tenant->id]);
    $thread = Thread::create(['contact_id' => $contact->id, 'channel_identity_id' => $channel->id, 'channel_type' => 'whatsapp', 'last_message_at' => now()]);
    $write = function (string $direction, string $content, int $minutes, array $more = []) use ($thread, $contact) {
        $message = Message::create(['thread_id' => $thread->id, 'contact_id' => $contact->id, 'direction' => $direction, 'channel_type' => 'whatsapp', 'content' => $content, ...$more]);
        $message->forceFill(['created_at' => now()->subMinutes($minutes)])->save();

        return $message;
    };
    $question = $write('inbound', "Is {$name} open on Sunday?", 50, ['frustration_score' => 0.6]);
    $abstained = $write('outbound', 'I will ask my colleagues.', 49, ['is_ai_generated' => true, 'ai_model' => 'rules:no_evidence', 'raw_payload' => ['telemetry' => ['abstained' => true]]]);
    $staff = $write('outbound', 'Yes, 10 to 4.', 40, ['user_id' => $user->id]);
    $ai = $write('outbound', 'The kurta is Rs 2500.', 30, ['is_ai_generated' => true, 'ai_model' => 'gemini:x', 'raw_payload' => ['telemetry' => ['documents' => [['id' => null, 'snippet' => 'Kurta 2500']]]]]);

    return (object) compact('tenant', 'user', 'thread', 'question', 'abstained', 'staff', 'ai', 'write');
}

/** The AI service, answering for whatever it is asked about. */
function insightAgent(array $change = []): void
{
    Sleep::fake();
    Http::fake([
        '*/analysis/topics' => $change['topics'] ?? fn (Request $r) => Http::response(['model' => 'm', 'topics' => [['name' => 'Opening hours', 'summary' => 's', 'ids' => array_column($r['chats'], 'id')]]]),
        '*/analysis/questions' => $change['questions'] ?? fn (Request $r) => Http::response(['model' => 'm', 'groups' => [['question' => 'Are you open on Sunday?', 'answer' => $r['questions'][0]['staff_reply'], 'ids' => array_column($r['questions'], 'id')]]]),
        '*/analysis/quality' => $change['quality'] ?? fn (Request $r) => Http::response(['model' => 'm', 'reviews' => array_map(fn ($reply) => [
            'id' => $reply['id'], 'accuracy' => $reply['evidence'] === null ? 5 : 2, 'helpfulness' => 4, 'tone' => 5, 'problem' => $reply['evidence'] === null ? null : 'Made up.',
        ], $r['replies'])]),
        '*/knowledge/embed-batch' => $change['embed'] ?? Http::response(['embeddings' => [array_fill(0, 1536, 0.1)], 'model' => 'e']),
    ]);
}

beforeEach(function () {
    $this->a = insightClient('Alpha');
    $this->b = insightClient('Bravo');
});

test('a report finds topics, drafts answers and scores AI and staff replies', function () {
    insightAgent();
    $this->actingAs($this->a->user)->post('/dashboard/insights')->assertRedirect();
    $this->artisan('insights:run')->assertSuccessful();

    $this->get('/dashboard/insights')->assertInertia(fn (AssertableInertia $page) => $page->component('client/insights/index')
        ->where('running', false)->where('last.problem', null)->where('last.replies_checked', 2)
        ->has('topics', 1)->where('topics.0.chats', 1)->where('topics.0.unhappy', 1)->where('topics.0.examples.0.id', $this->a->thread->id)
        ->has('suggestions', 1)->where('suggestions.0.answer', 'Yes, 10 to 4.')
        ->has('quality', 2)->has('weak', 1)->where('weak.0.author', 'AI')->where('weak.0.accuracy', 2));

    // Nothing of the other client was sent out or stored.
    Http::assertNotSent(fn (Request $request) => str_contains($request->body(), 'Bravo'));
    expect(MessageReview::pluck('message_id')->sort()->values()->all())->toBe(collect([$this->a->staff->id, $this->a->ai->id])->sort()->values()->all());
    $this->actingAs($this->b->user)->get('/dashboard/insights')->assertInertia(fn (AssertableInertia $page) => $page
        ->has('topics', 0)->has('suggestions', 0)->has('quality', 0)->has('weak', 0)->where('last', null));
});

test('an AI reply is checked against what the AI was allowed to say, a staff reply is not', function () {
    insightAgent();
    InsightReport::request((string) $this->a->tenant->id);
    $this->artisan('insights:run');

    $sent = collect(Http::recorded(fn (Request $r) => str_ends_with($r->url(), '/quality')))->sole()[0]['replies'];
    $byId = array_column($sent, null, 'id');
    expect($byId[$this->a->ai->id]['evidence'])->toContain('Rules of Alpha')->toContain('Kurta 2500')
        ->and($byId[$this->a->ai->id]['conversation'])->toContain('Customer: Is Alpha open on Sunday?')
        ->and($byId[$this->a->staff->id]['evidence'])->toBeNull();
});

test('a second report does not ask about or score the same messages again', function () {
    insightAgent();
    foreach ([1, 2] as $ignored) {
        InsightReport::request((string) $this->a->tenant->id);
        $this->artisan('insights:run');
    }

    expect(Http::recorded(fn (Request $r) => str_ends_with($r->url(), '/quality')))->toHaveCount(1)
        ->and(Http::recorded(fn (Request $r) => str_ends_with($r->url(), '/questions')))->toHaveCount(1)
        ->and(KnowledgeSuggestion::sole()->message_ids)->toBe([$this->a->question->id]);
});

test('the same question asked again only raises its count', function () {
    insightAgent();
    KnowledgeSuggestion::create(['tenant_id' => (string) $this->a->tenant->id, 'question' => 'are you open on sunday?', 'message_ids' => ['old']]);
    InsightReport::request((string) $this->a->tenant->id);
    $this->artisan('insights:run');

    expect(KnowledgeSuggestion::sole())->message_ids->toBe(['old', $this->a->question->id])->answer->toBe('Yes, 10 to 4.');
});

test('one part that fails does not lose the others, and the page says so', function () {
    insightAgent(['topics' => Http::response([], 503)]);
    InsightReport::request((string) $this->a->tenant->id);
    $this->artisan('insights:run');

    expect(InsightReport::sole())->status->toBe('done')->problem->toContain('topics')
        ->and(KnowledgeSuggestion::count())->toBe(1)->and(MessageReview::count())->toBe(2);
});

test('only one report is made at a time, and an interrupted one does not block the next', function () {
    $id = (string) $this->a->tenant->id;
    expect(InsightReport::request($id))->toBeTrue()->and(InsightReport::request($id))->toBeFalse();

    insightAgent();
    InsightReport::query()->update(['status' => 'running', 'updated_at' => now()->subHours(2)]);
    $this->artisan('insights:run');
    expect(InsightReport::sole()->status)->toBe('failed')->and(InsightReport::request($id))->toBeTrue();
});

test('only clients who want it get a report every night', function () {
    $this->actingAs($this->a->user)->put('/dashboard/insights/daily', ['daily' => true])->assertRedirect();
    $this->artisan('insights:run --daily');

    expect(InsightReport::pluck('tenant_id')->all())->toBe([(string) $this->a->tenant->id])
        ->and($this->a->tenant->fresh()->settings['system_prompt'])->toBe('Rules of Alpha');
});

test('a person adds an answer to the knowledge base, once and only for their own client', function () {
    insightAgent();
    $suggestion = KnowledgeSuggestion::create(['tenant_id' => (string) $this->a->tenant->id, 'question' => 'Sunday?', 'message_ids' => ['x']]);
    $path = "/dashboard/insights/suggestions/{$suggestion->id}";
    $answer = ['status' => 'added', 'question' => 'Are you open on Sunday?', 'answer' => 'Yes, 10 to 4.'];

    $this->actingAs($this->b->user)->patch($path, $answer)->assertNotFound();
    $this->actingAs($this->a->user)->patch($path, ['status' => 'added', 'question' => 'x'])->assertSessionHasErrors('answer');
    $this->patch($path, $answer)->assertRedirect();
    $this->patch($path, $answer)->assertStatus(409);
    $this->patch('/dashboard/insights/suggestions/1', $answer)->assertNotFound();

    expect(KnowledgeChunk::sole())->tenant_id->toBe((string) $this->a->tenant->id)->content->toContain('Yes, 10 to 4.')
        ->and($suggestion->fresh()->status)->toBe('added');
});

test('an answer that could not be stored stays on the list', function () {
    insightAgent(['embed' => Http::response([], 503)]);
    $suggestion = KnowledgeSuggestion::create(['tenant_id' => (string) $this->a->tenant->id, 'question' => 'Sunday?', 'message_ids' => ['x']]);
    $this->actingAs($this->a->user)->patch("/dashboard/insights/suggestions/{$suggestion->id}", ['status' => 'added', 'question' => 'q', 'answer' => 'a'])->assertRedirect();

    expect($suggestion->fresh()->status)->toBe('open')->and(KnowledgeChunk::count())->toBe(0);
});
