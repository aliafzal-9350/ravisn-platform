<?php

namespace App\Console\Commands;

use App\Exceptions\EmbeddingUnavailableException;
use App\Models\KnowledgeChunk;
use App\Services\AI\EmbeddingService;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\DB;

/**
 * Indexes passages again that another embedding model indexed, for example
 * after changing from OpenAI to Gemini. Until then the search finds them by
 * their words only. Safe to stop and to run again.
 */
class ReembedKnowledge extends Command
{
    protected $signature = 'knowledge:reembed';

    protected $description = 'Index documents again whose vectors come from an earlier embedding model';

    public function handle(EmbeddingService $embeddings): int
    {
        try {
            $embeddings->embedMany(['model check']);
            $model = $embeddings->model;
            if (! $model) {
                $this->error('The AI service did not say which model it uses.');

                return self::FAILURE;
            }

            $done = 0;
            // Passages from before the model was stored came from OpenAI.
            KnowledgeChunk::whereRaw("coalesce(metadata->>'embedding_model', 'text-embedding-3-small') <> ?", [$model])
                ->chunkById(64, function ($chunks) use ($embeddings, $model, &$done) {
                    $vectors = $embeddings->embedMany($chunks->pluck('content')->all());
                    DB::transaction(function () use ($chunks, $vectors, $model) {
                        foreach ($chunks->values() as $index => $chunk) {
                            // Unless somebody changed the text meanwhile: that indexed it again already.
                            DB::update(
                                "UPDATE knowledge_chunks SET embedding = ?::vector, metadata = jsonb_set(metadata::jsonb, '{embedding_model}', to_jsonb(?::text)) WHERE id = ? AND content = ?",
                                ['['.implode(',', $vectors[$index]).']', $model, $chunk->id, $chunk->content],
                            );
                        }
                    });
                    $done += $chunks->count();
                });
        } catch (EmbeddingUnavailableException $e) {
            $this->error($e->getMessage());

            return self::FAILURE;
        }

        $this->info("{$done} passages indexed again with {$model}.");

        return self::SUCCESS;
    }
}
