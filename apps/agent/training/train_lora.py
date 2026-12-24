"""Fine-tunes Qwen2.5-0.5B-Instruct with LoRA on the team's labelled messages.

    pip install -r requirements.txt -r training/requirements.txt
    python -m training.train_lora training/data --output training/output

Needs a GPU (a free notebook is enough). The test set is never read into the
training: it is only checked for messages that also occur in the training data.
"""
import argparse
from pathlib import Path

from src.services import intent_prompt
from training.dataset import load

BASE_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"


def encode(tokenizer, row, max_length: int = 1024):
    """The prompt used in production plus the right answer; only the answer is learned."""
    prompt = tokenizer.apply_chat_template(intent_prompt.messages(row["text"]), tokenize=False, add_generation_prompt=True)
    prompt_ids = tokenizer(prompt, add_special_tokens=False)["input_ids"]
    answer_ids = tokenizer(intent_prompt.answer(row["intent"], row["frustration"]) + tokenizer.eos_token, add_special_tokens=False)["input_ids"]
    if len(prompt_ids) + len(answer_ids) > max_length:
        return None
    ids = prompt_ids + answer_ids
    return {"input_ids": ids, "attention_mask": [1] * len(ids), "labels": [-100] * len(prompt_ids) + answer_ids}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path, default=Path("training/output"))
    parser.add_argument("--base-model", default=BASE_MODEL)
    parser.add_argument("--epochs", type=float, default=5)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    splits = load(args.folder)

    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer, DataCollatorForSeq2Seq, Trainer, TrainingArguments, set_seed

    set_seed(args.seed)
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    encoded = {}
    for split in ("train", "validation"):
        encoded[split] = [example for row in splits[split] if (example := encode(tokenizer, row))]
        skipped = len(splits[split]) - len(encoded[split])
        if skipped:
            print(f"{split}: left out {skipped} messages that are too long")

    model = get_peft_model(AutoModelForCausalLM.from_pretrained(args.base_model), LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
    ))
    model.print_trainable_parameters()

    trainer = Trainer(
        model=model,
        args=TrainingArguments(
            output_dir=str(args.output / "checkpoints"), num_train_epochs=args.epochs, learning_rate=args.learning_rate,
            per_device_train_batch_size=args.batch_size, per_device_eval_batch_size=args.batch_size, weight_decay=0.01,
            # Validation picks the best epoch, so extra epochs cannot overfit the final model.
            eval_strategy="epoch", save_strategy="epoch", load_best_model_at_end=True, save_total_limit=1,
            fp16=torch.cuda.is_available(), logging_steps=10, report_to="none", seed=args.seed,
        ),
        train_dataset=encoded["train"], eval_dataset=encoded["validation"],
        data_collator=DataCollatorForSeq2Seq(tokenizer, label_pad_token_id=-100), processing_class=tokenizer,
    )
    trainer.train()

    merged = args.output / "merged"
    trainer.model.merge_and_unload().save_pretrained(merged, safe_serialization=True)
    tokenizer.save_pretrained(merged)
    print(f"Saved the merged model in {merged}. README.md shows how to serve and measure it.")


if __name__ == "__main__":
    main()
