# Project Status

What exists, how it was checked, and what is open. This replaces a report that said "100% complete" with figures that nobody had measured.

## Built and covered by automated tests

| Feature (SRS) | Notes |
| :--- | :--- |
| SF1 Receiving messages | Signature check, each message stored once, WhatsApp, Messenger and Instagram |
| SF2 Voice notes | Transcribed by Groq, Gemini or OpenAI; a silent note is asked for again, a note that fails goes to a person |
| SF3 Intent and frustration | Our own trained model answers first, then a hosted model and keyword rules. Results on public data: [MODEL_CARD.md](apps/agent/training/MODEL_CARD.md) |
| SF4 Document search | BM25 + vectors, rank fusion, re-ranking, rewriting, "I don't know" |
| SF5 Tools | Bookings, orders, follow-ups, stock, lead stage, handover; the customer confirms before anything is saved |
| SF6 Inbox and takeover | The reply is sent under a lock, so the AI never answers after a person took over |
| SF7 Campaigns from a CSV | Number checks, test message to yourself, opt-in confirmation, pause, resume, cancel, report as CSV |
| SF8 Campaign memory | Broadcasts are saved in the chat, so the AI knows what the customer answers |
| SF9 Settings and roles | Persona, prohibited topics, handover threshold, opening hours |
| SF10 Dashboard | Only measured values; otherwise "Not tracked" |
| Insights (extra) | Topics of chats, draft answers to open questions, quality scores for AI and staff replies. In a check with 26 invented replies the scoring noticed all 12 bad ones and marked none of the 14 good ones; its instructions had been improved once after a first run |

## Open

| Item | What it needs |
| :--- | :--- |
| Fine-tuned Qwen2.5-0.5B intent model | Optional now that our small model is in use: a GPU; the code is in `apps/agent/training` |
| AI quality results (macro-F1, Precision@3, faithfulness) | The team's labelled messages and an AI provider key |
| First run with a real Gemini key | The key. So far only a stand-in server was used |
| Live test with real customers | A Meta test number, then a pilot business and its customers' consent |
| Load test against the SRS speed targets | The reference server; the script is `apps/agent/loadtest/webhooks.py` |

## Where the code differs from the design document

- **Conversation state is not saved with LangGraph's Postgres checkpointer.** The state holds the channel's access token, which must not be stored in plain text (SEC-3). History comes from the messages table, and a retried job reuses its saved answer.
- **The question is also rewritten below 0.45,** not only between 0.45 and 0.70, because Roman Urdu questions about English documents score low at first.
- **The AI cannot set "Contract Pending" or "Closed Won".** Only staff can.
- **A refused or 5xx send is tried three times,** not for six hours. If Meta's answer is lost, or the worker dies while sending, nobody can know whether the customer got the reply. It is not sent again: the AI is paused and a person is asked to look.
