<?php

namespace App\Services\AI;

use App\Models\KnowledgeBase;
use App\Models\KnowledgeChunk;
use Illuminate\Support\Facades\DB;

/** Stores a document's passages with their embeddings. */
final class KnowledgeWriter
{
    private const BATCH = 64;

    public function __construct(private readonly EmbeddingService $embeddings) {}

    /** @return list<string> 600 characters each, overlapping by 80 */
    public static function split(string $text): array
    {
        $chunks = [];
        for ($start = 0, $length = mb_strlen($text); $start < $length; $start += 520) {
            $chunks[] = trim(mb_substr($text, $start, 600));
        }

        return array_values(array_filter($chunks, fn ($chunk) => $chunk !== ''));
    }

    /**
     * All passages are embedded before anything is written, so when the
     * embedding service fails the old version stays complete and in use.
     *
     * @param  list<array{content: string, metadata: array<string, mixed>}>  $passages
     * @param  ?string  $replaces  source whose earlier passages this document replaces
     *
     * @throws \App\Exceptions\EmbeddingUnavailableException
     */
    public function store(KnowledgeBase $base, array $passages, ?string $replaces = null): int
    {
        $vectors = [];
        foreach (array_chunk(array_column($passages, 'content'), self::BATCH) as $batch) {
            array_push($vectors, ...$this->embeddings->embedMany($batch));
        }

        DB::transaction(function () use ($base, $passages, $replaces, $vectors) {
            if ($replaces !== null) {
                KnowledgeChunk::where('knowledge_base_id', $base->id)->where('metadata->source', $replaces)->delete();
            }
            foreach ($passages as $index => $passage) {
                $passage['metadata']['embedding_model'] = $this->embeddings->model;
                $chunk = KnowledgeChunk::create(['knowledge_base_id' => $base->id, ...$passage]);
                DB::update('UPDATE knowledge_chunks SET embedding = ?::vector WHERE id = ?', ['['.implode(',', $vectors[$index]).']', $chunk->id]);
            }
        });

        return count($passages);
    }
}
