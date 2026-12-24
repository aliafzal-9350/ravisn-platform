<?php

namespace App\Http\Controllers\Internal;

use App\Http\Controllers\Controller;
use App\Models\Message;
use App\Models\Tenant;
use App\Models\Thread;
use App\Services\AiActions\ActionDetails;
use App\Services\AiActions\ActionService;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Validation\Rule;

/** Called by the Python agent while it answers a customer. */
class AiActionController extends Controller
{
    public function __construct(private ActionService $actions) {}

    public function turn(Request $request): JsonResponse
    {
        return response()->json($this->actions->turn(...$this->conversation($request)));
    }

    public function propose(Request $request): JsonResponse
    {
        $data = $request->validate([
            'type' => ['required', Rule::in(ActionDetails::TYPES)],
            'details' => ['present', 'array'],
            'language' => ['required', Rule::in(array_keys(ActionDetails::CONFIRM))],
        ]);

        return response()->json($this->actions->propose(...$this->conversation($request), type: $data['type'], input: $data['details'], language: $data['language']));
    }

    public function handoff(Request $request): JsonResponse
    {
        $data = $request->validate(['reason' => ['required', 'string', 'max:500']]);
        $this->actions->handOver(...$this->conversation($request), reason: $data['reason']);

        return response()->json(['status' => 'handed_over']);
    }

    public function leadStage(Request $request): JsonResponse
    {
        $data = $request->validate([
            'stage' => ['required', Rule::in(ActionService::LEAD_STAGES)],
            'reason' => ['required', 'string', 'max:500'],
        ]);

        return response()->json(['stage' => $this->actions->setLeadStage(...$this->conversation($request), ...$data)]);
    }

    /**
     * The conversation, only if channel, contact and message all belong to the
     * tenant the agent is working for.
     *
     * @return array{tenant: Tenant, thread: Thread, message: Message}
     */
    private function conversation(Request $request): array
    {
        $ids = $request->validate([
            'tenant_id' => ['required', 'integer'],
            'thread_id' => ['required', 'uuid'],
            'message_id' => ['required', 'uuid'],
        ]);

        $tenant = Tenant::findOrFail($ids['tenant_id']);
        $thread = Thread::forTenant($tenant->id)
            ->whereHas('contact', fn ($contact) => $contact->where('tenant_id', $tenant->id))
            ->findOrFail($ids['thread_id']);
        $message = Message::where('thread_id', $thread->id)->where('direction', 'inbound')->findOrFail($ids['message_id']);

        return compact('tenant', 'thread', 'message');
    }
}
