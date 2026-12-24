<?php

namespace App\Console\Commands;

use App\Models\Message;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Storage;

/**
 * Keeps what the privacy page promises: Meta's raw message data for 90 days,
 * voice recordings for 30 days (their transcript stays), and uploaded
 * documents that were never imported for 7 days.
 */
class DeleteOldData extends Command
{
    protected $signature = 'data:delete-old';

    protected $description = 'Delete raw webhook data, voice recordings and uploads that are past their keeping time';

    public function handle(): int
    {
        $raw = 0;
        // In portions, so that a large table is never locked for long.
        do {
            $count = DB::update(<<<'SQL'
                UPDATE messages
                SET raw_payload = jsonb_strip_nulls(jsonb_build_object(
                    'transcript', raw_payload->'transcript', 'whisper_transcript', raw_payload->'whisper_transcript', 'raw_deleted', true))
                WHERE id IN (
                    SELECT id FROM messages
                    WHERE direction = 'inbound' AND created_at < ? AND raw_payload IS NOT NULL
                        AND raw_payload <> '{}' AND raw_payload->'raw_deleted' IS NULL
                    LIMIT 1000)
                SQL, [now()->subDays((int) config('retention.raw_webhook_days'))]);
            $raw += $count;
        } while ($count === 1000);

        $disk = Storage::disk((string) config('services.meta.media_disk', 'local'));
        $recordings = 0;
        Message::whereIn('message_type', ['audio', 'voice'])->where('direction', 'inbound')->whereNotNull('media_path')
            ->where('created_at', '<', now()->subDays(Message::voiceDays()))
            ->chunkById(200, function ($messages) use ($disk, &$recordings) {
                foreach ($messages as $message) {
                    // The row keeps the path when the file could not be deleted, so the next run tries again.
                    if (! $disk->exists($message->media_path) || $disk->delete($message->media_path)) {
                        $message->update(['media_path' => null, 'media_url' => null]);
                        $recordings++;
                    }
                }
            });

        $uploads = 0;
        $local = Storage::disk('local');
        foreach ($local->files('kb-uploads') as $file) {
            if ($local->lastModified($file) < now()->subDays((int) config('retention.upload_days'))->getTimestamp() && $local->delete($file)) {
                $uploads++;
            }
        }

        $this->info("Deleted: raw data of {$raw} messages, {$recordings} voice recordings, {$uploads} uploads.");

        return self::SUCCESS;
    }
}
