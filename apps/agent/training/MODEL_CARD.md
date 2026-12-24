# Our own intent and tone model

A small text model (36 MB, `src/data/intent-model`) that says what a customer wants and how upset they are. It runs inside the agent on a normal CPU, in about 5 ms per message, without any AI provider.

- **Starting point:** [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT), with its vocabulary cut to text in Latin letters.
- **What we trained:** two outputs at once, the five intents of `src/services/intent_prompt.py` and a tone (calm, unhappy, abusive). All layers were trained, on four CPU cores, in about 100 minutes.
- **Not for:** Urdu script (goes to the hosted model), other languages, or decisions about people.

## Data

59,123 public messages for training, 6,120 for choosing the best round and 5,429 for the test, plus the everyday messages below. Sources and licences: [THIRD_PARTY_LICENSES.md](../../../THIRD_PARTY_LICENSES.md).

| Used for | Dataset | How it was made |
| :--- | :--- | :--- |
| Intent | Bitext customer support (English) | Generated from templates, then edited |
| Intent | Hinglish retail, Hinglish support (Roman Hindi) | Synthetic |
| Intent | CLINC150 (English) | Written by people |
| Intent | About 2,500 of the English messages above in Roman Urdu | Rewritten by Gemini; labels carried over, not checked by a person |
| Intent | 2,779 everyday messages to 24 kinds of business (`everyday_data.py`) | Invented by Gemini, not checked by a person |
| Tone | Pak Roman Urdu sentiment, RUHSOLD, Roman Urdu Toxic Corpus | Written by people, on social media and shopping sites |

There is no public Roman Urdu dataset with customer intents, which is why messages were rewritten by Gemini. `public_data.py` removes messages from training that look almost the same as a test message (3,200 of them).

## Results (24 December 2026)

Measured with `evaluate_public.py` on the exact file that is shipped. Macro F1 counts all five intents the same; 1.00 is perfect.

| Intent, macro F1 | Messages | Our model | Gemini 3.5 Flash-Lite, no training | Keyword rules |
| :--- | :--- | :--- | :--- | :--- |
| **Everyday shop messages** (`everyday_cases.json`) | 95 | **0.90** | 0.95 | 0.58 |
| Public test set | 1,489 | **0.99** | not asked | 0.48 |
| A random part of it | 150 | 0.97 | 0.84 | |

The first line is the one to expect in real use. The public test messages look like the training messages, so 0.99 mostly shows that the model learned that data; Gemini scores lower there because it does not know how these datasets draw the line between intents.

| Public test set by kind, macro F1 | Messages | Our model | Keyword rules |
| :--- | :--- | :--- | :--- |
| English | 868 | 0.99 | 0.37 |
| Roman Hindi | 335 | 0.95 | 0.48 |
| Roman Urdu (rewritten by Gemini) | 286 | 0.96 | 0.53 |
| Only CLINC150, written by people | 269 | 0.98 | 0.57 |

| Tone, Roman Urdu written and labelled by people | Messages | Accuracy | Precision | Recall |
| :--- | :--- | :--- | :--- | :--- |
| Unhappy | 3,000 | 0.78 | 0.68 | 0.71 |
| Abusive | 798 | 0.87 | 0.86 | 0.85 |

Keyword rules find 5% of the unhappy and 2% of the abusive messages. Our model needs about 5 ms for a message, Gemini about 1,000 ms.

**Two corrections after looking at test messages.** (1) The first version took 94 of 1,427 ordinary requests and polite complaints for abuse, because no label said that a complaint is not abuse; now it is 2. (2) It scored only 0.74 on the everyday messages, because the public data hardly has questions about opening hours or location. We then trained on 2,779 more messages that Gemini invented for 24 kinds of business; Gemini never saw the test, and look-alikes were removed. Both faults were found on the test messages, so these two figures are slightly optimistic.

## What these results do not show

- They are results on public messages that resemble the training data. Real customers of a business write differently, so expect lower scores.
- The 95 everyday messages were invented by one author, not sent by customers. They are few, so the figure can easily be off by 0.06 or so.
- It still mixes up some short questions, such as "cash on delivery hai?" (taken for a question about an order).
- Most intent messages are synthetic or rewritten by an AI, not real chats.
- The report's test set (300 messages from consenting businesses, two annotators) has not been collected. `evaluate_intents.py` measures this model on it as soon as it exists.

## What the project report can say

| The report says or plans | Write instead |
| :--- | :--- |
| Messages were collected from consenting businesses | "The model was trained on seven public datasets and on messages written with Gemini. It was tested on public test data and on 95 everyday messages that we wrote ourselves." |
| Two team members labelled the test set, with Cohen's kappa | "Labels are those of the published datasets, mapped to our five intents by a fixed table." Leave kappa out, unless the team labels its own messages |
| The trained model is Qwen2.5-0.5B with LoRA | "The model in use is a fine-tuned multilingual-e5-small, which answers in about 5 ms on a CPU. Fine-tuning Qwen2.5-0.5B is prepared but was not done." |
| Target figures marked † | The figures above, always with the data they were measured on |

## Train it again

```bash
pip install -r requirements.txt -r training/requirements.txt
GEMINI_API_KEY=... python -m training.public_data training/public --translate
GEMINI_API_KEY=... python -m training.everyday_data training/public
python -m training.train_encoder training/public --output training/output/encoder
cp training/output/encoder/{model.onnx,tokenizer.json} src/data/intent-model/
python -m training.evaluate_public training/public --hosted 150
```

Gemini words its messages differently each time, so a new run gives slightly different data and figures. The shipped file was trained in steps, as the faults were found: three rounds with the old labels, one with the corrected labels (`--start best.pt --epochs 1 --learning-rate 2e-5`) and two with the everyday messages (`--epochs 2 --learning-rate 3e-5 --tone-share 0.25`). The commands above do it all at once; that has not been tried, so compare the results before you replace the file.
