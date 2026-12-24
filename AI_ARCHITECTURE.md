# AI & LangGraph Multi-Agent Architecture — RAVISN

## 1. Multi-AI Provider Cascade Priority

The RAVISN intelligence tier tries four AI providers in order. Phone numbers, e-mail addresses and CNICs are masked before a provider sees them:

```text
  [ Primary: Groq Cloud ]
  - Model: llama-3.3-70b-versatile
  - Temperature: 0.3 | Max Retries: 1
            │
            ▼ (On Timeout / 429 Rate Limit / 5xx Error)
  [ Fallback 1: Google Gemini ]
  - Model: gemini-2.5-flash
  - Temperature: 0.3
            │
            ▼ (On Failure)
  [ Fallback 2: xAI Grok ]
  - Model: grok-3-mini
  - Temperature: 0.3
            │
            ▼ (On Failure)
  [ Fallback 3: OpenAI ]
  - Model: gpt-4o-mini / gpt-4o
            │
            ▼ (On Quota / Network Depletion)
  [ Nobody answers: the conversation is handed to a person ]
```

---

## 2. Audio & Speech Processing (Voice Notes)

Voice notes from WhatsApp and Instagram are transcribed automatically via `AudioService`:
- **Primary Provider:** Groq Whisper (`whisper-large-v3`).
- **Secondary Provider:** Local / containerized Faster-Whisper CPU/GPU fallback.
- **Telemetry Ingestion:** `asr_latency_ms` and `asr_provider` attached to conversation state.
- **Failure:** a voice note that cannot be downloaded or transcribed is never given stand-in text; the conversation is handed to a person.

---

## 3. Lead Scoring & Qualification Engine

In `apps/agent/src/scoring/lead_scorer.py`:
- **Scoring Range:** 0 to 100 points based on message sentiment, high-intent keywords (e.g. *pricing, enterprise, demo, purchase, contract*), conversation depth, and channel signals.
- **Classification Categories:**
  - **`qualified` ($\ge 80$ pts):** Ready for sales team outreach; priority notification dispatched.
  - **`hot` ($60 - 79$ pts):** High purchase intent.
  - **`warm` ($30 - 59$ pts):** Engaged customer inquiring about features.
  - **`cold` ($< 30$ pts):** General inquiry or non-buying question.

---

## 4. Intent and frustration

`services/intent_classifier.py` gives every message one of five intents (`faq_inquiry`, `product_sales`, `order_support`, `appointment_booking`, `human_escalation`) and a frustration score from 0 to 1. It asks, in order: a fixed pattern for "I want a person", the team's fine-tuned model (`INTENT_MODEL_URL`), a hosted model, keyword rules. From the workspace's threshold (0.85 unless changed under Prompt Tuning) the conversation goes to a person.

---

## 5. AI Actions: Bookings, Orders and Follow-ups

The AI can act for a customer, but it can only *propose*. Off by default; a client switches it on under **AI Actions**, where it also sets its price list, hours and approval limit.

```
transcribe -> settle_proposal -> route_intent -> retrieve_rag -> check_guardrails -> act -> generate_response -> score_lead
                   |                                                                  |
                   +-- customer answered an open proposal: reply and stop             +-- unsure: human_handoff
```

1. `act_node` (`apps/agent/src/graph/nodes/action_nodes.py`) gives the model `book_consultation_slot`, `propose_order`, `propose_follow_up`, `lookup_product_inventory`, `update_crm_lead_stage` and `escalate_to_human_staff`. There is no tool to confirm. Arguments are checked against each tool's JSON schema, at most five steps run for one message, and every call is logged in `tool_executions` without personal details.
2. A proposal goes to Laravel (`POST /api/internal/ai-actions/*`, `X-Internal-Token`). `ActionService` checks that the conversation belongs to the tenant, takes prices and hours from the client's settings, and returns the exact text the customer must confirm.
3. `CustomerAnswer` reads the customer's next message. Only a clear yes, written after the details were delivered, creates the record. "haan lekin address change karo" does not. A voice note never confirms; the AI asks for a typed answer.
4. Orders above the approval limit are saved as `needs_approval` and go to staff.
5. Every step is added to `ai_action_events`, which the app never updates or deletes.

Follow-ups are sent by `follow-ups:send-due` (every minute). Outside Meta's 24-hour window, after a staff takeover, or if Meta refuses the message, staff get a notification instead. Customers who opted out are never messaged.
