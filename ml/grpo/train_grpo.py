import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import torch
from datasets import Dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import GRPOConfig, GRPOTrainer

from ml.grpo.rewards import (
    classification_reward,
    entity_accuracy_reward,
    hallucination_and_injection_penalty,
    json_validity_reward,
    temporal_and_link_reward,
)
from ml.grpo.schema import build_prompt_messages


def load_grpo_dataset(jsonl_path: Path, tokenizer: Any) -> Dataset:
    records: List[Dict[str, Any]] = []
    for line in jsonl_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        messages = build_prompt_messages(row["received_at"], row["subject"], row["body"], few_shot=False)
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        records.append(
            {
                "prompt": prompt,
                "ground_truth": row["ground_truth"],
                "source_text": f"{row['subject']}\n{row['body']}",
            }
        )
    return Dataset.from_list(records)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train recruitment email extraction policy using TRL GRPOTrainer + LoRA (6GB VRAM friendly).")
    parser.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
    parser.add_argument("--train-file", default=str(Path(__file__).resolve().parent / "data" / "train.jsonl"))
    parser.add_argument("--output-dir", default=str(Path(__file__).resolve().parent / "checkpoints" / "grpo_lora"))
    parser.add_argument("--max-steps", type=int, default=40, help="Use --max-steps 2 for a quick smoke test.")
    parser.add_argument("--num-generations", type=int, default=4, help="Group size G for group-relative normalization.")
    parser.add_argument("--learning-rate", type=float, default=5e-6)
    parser.add_argument("--beta", type=float, default=0.04, help="KL penalty coefficient relative to reference model.")
    parser.add_argument("--use-4bit", action="store_true", help="Enable 4-bit QLoRA when bitsandbytes is installed.")
    args = parser.parse_args()

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    train_dataset = load_grpo_dataset(Path(args.train_file), tokenizer)

    model_kwargs: Dict[str, Any] = {
        "torch_dtype": torch.bfloat16 if torch.cuda.is_available() and torch.cuda.is_bf16_supported() else (torch.float16 if torch.cuda.is_available() else torch.float32),
    }
    if args.use_4bit:
        from transformers import BitsAndBytesConfig
        model_kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
        )

    model = AutoModelForCausalLM.from_pretrained(args.model, **model_kwargs)
    model.config.use_cache = False

    peft_config = LoraConfig(
        r=8,
        lora_alpha=16,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
    )

    grpo_args = GRPOConfig(
        output_dir=args.output_dir,
        learning_rate=args.learning_rate,
        per_device_train_batch_size=1,
        gradient_accumulation_steps=8,
        num_generations=args.num_generations,
        max_completion_length=220,
        max_steps=args.max_steps,
        beta=args.beta,
        scale_rewards=True,  # Group-relative reward normalization
        gradient_checkpointing=True,
        fp16=torch.cuda.is_available() and not torch.cuda.is_bf16_supported(),
        bf16=torch.cuda.is_available() and torch.cuda.is_bf16_supported(),
        logging_steps=1,
        save_steps=max(10, args.max_steps),
        report_to=[],
    )

    trainer = GRPOTrainer(
        model=model,
        processing_class=tokenizer,
        args=grpo_args,
        train_dataset=train_dataset,
        peft_config=peft_config,
        reward_funcs=[
            json_validity_reward,
            classification_reward,
            entity_accuracy_reward,
            temporal_and_link_reward,
            hallucination_and_injection_penalty,
        ],
    )

    train_result = trainer.train()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    trainer.save_model(str(out_dir))
    tokenizer.save_pretrained(str(out_dir))

    meta = {
        "status": "trained",
        "base_model": args.model,
        "max_steps": args.max_steps,
        "num_generations": args.num_generations,
        "kl_beta": args.beta,
        "metrics": getattr(train_result, "metrics", {}),
    }
    (out_dir / "training_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("GRPO training complete. Saved adapter checkpoint to:", out_dir)


if __name__ == "__main__":
    main()
