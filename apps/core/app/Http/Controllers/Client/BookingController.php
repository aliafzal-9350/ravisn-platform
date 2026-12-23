<?php

namespace App\Http\Controllers\Client;

use App\Http\Controllers\Controller;
use App\Models\Contact;
use App\Models\Message;
use App\Models\Thread;
use App\Services\LeadIntelligence;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Inertia\Inertia;
use Inertia\Response;

class BookingController extends Controller
{
    public function __construct(private LeadIntelligence $leads) {}

    /**
     * Display Bookings and Lead Intelligence.
     *
     * Every value is something the workspace recorded; what is unknown is null
     * and the page says so.
     */
    public function index(Request $request): Response
    {
        $tenant = $request->user()->tenant;
        abort_if($tenant === null, 403, 'Your account is not attached to a workspace.');

        $contacts = $tenant->contacts()->with(['threads' => function ($q) {
            $q->latest('last_message_at');
        }])
            ->orderByDesc('updated_at')
            ->get();

        $scores = $this->leads->scoresFor($contacts);

        $contacts = $contacts
            ->map(function (Contact $contact) use ($scores) {
                $attrs = $contact->custom_attributes ?? [];
                $lead = $scores[$contact->id];
                $thread = $contact->threads->first();

                return [
                    'id' => (string) $contact->id,
                    'name' => $contact->full_name,
                    'phone' => $contact->phone_number ?? $contact->phone,
                    'handle' => $contact->instagram_igsid ?? $contact->messenger_psid ?? null,
                    'channel_type' => $thread?->channel_type,
                    'industry' => $contact->industry ?? $attrs['category'] ?? null,
                    'budget' => $attrs['budget'] ?? null,
                    'meeting_scheduled_at' => $attrs['meeting_scheduled_at'] ?? null,
                    'lead_score' => $lead['score'],
                    'lead_classification' => $lead['classification'],
                    'last_contacted_at' => $thread?->last_message_at?->format('Y-m-d H:i'),
                    'thread_id' => $thread ? (string) $thread->id : null,
                ];
            });

        $averageScore = $contacts->whereNotNull('lead_score')->avg('lead_score');

        return Inertia::render('client/bookings/index', [
            'leads' => $contacts,
            'summaryStats' => [
                'total_leads' => $contacts->count(),
                'qualified_count' => $contacts->where('lead_classification', 'Qualified')->count(),
                'hot_count' => $contacts->where('lead_classification', 'Hot')->count(),
                'avg_lead_score' => $averageScore === null ? null : (int) round($averageScore),
            ],
        ]);
    }

    /**
     * Get the recorded lead details and transcript for the slide-over drawer.
     */
    public function showSummary(Request $request, string $contactId): JsonResponse
    {
        $tenant = $request->user()->tenant;
        abort_if($tenant === null, 403, 'Your account is not attached to a workspace.');

        $contact = $tenant->contacts()->findOrFail($contactId);
        $thread = Thread::where('contact_id', $contact->id)->latest('last_message_at')->first();

        $messages = [];
        if ($thread) {
            $messages = Message::where('thread_id', $thread->id)
                ->orderBy('created_at', 'asc')
                ->get()
                ->map(fn ($m) => [
                    'id' => (string) $m->id,
                    'direction' => $m->direction,
                    'content' => $m->content,
                    'is_ai_generated' => (bool) $m->is_ai_generated,
                    'ai_model' => $m->ai_model,
                    'created_at' => $m->created_at->format('M d, H:i'),
                ]);
        }

        $attrs = $contact->custom_attributes ?? [];
        $lead = $this->leads->scoreFor($contact);

        $recordedDetails = array_filter([
            'Industry' => $contact->industry ?? $attrs['category'] ?? null,
            'Budget' => $attrs['budget'] ?? null,
            'Consultation' => $attrs['meeting_scheduled_at'] ?? null,
        ], fn ($value) => filled($value));

        return response()->json([
            'contact' => [
                'id' => (string) $contact->id,
                'name' => $contact->full_name,
                'phone' => $contact->phone_number ?? $contact->phone,
                'email' => $contact->email,
                'lead_score' => $lead['score'],
                'classification' => $lead['classification'],
            ],
            'executive_summary' => $attrs['ai_summary'] ?? null,
            'key_discussion_points' => array_map(
                fn (string $label, $value) => "{$label}: {$value}",
                array_keys($recordedDetails),
                array_values($recordedDetails)
            ),
            'transcript' => $messages,
        ]);
    }
}
