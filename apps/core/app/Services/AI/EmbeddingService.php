<?php

namespace App\Services\AI;

use App\Exceptions\EmbeddingUnavailableException;

class EmbeddingService
{
    /** The model that made the last vectors; vectors of different models cannot be compared. */
    public ?string $model = null;

    public function __construct(
        protected AgentClient $agent
    ) {}

    /**
     * Generate a 1536-dimensional vector embedding for the given text via
     * the AI agent service.
     *
     * @throws EmbeddingUnavailableException when the agent is unreachable or
     *                                       returns no usable embedding.
     */
    public function embed(string $text): array
    {
        try {
            $response = $this->agent->request()->post('/api/v1/knowledge/embed', [
                'text' => $text,
            ]);
        } catch (\Throwable $e) {
            throw new EmbeddingUnavailableException(
                'AI embedding service is unreachable: '.$e->getMessage(),
                previous: $e
            );
        }

        $embedding = $response->json('embedding');
        if (! $response->successful() || empty($embedding)) {
            throw new EmbeddingUnavailableException(
                'AI embedding service returned no usable embedding (HTTP '.$response->status().').'
            );
        }

        $this->model = $response->json('model');

        return $embedding;
    }

    /**
     * Embeddings of several texts, in the same order, with one request.
     *
     * @param  list<string>  $texts
     * @return list<list<float>>
     *
     * @throws EmbeddingUnavailableException
     */
    public function embedMany(array $texts): array
    {
        try {
            $response = $this->agent->request()->timeout(60)->post('/api/v1/knowledge/embed-batch', ['texts' => $texts]);
        } catch (\Throwable $e) {
            throw new EmbeddingUnavailableException('AI embedding service is unreachable: '.$e->getMessage(), previous: $e);
        }

        $embeddings = $response->json('embeddings');
        if (! $response->successful() || ! is_array($embeddings) || count($embeddings) !== count($texts)) {
            throw new EmbeddingUnavailableException('AI embedding service returned no usable embeddings (HTTP '.$response->status().').');
        }

        $this->model = $response->json('model');

        return $embeddings;
    }
}
