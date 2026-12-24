<?php

namespace App\Http\Controllers\Client;

use App\Http\Controllers\Controller;
use App\Jobs\ProcessCampaign;
use App\Models\AuditLog;
use App\Models\Campaign;
use App\Models\CampaignRecipient;
use App\Models\Contact;
use App\Models\WhatsappAccount;
use App\Services\Campaigns\RecipientList;
use App\Services\Campaigns\TemplateComponents;
use App\Services\WhatsApp\WhatsAppCloudApi;
use App\Support\Csv;
use App\Support\PhoneNumber;
use Carbon\CarbonImmutable;
use DateTimeZone;
use Illuminate\Http\Client\ConnectionException;
use Illuminate\Http\Client\RequestException;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\RedirectResponse;
use Illuminate\Http\Request;
use Illuminate\Validation\Rule;
use Inertia\Inertia;
use Inertia\Response;
use Symfony\Component\HttpFoundation\StreamedResponse;

class CampaignController extends Controller
{
    /**
     * Display a listing of campaigns.
     */
    public function index(Request $request): Response
    {
        $tenant = $request->user()->tenant;

        $campaigns = $tenant->campaigns()
            ->with(['messageTemplate', 'whatsappAccount'])
            ->latest()
            ->paginate(15)
            ->through(fn (Campaign $campaign): array => [
                'id' => (string) $campaign->id,
                'name' => $campaign->name,
                'status' => $campaign->status,
                'message_type' => $campaign->message_type,
                'message_label' => $campaign->message_type === 'direct'
                    ? __('Direct message')
                    : $campaign->messageTemplate?->name,
                'phone_number' => $campaign->whatsappAccount->phone_number,
                'total_recipients' => $campaign->total_recipients,
                'sent_count' => $campaign->sent_count,
                'delivered_count' => $campaign->delivered_count,
                'failed_count' => $campaign->failed_count,
                'read_count' => $campaign->read_count,
                'progress' => $campaign->progressPercentage(),
                'scheduled_at' => $this->formatScheduledAt($campaign),
                'scheduled_timezone' => $campaign->scheduled_timezone,
                'created_at' => $campaign->created_at->format('Y-m-d H:i'),
            ]);

        return Inertia::render('client/campaigns/index', [
            'campaigns' => $campaigns,
        ]);
    }

    /**
     * Show the form to create a new campaign.
     */
    public function create(Request $request): Response
    {
        $tenant = $request->user()->tenant;

        $accounts = $tenant->whatsappAccounts()
            ->whereIn('status', ['active', 'ACTIVE'])
            ->get()
            ->map(fn ($account): array => [
                'id' => (string) $account->id,
                'phone_number' => $account->phone_number,
                'display_name' => $account->display_name,
                'daily_limit' => $this->dailyLimit($account),
            ]);

        $templates = $tenant->messageTemplates()
            ->whereIn('status', ['approved', 'APPROVED'])
            ->get()
            ->map(fn ($template): array => [
                'id' => (string) $template->id,
                'name' => $template->name,
                'language' => $template->language,
                'category' => $template->category,
                'status' => strtoupper($template->status),
                'whatsapp_account_id' => (string) $template->whatsapp_account_id,
                'components' => $template->components,
            ]);

        $groups = $tenant->contactGroups()
            ->withCount('contacts')
            ->get()
            ->map(fn ($group): array => [
                'id' => (string) $group->id,
                'name' => $group->name,
                'contacts_count' => $group->contacts_count,
            ]);

        return Inertia::render('client/campaigns/create', [
            'accounts' => $accounts,
            'templates' => $templates,
            'groups' => $groups,
            'timezones' => DateTimeZone::listIdentifiers(),
            'defaultTimezone' => config('app.timezone', 'UTC'),
        ]);
    }

    /**
     * Store a new campaign.
     */
    public function store(Request $request): RedirectResponse
    {
        $validated = $request->validate([
            'name' => ['required', 'string', 'max:255'],
            'whatsapp_account_id' => ['required', 'string', 'exists:whatsapp_accounts,id'],
            'message_type' => ['required', Rule::in(['template', 'direct'])],
            'message_template_id' => [
                Rule::requiredIf(fn (): bool => $request->input('message_type', 'template') === 'template'),
                'nullable',
                'string',
                'exists:message_templates,id',
            ],
            'direct_message_body' => [
                Rule::requiredIf(fn (): bool => $request->input('message_type') === 'direct'),
                'nullable',
                'string',
                'max:4096',
            ],
            'header_image' => ['nullable', 'image', 'max:5120'],
            'header_media_url' => ['nullable', 'url', 'max:2048'],
            'scheduled_at' => ['nullable', 'date'],
            'scheduled_timezone' => ['required_with:scheduled_at', 'nullable', 'timezone'],
            'contact_group_id' => ['nullable', 'string', 'exists:contact_groups,id'],
            'recipients_file' => ['nullable', 'file', 'mimes:csv,txt', 'max:5120'],
            'default_name' => ['nullable', 'string', 'max:60'],
            'opt_in_confirmed' => ['accepted'],
            'recipients' => ['required_without_all:contact_group_id,recipients_file', 'array', 'max:'.RecipientList::MAX_ROWS],
            'recipients.*.phone_number' => ['required_with:recipients', 'string'],
            'recipients.*.variables' => ['nullable', 'array'],
        ]);

        $tenant = $request->user()->tenant;
        $messageType = $validated['message_type'];
        $scheduledAt = $this->scheduledAtFromRequest($validated);

        if ($scheduledAt && $scheduledAt->lte(now())) {
            return back()->withErrors([
                'scheduled_at' => __('The scheduled dispatch time must be in the future.'),
            ])->withInput();
        }

        // Verify account and template belong to tenant
        $account = $tenant->whatsappAccounts()->findOrFail($validated['whatsapp_account_id']);
        $template = null;

        if ($messageType === 'template') {
            $template = $tenant->messageTemplates()
                ->where('whatsapp_account_id', (string) $account->id)
                ->whereIn('status', ['approved', 'APPROVED'])
                ->findOrFail($validated['message_template_id']);

            // Validate header image requirement if template has an IMAGE header component
            $hasImageHeader = false;
            $components = is_string($template->components) ? json_decode($template->components, true) : $template->components;
            foreach ($components ?: [] as $c) {
                if (strtoupper($c['type'] ?? '') === 'HEADER' && strtoupper($c['format'] ?? '') === 'IMAGE') {
                    $hasImageHeader = true;
                    break;
                }
            }

            if ($hasImageHeader && ! $request->hasFile('header_image') && empty($validated['header_media_url'])) {
                return back()->withErrors([
                    'header_image' => __('This template requires a header image. Please upload an image or provide an image URL.'),
                ])->withInput();
            }
        }

        $headerMediaUrl = $validated['header_media_url'] ?? null;
        if ($request->hasFile('header_image')) {
            $path = $request->file('header_image')->store('campaigns/headers', 'public');
            $headerMediaUrl = asset('storage/'.$path);
        }

        try {
            $list = match (true) {
                ! empty($validated['contact_group_id']) => new RecipientList($tenant, $tenant->contactGroups()
                    ->findOrFail($validated['contact_group_id'])->contacts()->get()
                    ->map(fn ($contact) => [
                        'phone_number' => $contact->phone ?? $contact->phone_number,
                        'name' => (string) $contact->name,
                        'variables' => [
                            (string) $contact->name, $contact->var1 ?? '', $contact->var2 ?? '',
                            $contact->var3 ?? '', $contact->var4 ?? '', $contact->var5 ?? '',
                        ],
                    ])),
                $request->hasFile('recipients_file') => RecipientList::fromCsv($tenant, $request->file('recipients_file')->getPathname()),
                default => new RecipientList($tenant, $validated['recipients']),
            };
        } catch (\InvalidArgumentException $e) {
            return back()->withErrors(['recipients' => $e->getMessage()])->withInput();
        }

        if ($list->valid === []) {
            return back()->withErrors(['recipients' => __('No valid, opted-in number was found in this list.')])->withInput();
        }

        $campaign = $tenant->campaigns()->create([
            'whatsapp_account_id' => $account->id,
            'message_template_id' => $template?->id,
            'message_type' => $messageType,
            'direct_message_body' => $messageType === 'direct' ? $validated['direct_message_body'] : null,
            'header_media_url' => $headerMediaUrl,
            'name' => $validated['name'],
            'status' => $scheduledAt ? 'scheduled' : 'draft',
            'total_recipients' => count($list->valid),
            'opt_in_confirmed_at' => now(),
            'opt_in_confirmed_by' => $request->user()->id,
            'scheduled_at' => $scheduledAt,
            'scheduled_timezone' => $scheduledAt ? $validated['scheduled_timezone'] : null,
        ]);

        $list->saveContacts($tenant);
        $defaultName = $validated['default_name'] ?? 'Customer';
        foreach (array_chunk($list->valid, 500) as $part) {
            CampaignRecipient::insert(array_map(fn ($entry) => [
                'campaign_id' => $campaign->id,
                'phone_number' => $entry['phone_number'],
                // The name fills {{1}}; Meta refuses an empty value.
                'template_variables' => $entry['variables'] === [] ? null
                    : json_encode([$entry['variables'][0] ?: $defaultName, ...array_slice($entry['variables'], 1)]),
                'status' => 'pending',
                'created_at' => now(),
                'updated_at' => now(),
            ], $part));
        }
        AuditLog::record($request->user(), $scheduledAt ? 'campaign.scheduled' : 'campaign.created', $campaign->name, $list->summary);

        Inertia::flash('toast', ['type' => 'success', 'message' => __('Campaign created successfully.')]);

        return to_route('client.campaigns.show', $campaign);
    }

    /**
     * Display a campaign's details.
     */
    public function show(Request $request, Campaign $campaign): Response
    {
        $tenant = $request->user()->tenant;

        if ((string) $campaign->tenant_id !== (string) $tenant->id) {
            abort(403);
        }

        $campaign->load(['messageTemplate', 'whatsappAccount']);

        $recipients = $campaign->recipients()
            ->latest()
            ->paginate(50)
            ->through(fn (CampaignRecipient $recipient): array => [
                'id' => (string) $recipient->id,
                'phone_number' => $recipient->phone_number,
                'status' => $recipient->status,
                'error_message' => $recipient->error_message,
                'sent_at' => $recipient->sent_at?->format('H:i:s'),
                'delivered_at' => $recipient->delivered_at?->format('H:i:s'),
                'read_at' => $recipient->read_at?->format('H:i:s'),
                'replied_at' => $recipient->replied_at?->format('H:i:s'),
            ]);

        return Inertia::render('client/campaigns/show', [
            'campaign' => [
                'id' => (string) $campaign->id,
                'name' => $campaign->name,
                'status' => $campaign->status,
                'message_type' => $campaign->message_type,
                'message_label' => $campaign->message_type === 'direct'
                    ? __('Direct message')
                    : $campaign->messageTemplate?->name,
                'direct_message_body' => $campaign->direct_message_body,
                'header_media_url' => $campaign->header_media_url,
                'phone_number' => $campaign->whatsappAccount->phone_number,
                'total_recipients' => $campaign->total_recipients,
                'sent_count' => $campaign->sent_count,
                'delivered_count' => $campaign->delivered_count,
                'failed_count' => $campaign->failed_count,
                'read_count' => $campaign->read_count,
                'skipped_count' => $campaign->skipped_count,
                'daily_limit' => $this->dailyLimit($campaign->whatsappAccount),
                'replied_count' => $campaign->recipients()->whereNotNull('replied_at')->count(),
                'total_cost' => number_format((float) $campaign->total_cost, 4),
                'progress' => $campaign->progressPercentage(),
                'scheduled_at' => $this->formatScheduledAt($campaign),
                'scheduled_timezone' => $campaign->scheduled_timezone,
                'started_at' => $campaign->started_at?->format('Y-m-d H:i'),
                'completed_at' => $campaign->completed_at?->format('Y-m-d H:i'),
                'created_at' => $campaign->created_at->format('Y-m-d H:i'),
            ],
            'recipients' => $recipients,
        ]);
    }

    /**
     * Start a campaign.
     */
    public function start(Request $request, Campaign $campaign): RedirectResponse
    {
        $tenant = $request->user()->tenant;

        if ((string) $campaign->tenant_id !== (string) $tenant->id) {
            abort(403);
        }

        if ($campaign->opt_in_confirmed_at === null) {
            Inertia::flash('toast', ['type' => 'error', 'message' => __('Nobody confirmed that these customers agreed to be messaged. Create the campaign again and confirm it.')]);

            return to_route('client.campaigns.show', $campaign);
        }

        // One statement, so that two clicks cannot start it twice.
        $started = $tenant->campaigns()->whereKey($campaign->id)->whereIn('status', ['draft', 'scheduled', 'paused'])
            ->update(['status' => 'processing', 'started_at' => $campaign->started_at ?? now()]);
        if ($started === 0) {
            Inertia::flash('toast', ['type' => 'error', 'message' => __('Campaign cannot be started in its current state.')]);

            return to_route('client.campaigns.show', $campaign);
        }

        ProcessCampaign::dispatch($campaign->refresh());
        AuditLog::record($request->user(), 'campaign.started', $campaign->name, ['recipients' => $campaign->total_recipients]);

        Inertia::flash('toast', ['type' => 'success', 'message' => __('Campaign started! Messages are being sent.')]);

        return to_route('client.campaigns.show', $campaign);
    }

    /**
     * Send the message to one number, normally the administrator's own, before the customers get it.
     */
    public function test(Request $request, Campaign $campaign, WhatsAppCloudApi $whatsApp): JsonResponse
    {
        abort_if((string) $campaign->tenant_id !== (string) $request->user()->tenant_id, 403);

        $phone = PhoneNumber::normalise($request->validate(['phone_number' => ['required', 'string', 'max:30']])['phone_number']);
        if ($phone === null) {
            return response()->json(['message' => __('This is not a valid phone number.')], 422);
        }
        if (Contact::where('tenant_id', $campaign->tenant_id)->whereIn('phone_number', PhoneNumber::forms($phone))->where('opted_out', true)->exists()) {
            return response()->json(['message' => __('This number has opted out of messages.')], 422);
        }

        $account = $campaign->whatsappAccount;
        $template = $campaign->messageTemplate;
        if (! $account || ($campaign->message_type !== 'direct' && ! $template)) {
            return response()->json(['message' => __('The WhatsApp account or the template of this campaign no longer exists.')], 422);
        }
        if ($account->access_token) {
            $whatsApp->withToken($account->access_token);
        }

        try {
            // With the first customer's values, to see it as they will.
            $campaign->message_type === 'direct'
                ? $whatsApp->sendTextMessage($account->phone_number_id, $phone, (string) $campaign->direct_message_body)
                : $whatsApp->sendTemplateMessage($account->phone_number_id, $phone, $template->name, $template->language,
                    TemplateComponents::for($template, $campaign->recipients()->oldest('id')->first()?->template_variables ?? [], $campaign->header_media_url));
        } catch (RequestException $e) {
            return response()->json(['message' => __('WhatsApp refused the message: :reason', ['reason' => $e->response->json('error.message', 'unknown reason')])], 422);
        } catch (ConnectionException) {
            return response()->json(['message' => __('WhatsApp could not be reached. Please try again.')], 502);
        }

        AuditLog::record($request->user(), 'campaign.tested', $campaign->name);

        return response()->json(['message' => __('Test message sent. Check it on the phone.')]);
    }

    /**
     * Pause a campaign.
     */
    public function pause(Request $request, Campaign $campaign): RedirectResponse
    {
        $tenant = $request->user()->tenant;

        if ((string) $campaign->tenant_id !== (string) $tenant->id) {
            abort(403);
        }

        if ($campaign->status !== 'processing') {
            Inertia::flash('toast', ['type' => 'error', 'message' => __('Only processing campaigns can be paused.')]);

            return to_route('client.campaigns.show', $campaign);
        }

        $campaign->update(['status' => 'paused']);
        AuditLog::record($request->user(), 'campaign.paused', $campaign->name);

        Inertia::flash('toast', ['type' => 'info', 'message' => __('Campaign paused.')]);

        return to_route('client.campaigns.show', $campaign);
    }

    /**
     * Stop a campaign for good: numbers not sent yet are skipped.
     */
    public function cancel(Request $request, Campaign $campaign): RedirectResponse
    {
        abort_if((string) $campaign->tenant_id !== (string) $request->user()->tenant_id, 403);

        if (in_array($campaign->status, ['draft', 'scheduled', 'processing', 'paused'], true)) {
            // The status first: messages waiting in the queue check it before sending.
            $campaign->update(['status' => 'cancelled', 'completed_at' => now()]);
            $skipped = $campaign->recipients()->where('status', 'pending')
                ->update(['status' => 'skipped', 'error_message' => 'Campaign cancelled.']);
            $campaign->increment('skipped_count', $skipped);
            AuditLog::record($request->user(), 'campaign.cancelled', $campaign->name, ['skipped' => $skipped]);
            Inertia::flash('toast', ['type' => 'info', 'message' => __('Campaign cancelled.')]);
        }

        return to_route('client.campaigns.show', $campaign);
    }

    /**
     * Download the campaign report as CSV.
     */
    public function export(Request $request, Campaign $campaign): StreamedResponse
    {
        abort_if((string) $campaign->tenant_id !== (string) $request->user()->tenant_id, 403);

        return response()->streamDownload(function () use ($campaign) {
            $file = fopen('php://output', 'w');
            fwrite($file, "\u{FEFF}"); // lets Excel read Urdu names
            fputcsv($file, ['Phone', 'Name', 'Status', 'Error', 'Sent', 'Delivered', 'Read', 'Replied'], escape: '');
            foreach ($campaign->recipients()->lazyById(1000) as $recipient) {
                fputcsv($file, Csv::row([
                    $recipient->phone_number, $recipient->template_variables[0] ?? '', $recipient->status, $recipient->error_message,
                    ...array_map(fn ($time) => $time?->format('Y-m-d H:i:s'), [$recipient->sent_at, $recipient->delivered_at, $recipient->read_at, $recipient->replied_at]),
                ]), escape: '');
            }
            fclose($file);
        }, "campaign-{$campaign->id}.csv", ['Content-Type' => 'text/csv; charset=UTF-8']);
    }

    /** How many customers Meta lets this number start a conversation with in 24 hours; null when unknown or unlimited. */
    private function dailyLimit(WhatsappAccount $account): ?int
    {
        return preg_match('/^TIER_(\d+)(K?)$/', strtoupper((string) $account->messaging_limit_tier), $tier)
            ? (int) $tier[1] * ($tier[2] === 'K' ? 1000 : 1)
            : null;
    }

    /**
     * Delete a campaign and its recipient delivery logs.
     */
    public function destroy(Request $request, Campaign $campaign): RedirectResponse
    {
        $tenant = $request->user()->tenant;

        if (! $tenant || (string) $campaign->tenant_id !== (string) $tenant->id) {
            abort(403);
        }

        // Delete associated recipients & logs
        $campaign->recipients()->delete();

        // Delete campaign
        $campaign->delete();
        AuditLog::record($request->user(), 'campaign.deleted', $campaign->name);

        Inertia::flash('toast', [
            'type' => 'success',
            'message' => __('Campaign deleted successfully.'),
        ]);

        return to_route('client.campaigns.index');
    }

    /**
     * Check an uploaded list and say who would be sent to; nothing is saved.
     */
    public function uploadRecipients(Request $request): JsonResponse
    {
        $request->validate(['file' => ['required', 'file', 'mimes:csv,txt', 'max:5120']]);

        try {
            $list = RecipientList::fromCsv($request->user()->tenant, $request->file('file')->getPathname());
        } catch (\InvalidArgumentException $e) {
            return response()->json(['message' => $e->getMessage()], 422);
        }

        return response()->json([
            'summary' => $list->summary,
            'preview' => $list->valid[0] ?? null,
            'rejected' => array_map(fn ($entry) => [...$entry, 'cells' => Csv::row($entry)], $list->rejected),
        ]);
    }

    /**
     * Convert the user-selected local scheduled time into UTC storage time.
     *
     * @param  array<string, mixed>  $validated
     */
    protected function scheduledAtFromRequest(array $validated): ?CarbonImmutable
    {
        if (empty($validated['scheduled_at'])) {
            return null;
        }

        return CarbonImmutable::parse(
            $validated['scheduled_at'],
            $validated['scheduled_timezone'] ?? config('app.timezone', 'UTC'),
        )->utc();
    }

    /**
     * Format scheduled time in the timezone selected when the campaign was created.
     */
    protected function formatScheduledAt(Campaign $campaign): ?string
    {
        if (! $campaign->scheduled_at) {
            return null;
        }

        return $campaign->scheduled_at
            ->copy()
            ->timezone($campaign->scheduled_timezone ?? config('app.timezone', 'UTC'))
            ->format('Y-m-d H:i');
    }
}
