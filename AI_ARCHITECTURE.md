# AI & LangGraph Multi-Agent Architecture — RAVISN

## 1. Multi-AI Provider Cascade Priority

The RAVISN intelligence tier tries up to four AI providers in order. A provider without an API key is skipped, so **one key is enough**: with only `GEMINI_API_KEY` (from [Google AI Studio](https://aistudio.google.com/apikey)) Gemini writes the answers, transcribes voice notes and indexes documents. On Google's free plan the content may be used to improve Google's products, so use it for testing only and a paid key for real customers. Phone numbers, e-mail addresses and CNICs are masked before a provider sees them:

```text
  [ Primary: Groq Cloud ]
  - Model: openai/gpt-oss-120b
  - Temperature: 0.3 | Max Retries: 1
            │
            ▼ (On Timeout / 429 Rate Limit / 5xx Error)
  [ Fallback 1: Google Gemini ]
  - Model: gemini-3.8-flash, then gemini-3.5-flash-lite
  - Temperature: 0.3
            │
            ▼ (On Failure)
  [ Fallback 2: xAI Grok ]
  - Model: grok-4.3
  - Temperature: 0.3
            │
            ▼ (On Failure)
  [ Fallback 3: OpenAI ]
  - Model: gpt-6-luna
            │
            ▼ (On Quota / Network Depletion)
  [ Nobody answers: the conversation is handed to a person ]
```

A model that is overloaded, too slow or out of quota is asked last for the next five minutes, so that not every customer waits for it to fail again.

**Gemini's free plan.** In the first run with a real key (24 December 2026) `gemini-3.8-flash` answered none of about eight direct requests ("high demand"), and `gemini-3.5-flash-lite` answered nearly all of them. Each model has its own limits, shown in [Google AI Studio](https://aistudio.google.com/usage). One customer message needs about three model calls, so with a limit of 15 calls a minute the platform can answer about five messages a minute; above that, conversations go to a person. For a demonstration on the free plan, set `GEMINI_CHAT_MODEL=gemini-3.5-flash-lite` so that no time is lost on the other model.

---

## 2. Audio & Speech Processing (Voice Notes)

Voice notes from WhatsApp and Instagram are transcribed automatically via `AudioService`:
- **Silence check:** a recording without speech is not transcribed (a speech model would invent words); the customer is asked to send it again.
- **Order of providers:** Groq Whisper (`whisper-large-v3`), then Gemini, then OpenAI (`gpt-transcribe`). A provider without a key is skipped.
- **Telemetry Ingestion:** `asr_latency_ms` and `asr_provider` attached to conversation state. Every reply also records the time of each step, the tokens and the estimated cost of its text-model calls; the inbox shows them under the message.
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

`services/intent_classifier.py` gives every message one of five intents (`faq_inquiry`, `product_sales`, `order_support`, `appointment_booking`, `human_escalation`) and a frustration score from 0 to 1. It asks, in order: a fixed pattern for "I want a person", the fine-tuned Qwen model if one is served (`INTENT_MODEL_URL`), our own small model (`services/intent_model.py`), a hosted model, keyword rules. Our own model runs inside the agent on a CPU, so a message it is sure about (0.6 or more) needs no AI provider for this step. Text in Urdu script goes to the hosted model, because ours has only learned Latin letters. How it was trained and how well it does: [MODEL_CARD.md](apps/agent/training/MODEL_CARD.md). From the workspace's threshold (0.85 unless changed under Prompt Tuning) the conversation goes to a person.

---

## 5. Insights: looking back at chats

The **Insights** page (admins only) shows a report on the last 30 days. `php artisan insights:run` makes it: the scheduler runs that command every minute for reports somebody asked for, and at 02:00 for clients who switched on a nightly report. It is not on the queue, because customers' messages wait there.

| Part | How it works |
| :--- | :--- |
| Topics | The latest 100 chats are grouped by what the customers wanted, with how many of them were unhappy |
| Open questions | Messages the AI had no evidence for are grouped. An answer is drafted only from what staff replied in those chats. It enters the knowledge base when a person adds it |
| Quality of replies | Every AI and staff reply gets 1 to 5 for being correct, helpful and polite, at most 100 new ones in a run. An AI reply is compared with the passages, instructions and prices the AI was given; a staff reply only with the conversation |

The agent does the asking (`api/v1/analysis.py`) and drops scores outside the scale and chats that were never sent. Contact details are masked as everywhere else. The scores come from an AI model and can be wrong: use them to find chats worth reading, not to grade people. `python -m training.evaluate_quality` measures the checker on 26 invented replies, 12 of them with a planted fault.

---

## 6. AI Actions: Bookings, Orders and Follow-ups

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
