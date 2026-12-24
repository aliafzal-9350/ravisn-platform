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

    /** The longest passage, and what two parts of one long paragraph share. */
    private const LENGTH = 600;

    private const OVERLAP = 80;

    /** Shorter than this and not a sentence is a heading: it stays with the text below it. */
    private const HEADING = 100;

    /**
     * One passage per paragraph, so that each is about one thing. A passage on
     * several subjects matches a question about any of them badly.
     *
     * @return list<string>
     */
    public static function split(string $text): array
    {
        $passages = [];
        $heading = '';
        foreach (preg_split('/\R\h*\R\s*/u', trim($text)) ?: [$text] as $paragraph) {
            $paragraph = trim($heading."\n\n".trim($paragraph));
            $heading = '';
            if (mb_strlen($paragraph) < self::HEADING && ! preg_match('/[.!?؟۔]$/u', $paragraph)) {
                $heading = $paragraph;

                continue;
            }
            array_push($passages, ...self::cut($paragraph));
        }

        return array_values(array_filter([...$passages, $heading], fn ($passage) => $passage !== ''));
    }

    /**
     * A long paragraph in parts that end after a sentence, or else between two words.
     *
     * @return list<string>
     */
    private static function cut(string $text): array
    {
        $parts = [];
        while (mb_strlen($text) > self::LENGTH) {
            $part = mb_substr($text, 0, self::LENGTH);
            $end = preg_match('/^.{200,}[.!?؟۔](?=\s)/us', $part, $match) || preg_match('/^.{200,}(?=\s)/us', $part, $match)
                ? mb_strlen($match[0]) : self::LENGTH;
            $parts[] = trim(mb_substr($text, 0, $end));
            // The overlap starts at a word.
            $overlap = preg_replace('/^\S*\s+/u', '', mb_substr($text, $end - self::OVERLAP, self::OVERLAP));
            $text = trim($overlap.mb_substr($text, $end));
        }

        return [...$parts, $text];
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
