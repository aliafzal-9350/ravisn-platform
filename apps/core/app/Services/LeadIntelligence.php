<?php

namespace App\Services;

use App\Models\Contact;
use App\Models\Message;
use Illuminate\Support\Collection;

/**
 * What is actually known about a lead. Anything unknown is null, never a
 * stand-in value: the CRM shows these figures as facts about a real person.
 */
class LeadIntelligence
{
    /**
     * The contact's score and classification, or nulls when nothing scored them.
     *
     * A score stored on the contact wins; otherwise the score the AI agent gave
     * the contact's most recent scored message is used.
     *
     * @return array{score: int|null, classification: string|null}
     */
    public function scoreFor(Contact $contact): array
    {
        return $this->scoresFor(collect([$contact]))[$contact->id];
    }

    /**
     * The same for many contacts, with a single query.
     *
     * @param  Collection<int, Contact>  $contacts
     * @return array<string, array{score: int|null, classification: string|null}>
     */
    public function scoresFor(Collection $contacts): array
    {
        $agentScores = $this->latestAgentScores($contacts->pluck('id')->all());

        return $contacts->mapWithKeys(function (Contact $contact) use ($agentScores) {
            $attrs = $contact->custom_attributes ?? [];
            $score = $this->validScore($attrs['lead_score'] ?? null) ?? $agentScores[$contact->id] ?? null;

            return [$contact->id => [
                'score' => $score,
                'classification' => $attrs['lead_classification'] ?? $this->classify($score),
            ]];
        })->all();
    }

    public function classify(?int $score): ?string
    {
        return match (true) {
            $score === null => null,
            $score >= 80 => 'Qualified',
            $score >= 60 => 'Hot',
            $score >= 30 => 'Warm',
            default => 'Cold',
        };
    }

    /**
     * @param  array<int, string>  $contactIds
     * @return array<string, int|null>
     */
    private function latestAgentScores(array $contactIds): array
    {
        // Two kinds of stored score were never real and are skipped: the fixed
        // score older agents recorded when scoring failed (it has no "features"),
        // and scores of the sentence that used to replace a failed voice note.
        return Message::whereIn('contact_id', $contactIds)
            ->whereNotNull('raw_payload->telemetry->lead_scoring->lead_score')
            ->whereNotNull('raw_payload->telemetry->lead_scoring->features')
            ->where(fn ($query) => $query
                ->whereNull('raw_payload->telemetry->asr_provider')
                ->orWhere('raw_payload->telemetry->asr_provider', '!=', 'fallback_mock'))
            ->selectRaw("distinct on (contact_id) contact_id, raw_payload->'telemetry'->'lead_scoring'->>'lead_score' as agent_score")
            ->orderBy('contact_id')
            ->orderByDesc('created_at')
            ->get()
            ->mapWithKeys(fn (Message $message) => [$message->contact_id => $this->validScore($message->agent_score)])
            ->all();
    }

    private function validScore(mixed $score): ?int
    {
        return is_numeric($score) && $score >= 0 && $score <= 100 ? (int) round((float) $score) : null;
    }
}
