import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from ml.grpo.rewards import extract_json_object, score_prediction
from ml.grpo.schema import build_prompt_messages


def evaluate_hf_baseline(
    test_path: Path,
    model_name: str,
    few_shot: bool,
    limit: int = 20,
) -> Dict[str, Any]:
    rows = [json.loads(line) for line in test_path.read_text(encoding="utf-8").splitlines() if line.strip()][:limit]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32

    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype=dtype).to(device)
    model.eval()

    results: List[Dict[str, Any]] = []
    for row in rows:
        messages = build_prompt_messages(row["received_at"], row["subject"], row["body"], few_shot=few_shot)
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
        "mode": "few_shot" if few_shot else "zero_shot",
        "model": model_name,
        "device": device,
        "examples_evaluated": len(results),
        "valid_json_rate": round(sum(1 for r in results if r["valid_json"]) / n, 4),
        "category_accuracy": round(sum(1 for r in results if r["category_correct"]) / n, 4),
        "field_exact_accuracy": round(sum(r["exact_fields"] for r in results) / sum(r["total_fields"] for r in results), 4),
        "null_precision": round(sum(r["null_correct"] for r in results) / max(1, null_total), 4),
        "hallucination_count": sum(r["hallucinations"] for r in results),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run zero-shot and few-shot baseline evaluation on synthetic test split.")
    parser.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
    parser.add_argument("--test-file", default=str(Path(__file__).resolve().parent / "data" / "test.jsonl"))
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--out", default=str(Path(__file__).resolve().parent / "baseline_metrics.json"))
    args = parser.parse_args()

    test_path = Path(args.test_file)
    zero = evaluate_hf_baseline(test_path, args.model, few_shot=False, limit=args.limit)
    few = evaluate_hf_baseline(test_path, args.model, few_shot=True, limit=args.limit)
    report = {"zero_shot": zero, "few_shot": few}
    Path(args.out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
