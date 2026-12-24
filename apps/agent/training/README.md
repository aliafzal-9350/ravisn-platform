# Training and evaluation

Everything needed to train the team's intent model and to measure the AI, following the evaluation plan in the project report. The team's own labelled data does not exist yet, so the only results so far are those of our small model on public messages: see [MODEL_CARD.md](MODEL_CARD.md). The figures marked † in the report are targets and must be replaced by the output of these scripts.

Run all commands from `apps/agent`.

| Step | Command | Needs |
| :--- | :--- | :--- |
| Build the public data and train the small model | see [MODEL_CARD.md](MODEL_CARD.md) | A CPU, a Gemini key |
| Check the quality checker of the Insights page | `python -m training.evaluate_quality` | An API key |
| Check the dataset | `python -m training.dataset training/data` | Labelled messages |
| Train Qwen (optional) | `python -m training.train_lora training/data` | A GPU |
| Compare classifiers (Table 37) | `python -m training.evaluate_intents training/data` | API keys, the served model |
| Compare search methods (Table 36) | `python -m training.evaluate_retrieval training/data/questions.jsonl --tenant 1` | Uploaded documents, Gemini or OpenAI key |
| Judge the answers (Table 38) | `python -m training.evaluate_answers training/data/questions.jsonl --tenant 1` | Same, and `pip install -r training/requirements.txt` |

Results are saved in `training/results/` with the date and a fingerprint of the test file. The report asks for the average of three runs.

## 1. The messages

`training/data/` holds `train.jsonl`, `validation.jsonl` and `test.jsonl`, one message per line. The folder is not committed: these are real customers' words, so keep it in the team's private storage and version it there.

```json
{"text": "mera order abhi tak nahi aaya", "conversation_id": "shop1-0042", "language": "roman_urdu", "intent": "order_support", "frustration": 0.4, "needs_person": false, "labels": [{"intent": "order_support", "needs_person": false}, {"intent": "order_support", "needs_person": false}]}
```

(This line only shows the format.)

| Field | Meaning |
| :--- | :--- |
| `text` | The message, with names removed. Write phone numbers as `[PHONE_1]`, e-mail addresses as `[EMAIL_1]` and CNICs as `[CNIC_1]`, as the live system does |
| `conversation_id` | Any code; messages of one conversation must stay in one file |
| `language` | `roman_urdu`, `mixed` or `english` |
| `intent` | `faq_inquiry`, `product_sales`, `order_support`, `appointment_booking` or `human_escalation`. Definitions: `src/services/intent_prompt.py` |
| `frustration` | 0.0 (calm), 0.3 (a little impatient), 0.6 (annoyed), 0.9 (very angry), 1.0 (furious) |
| `needs_person` | Should staff take over? |
| `labels` | Test set only: what each of the two annotators chose **before** discussing it. `intent` and `needs_person` above hold the agreed answer |
| `synthetic` | `true` for an invented message. Allowed in `train` only |

- Collect messages only from businesses and customers who agreed to it.
- Test set: at least 300 messages, planned as 120 Roman Urdu, 105 mixed and 75 English. For training, aim for a few hundred per intent.
- Fix the test set before training and never tune anything on it.

The check stops on contact details, a message or conversation that is in two files, synthetic test messages and missing labels. It warns when Cohen's kappa is below 0.75.

## 2. Train

A free Colab or Kaggle GPU is enough. The model is Qwen2.5-0.5B-Instruct with LoRA (r = 16, alpha = 32); the best epoch on `validation.jsonl` is kept.

```bash
pip install -r requirements.txt -r training/requirements.txt
python -m training.train_lora training/data
```

## 3. Serve

Convert the result with [llama.cpp](https://github.com/ggml-org/llama.cpp) and load it into Ollama:

```bash
python llama.cpp/convert_hf_to_gguf.py training/output/merged --outtype q8_0 --outfile training/output/ravisn-intent.gguf
# On the server, from the repository root:
docker compose --profile intent up -d ollama
docker compose exec ollama ollama create ravisn-intent -f /training/Modelfile
```

Set `INTENT_MODEL_URL=http://ollama:11434` in `.env` and restart `agent` and `agent-worker`. The prompt in `intent_prompt.py` is part of the model: changing it means training again. Replace a served model only if the new one scores at least as well on the test set (REQ-SF9-7).

## 4. The questions

`training/data/questions.jsonl`: 150 questions that the uploaded documents answer and 40 that they do not.

```json
{"question": "refund kitne din mein milta hai?", "answer": "Within 7 business days.", "relevant": ["Refunds are paid within 7 business days"]}
{"question": "Do you ship to Canada?", "relevant": []}
```

`relevant` holds a short exact phrase from every passage that answers the question; a passage counts as correct when it contains one of them. An empty list means that the documents do not have the answer.

**About the target Precision@3 of 0.85.** It is the share of correct passages among the first three. A question with a single correct passage can reach 0.33 at most, however good the search is, so 0.85 is only possible if most questions have three. The script prints the highest value your questions allow. If it is below 0.85, report Recall@3 and MRR next to it, or agree on another target with your supervisor.

`evaluate_retrieval` also saves the re-ranker's best score for answerable and unanswerable questions. Choose `EVIDENCE_STRONG` and `EVIDENCE_WEAK` between the two groups, on questions that are not in the final test.

Ragas uses an AI model as the judge, which can be wrong. Check at least 30 answers by hand, and fill in `invented` for the unanswerable ones.
