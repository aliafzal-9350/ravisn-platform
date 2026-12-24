# Our own intent and tone model

A small text model (36 MB, `src/data/intent-model`) that says what a customer wants and how upset they are. It runs inside the agent on a normal CPU, in about 4 ms per message, without any AI provider.

- **Starting point:** [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT), with its vocabulary cut to text in Latin letters.
- **What we trained:** two outputs at once, the five intents of `src/services/intent_prompt.py` and a tone (calm, unhappy, abusive). All layers were trained, on four CPU cores, in about 80 minutes.
- **Not for:** Urdu script (goes to the hosted model), other languages, or decisions about people.

## Data

59,123 public messages for training, 6,120 for choosing the best round and 5,429 for the test. Sources and licences: [THIRD_PARTY_LICENSES.md](../../../THIRD_PARTY_LICENSES.md).

| Used for | Dataset | How it was made |
| :--- | :--- | :--- |
| Intent | Bitext customer support (English) | Generated from templates, then edited |
| Intent | Hinglish retail, Hinglish support (Roman Hindi) | Synthetic |
| Intent | CLINC150 (English) | Written by people |
| Intent | About 2,500 of the English messages above in Roman Urdu | Rewritten by Gemini; labels carried over, not checked by a person |
| Tone | Pak Roman Urdu sentiment, RUHSOLD, Roman Urdu Toxic Corpus | Written by people, on social media and shopping sites |

There is no public Roman Urdu dataset with customer intents, which is why messages were rewritten by Gemini. `public_data.py` removes messages from training that look almost the same as a test message (3,200 of them).

## Results (24 December 2026)

Measured with `evaluate_public.py` on the exact file that is shipped.

| Intent, macro F1 | Messages | Our model | Keyword rules |
| :--- | :--- | :--- | :--- |
| All | 1,489 | **0.98** | 0.48 |
| English | 868 | 0.99 | 0.37 |
| Roman Hindi | 335 | 0.96 | 0.48 |
| Roman Urdu (rewritten by Gemini) | 286 | 0.95 | 0.53 |
| Only CLINC150, written by people | 269 | 0.98 | 0.57 |

On a random 150 of these messages, Gemini 3.5 Flash-Lite scored 0.84 without any training, and our model 0.99. Gemini needed about 1,000 ms per message. This is not a fair fight: our model learned how these datasets draw the line between intents, and Gemini did not.

| Tone, Roman Urdu written and labelled by people | Messages | Accuracy | Precision | Recall |
| :--- | :--- | :--- | :--- | :--- |
| Unhappy | 3,000 | 0.79 | 0.69 | 0.68 |
| Abusive | 798 | 0.88 | 0.88 | 0.86 |

Keyword rules find 5% of the unhappy and 2% of the abusive messages.

**One correction after looking at the test set.** After three rounds the model took 94 of 1,427 ordinary requests and polite complaints for abuse, which would have sent them to staff. The labels never said that a complaint is not abuse. With that corrected and one more round, it is 2 of 1,427. Because the fault was found on the test messages, that last figure is slightly optimistic.

## What these results do not show

- They are results on public messages that resemble the training data. Real customers of a business write differently, so expect lower scores.
- Most intent messages are synthetic or rewritten by an AI, not real chats.
- The report's test set (300 messages from consenting businesses, two annotators) has not been collected. `evaluate_intents.py` measures this model on it as soon as it exists.

## What the project report can say

| The report says or plans | Write instead |
| :--- | :--- |
| Messages were collected from consenting businesses | "The model was trained and tested on seven public datasets; part of the messages is synthetic or was rewritten in Roman Urdu with Gemini." |
| Two team members labelled the test set, with Cohen's kappa | "Labels are those of the published datasets, mapped to our five intents by a fixed table." Leave kappa out, unless the team labels its own messages |
| The trained model is Qwen2.5-0.5B with LoRA | "The model in use is a fine-tuned multilingual-e5-small, which answers in about 4 ms on a CPU. Fine-tuning Qwen2.5-0.5B is prepared but was not done." |
| Target figures marked † | The figures above, always with "on public test data" |

## Train it again

```bash
pip install -r requirements.txt -r training/requirements.txt
GEMINI_API_KEY=... python -m training.public_data training/public --translate
python -m training.train_encoder training/public --output training/output/encoder
cp training/output/encoder/{model.onnx,tokenizer.json} src/data/intent-model/
python -m training.evaluate_public training/public --hosted 150
```

Gemini words its translations differently each time, so a new run gives slightly different data and figures. The shipped file had three rounds with the old labels and a fourth (`--start best.pt --epochs 1 --learning-rate 2e-5`) with the corrected ones; the program now uses the corrected labels from the start.
