import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from ml.grpo.rewards import extract_json_object, score_prediction
from ml.grpo.schema import build_prompt_messages


def evaluate_checkpoint(test_path: Path, base_model: str, adapter_dir: Path | None, limit: int = 20) -> Dict[str, Any]:
    if adapter_dir is not None and not (adapter_dir / "adapter_config.json").exists():
        return {
            "status": "untrained",
            "message": f"No trained LoRA checkpoint found at {adapter_dir}. Run train_grpo.py first.",
        }

    rows = [json.loads(line) for line in test_path.read_text(encoding="utf-8").splitlines() if line.strip()][:limit]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32

    tokenizer = AutoTokenizer.from_pretrained(base_model)
    model = AutoModelForCausalLM.from_pretrained(base_model, torch_dtype=dtype)
    if adapter_dir is not None:
        model = PeftModel.from_pretrained(model, str(adapter_dir))
    model = model.to(device)
    model.eval()

    results: List[Dict[str, Any]] = []
    for row in rows:
        messages = build_prompt_messages(row["received_at"], row["subject"], row["body"], few_shot=False)
        prompt_text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(prompt_text, return_tensors="pt").to(device)
        with torch.no_grad():
            out_ids = model.generate(**inputs, max_new_tokens=220, do_sample=False)
        gen_text = tokenizer.decode(out_ids[0][inputs["input_ids"].shape[1] :], skip_special_tokens=True)
        pred = extract_json_object(gen_text)
        src = f"{row['subject']}\n{row['body']}"
        results.append(score_prediction(pred, row["ground_truth"], src))

    n = max(1, len(results))
    null_total = sum(r["null_total"] for r in results)
    return {
        "status": "evaluated",
        "checkpoint": str(adapter_dir) if adapter_dir else "base_model",
        "examples_evaluated": len(results),
        "valid_json_rate": round(sum(1 for r in results if r["valid_json"]) / n, 4),
        "category_accuracy": round(sum(1 for r in results if r["category_correct"]) / n, 4),
        "field_exact_accuracy": round(sum(r["exact_fields"] for r in results) / sum(r["total_fields"] for r in results), 4),
        "null_precision": round(sum(r["null_correct"] for r in results) / max(1, null_total), 4),
        "hallucination_count": sum(r["hallucinations"] for r in results),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate a GRPO-trained LoRA checkpoint against held-out test emails.")
    parser.add_argument("--base-model", default="Qwen/Qwen2.5-0.5B-Instruct")
    parser.add_argument("--adapter-dir", default=str(Path(__file__).resolve().parent / "checkpoints" / "grpo_lora"))
    parser.add_argument("--test-file", default=str(Path(__file__).resolve().parent / "data" / "test.jsonl"))
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    res = evaluate_checkpoint(Path(args.test_file), args.base_model, Path(args.adapter_dir), limit=args.limit)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
