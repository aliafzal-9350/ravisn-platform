<?php

namespace App\Jobs;

use App\Events\KnowledgeIngestionProgressEvent;
use App\Exceptions\EmbeddingUnavailableException;
use App\Models\KnowledgeIngestionJob;
use App\Services\AI\KnowledgeWriter;
use App\Services\DocumentParser;
use Illuminate\Bus\Queueable;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Bus\Dispatchable;
use Illuminate\Queue\InteractsWithQueue;
use Illuminate\Queue\SerializesModels;
use Illuminate\Support\Facades\Log;
use Illuminate\Support\Facades\Storage;

class ProcessKnowledgeIngestionJob implements ShouldQueue
{
    use Dispatchable, InteractsWithQueue, Queueable, SerializesModels;

    public int $tries = 1;

    public int $timeout = 300;

    public function __construct(
        public string $knowledgeIngestionJobId
    ) {}

    public function handle(DocumentParser $parser): void
    {
        $job = KnowledgeIngestionJob::findOrFail($this->knowledgeIngestionJobId);

        try {
            $this->transition($job, 'parsing');

            $extension = strtolower(pathinfo($job->original_filename, PATHINFO_EXTENSION));
            $absolutePath = Storage::disk('local')->path($job->file_path);

            if ($extension === 'csv') {
                $this->ingestCsv($job, $absolutePath);

                return;
            }

            $parsed = $parser->extractText($absolutePath, $extension);
            if (! $parsed['success'] || empty(trim($parsed['text']))) {
                $this->fail($job, $parsed['error'] ?? 'No readable text could be extracted from this document.');

                return;
            }

            $job->update(['char_count' => mb_strlen($parsed['text'])]);
            $this->ingestPlainText($job, $parsed['text']);
        } catch (\Throwable $e) {
            Log::error('[ProcessKnowledgeIngestionJob] Ingestion failed: '.$e->getMessage());
            $this->fail($job, 'An unexpected error occurred while processing this document.');
        } finally {
            $this->cleanupStoredFile($job);
        }
    }

    /**
     * Split plain text into overlapping chunks, embed each, and store it —
     * broadcasting progress at each phase boundary.
     */
    protected function ingestPlainText(KnowledgeIngestionJob $job, string $text): void
    {
        $this->transition($job, 'chunking');
        $chunks = KnowledgeWriter::split($text);

        $this->embedAndStore($job, array_map(fn (string $chunk, int $index) => ['content' => $chunk, 'metadata' => [
            'source' => $job->title,
            'chunk_index' => $index,
            'total_chunks' => count($chunks),
            'title' => $job->title,
        ]], $chunks, array_keys($chunks)));
    }

    /**
     * Parse a CSV upload into Q&A row chunks, embed each, and store it.
     */
    protected function ingestCsv(KnowledgeIngestionJob $job, string $absolutePath): void
    {
        $this->transition($job, 'chunking');

        // fgetcsv, not line by line: an answer may contain line breaks.
        $rows = [];
        $handle = fopen($absolutePath, 'r');
        while (($row = fgetcsv($handle, escape: '')) !== false) {
            $rows[] = $row;
        }
        fclose($handle);
        $header = array_map(fn ($cell) => preg_replace('/^\x{FEFF}/u', '', (string) $cell), array_shift($rows) ?? []);
        $qIdx = 0;
        $aIdx = 1;

        if ($header) {
            $lowerHeader = array_map('strtolower', array_map('trim', $header));
            foreach ($lowerHeader as $i => $col) {
                if (in_array($col, ['question', 'q', 'prompt', 'title'])) {
                    $qIdx = $i;
                }
                if (in_array($col, ['answer', 'a', 'reply', 'response', 'content'])) {
                    $aIdx = $i;
                }
            }
        }

        $qaPairs = [];
        foreach ($rows as $row) {
            if (empty($row) || ! isset($row[$qIdx]) || ! isset($row[$aIdx])) {
                continue;
            }
            $q = trim((string) $row[$qIdx]);
            $a = trim((string) $row[$aIdx]);
            if (! empty($q) && ! empty($a)) {
                $qaPairs[] = [$q, $a];
            }
        }

        $job->update(['char_count' => array_sum(array_map(fn ($pair) => mb_strlen($pair[0]) + mb_strlen($pair[1]), $qaPairs))]);

        if ($qaPairs === []) {
            $this->fail($job, 'No rows with both a question and an answer were found. Name the columns "question" and "answer".');

            return;
        }

        $this->embedAndStore($job, array_map(fn ($pair) => ['content' => "Question: {$pair[0]}\n\nAnswer: {$pair[1]}", 'metadata' => [
            'type' => 'qa',
            'question' => $pair[0],
            'answer' => $pair[1],
            'title' => $pair[0],
            'source' => $job->title,
        ]], $qaPairs));
    }

    /**
     * Store the passages in place of the document's earlier version, or fail
     * the job and change nothing.
     *
     * @param  list<array{content: string, metadata: array<string, mixed>}>  $passages
     */
    protected function embedAndStore(KnowledgeIngestionJob $job, array $passages): void
    {
        $this->transition($job, 'embedding');

        try {
            $indexed = app(KnowledgeWriter::class)->store($job->knowledgeBase, $passages, replaces: $job->title);
        } catch (EmbeddingUnavailableException) {
            $this->fail($job, 'AI embedding service is currently unavailable. Nothing was changed; upload the document again later.');

            return;
        }

        $job->update(['status' => 'completed', 'chunks_indexed' => $indexed]);
        broadcast(new KnowledgeIngestionProgressEvent($job->fresh()));
    }

    protected function transition(KnowledgeIngestionJob $job, string $status): void
    {
        $job->update(['status' => $status]);
        broadcast(new KnowledgeIngestionProgressEvent($job));
    }

    protected function fail(KnowledgeIngestionJob $job, string $message): void
    {
        $job->update(['status' => 'failed', 'error_message' => $message]);
        broadcast(new KnowledgeIngestionProgressEvent($job));
    }

    protected function cleanupStoredFile(KnowledgeIngestionJob $job): void
    {
        if ($job->file_path && Storage::disk('local')->exists($job->file_path)) {
            Storage::disk('local')->delete($job->file_path);
        }
    }
}
