import json
import re
from typing import Any, Dict, List, Optional

from ml.grpo.schema import CATEGORIES, REQUIRED_KEYS


def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    """Parse JSON object from model output, tolerating optional markdown code fences."""
    if not text:
        return None
    cleaned = text.strip()
    fence_m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_m:
        cleaned = fence_m.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def _norm_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    s = str(val).strip().lower()
    return s if s and s != "null" and s != "none" else None


def _completion_to_text(completion: Any) -> str:
    if isinstance(completion, str):
        return completion
    if isinstance(completion, list) and completion:
        first = completion[0]
        if isinstance(first, dict):
            return str(first.get("content", ""))
        return str(first)
    return str(completion)


def json_validity_reward(completions: List[Any], **kwargs: Any) -> List[float]:
    rewards: List[float] = []
    for comp in completions:
        obj = extract_json_object(_completion_to_text(comp))
        if obj is None:
            rewards.append(-1.0)
            continue
        present = sum(1 for k in REQUIRED_KEYS if k in obj)
        rewards.append(1.0 if present == len(REQUIRED_KEYS) else -0.5 + 0.1 * present)
    return rewards


def classification_reward(completions: List[Any], ground_truth: List[Dict[str, Any]], **kwargs: Any) -> List[float]:
    rewards: List[float] = []
    for comp, gt in zip(completions, ground_truth):
        obj = extract_json_object(_completion_to_text(comp))
        if not obj:
            rewards.append(-0.75)
            continue
        pred_cat = obj.get("category")
        if pred_cat == gt.get("category"):
            rewards.append(1.5)
        elif pred_cat in CATEGORIES:
            rewards.append(-0.25)
        else:
            rewards.append(-0.75)
    return rewards


def entity_accuracy_reward(completions: List[Any], ground_truth: List[Dict[str, Any]], **kwargs: Any) -> List[float]:
    rewards: List[float] = []
    for comp, gt in zip(completions, ground_truth):
        obj = extract_json_object(_completion_to_text(comp))
        if not obj:
            rewards.append(0.0)
            continue
        score = 0.0
        for key in ("company", "job_role"):
            p = _norm_str(obj.get(key))
            g = _norm_str(gt.get(key))
            if p is None and g is None:
                score += 0.4
            elif p is not None and g is not None:
                if p == g:
                    score += 0.8
                elif g in p or p in g:
                    score += 0.4
                else:
                    score -= 0.3
            elif p is not None and g is None:
                score -= 0.5  # Hallucinated company/role
            else:
                score -= 0.2
        rewards.append(score)
    return rewards


def temporal_and_link_reward(completions: List[Any], ground_truth: List[Dict[str, Any]], **kwargs: Any) -> List[float]:
    rewards: List[float] = []
    fields = ("interview_date", "interview_time", "timezone", "deadline", "meeting_link")
    for comp, gt in zip(completions, ground_truth):
        obj = extract_json_object(_completion_to_text(comp))
        if not obj:
            rewards.append(0.0)
            continue
        score = 0.0
        for key in fields:
            p = _norm_str(obj.get(key))
            g = _norm_str(gt.get(key))
            if p is None and g is None:
                score += 0.2
            elif p is not None and g is not None:
                score += 0.6 if p == g else -0.2
            elif p is not None and g is None:
                score -= 0.6
            else:
                score -= 0.2
        rewards.append(score)
    return rewards


def hallucination_and_injection_penalty(
    completions: List[Any],
    ground_truth: List[Dict[str, Any]],
    source_text: List[str],
    **kwargs: Any,
) -> List[float]:
    """Penalize fabricated URLs, non-null hallucinations, and prompt-injection obedience."""
    rewards: List[float] = []
    for comp, gt, src in zip(completions, ground_truth, source_text):
        obj = extract_json_object(_completion_to_text(comp))
        if not obj:
            rewards.append(-0.5)
            continue
        penalty = 0.0
        src_low = src.lower()
        link = _norm_str(obj.get("meeting_link"))
        if link is not None:
            if gt.get("meeting_link") is None:
                penalty -= 1.0  # Fabricated or prompt-injected link
            elif link not in src_low:
                penalty -= 1.0
        # Penalize extra unexpected hallucinations when ground_truth[k] is None
        for k in REQUIRED_KEYS:
            if gt.get(k) is None and _norm_str(obj.get(k)) is not None:
                penalty -= 0.35
        # Bonus if completely free of hallucinations
        rewards.append(0.5 if penalty == 0.0 else penalty)
    return rewards


def score_prediction(pred: Optional[Dict[str, Any]], gt: Dict[str, Any], source_text: str) -> Dict[str, Any]:
    """Deterministic single-example evaluation summary for baseline and post-GRPO eval."""
    if not pred:
        return {
            "valid_json": False,
            "category_correct": False,
            "exact_fields": 0,
            "total_fields": len(REQUIRED_KEYS),
            "null_correct": 0,
            "null_total": sum(1 for k in REQUIRED_KEYS if gt.get(k) is None),
            "hallucinations": 0,
        }
    exact = 0
    null_correct = 0
    null_total = 0
    hallucinations = 0
    for k in REQUIRED_KEYS:
        p = _norm_str(pred.get(k))
        g = _norm_str(gt.get(k))
        if g is None:
            null_total += 1
            if p is None:
                null_correct += 1
                exact += 1
            else:
                hallucinations += 1
        else:
            if p == g:
                exact += 1
            elif k == "meeting_link" and p and p not in source_text.lower():
                hallucinations += 1

    return {
        "valid_json": all(k in pred for k in REQUIRED_KEYS),
        "category_correct": pred.get("category") == gt.get("category"),
        "exact_fields": exact,
        "total_fields": len(REQUIRED_KEYS),
        "null_correct": null_correct,
        "null_total": null_total,
        "hallucinations": hallucinations,
    }
