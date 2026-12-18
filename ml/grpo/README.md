# CareerPilot AI — GRPO Recruitment Email Extraction Research Module

This standalone research module (`ml/grpo/`) implements **Group Relative Policy Optimization (GRPO)** using Hugging Face `transformers`, `trl.GRPOTrainer`, and `peft` (LoRA/QLoRA) to improve structured recruitment email classification and JSON extraction.

> **Note:** The main CareerPilot AI web application runs independently using the configured Gemini LLM and does **not** require GRPO training to operate.

## Status
- **Checkpoint Status:** **Untrained** in repository (no fabricated training logs or checkpoints).
- **Dataset:** Synthetic, anonymized recruitment email splits (`ml/grpo/data/train.jsonl`, `val.jsonl`, `test.jsonl`) generated deterministically by `data_generator.py`, including relative date resolution, missing `null` fields, and prompt-injection defense cases.

## Deterministic Reward Functions (`rewards.py`)
1. `json_validity_reward`: Validates strict JSON object structure and presence of all 9 required keys.
2. `classification_reward`: Scores exact 8-class recruitment category match.
3. `entity_accuracy_reward`: Scores `company` and `job_role` accuracy and penalizes hallucinated entities when ground truth is `null`.
4. `temporal_and_link_reward`: Scores `interview_date`, `interview_time`, `timezone`, `deadline`, and `meeting_link`.
5. `hallucination_and_injection_penalty`: Penalizes fabricated URLs, non-null values for absent fields, and obedience to `<untrusted_email>` prompt injections.

## 6 GB VRAM Configuration
- Default base model: `Qwen/Qwen2.5-0.5B-Instruct` (fits comfortably in 6 GB VRAM with LoRA `r=8`, `per_device_train_batch_size=1`, `gradient_accumulation_steps=8`, `num_generations=4`, `max_completion_length=220`, `gradient_checkpointing=True`, `scale_rewards=True` group-relative normalization, and `beta=0.04` KL penalty).
- On Linux or WSL2 with `bitsandbytes`, pass `--use-4bit` to train larger models (`Qwen/Qwen2.5-1.5B-Instruct`) via QLoRA.

## Reproducible Commands (Windows PowerShell from project root)

1. **Generate / regenerate synthetic dataset:**
   ```powershell
   .\backend\.venv\Scripts\python.exe -m ml.grpo.data_generator
   ```

2. **Run Zero-shot & Few-shot Baselines:**
   ```powershell
   .\backend\.venv\Scripts\python.exe -m ml.grpo.baselines --model Qwen/Qwen2.5-0.5B-Instruct
   ```

3. **Smoke-test GRPO training (2 steps):**
   ```powershell
   .\backend\.venv\Scripts\python.exe -m ml.grpo.train_grpo --max-steps 2 --num-generations 2
   ```

4. **Full GRPO training:**
   ```powershell
   .\backend\.venv\Scripts\python.exe -m ml.grpo.train_grpo --max-steps 40 --num-generations 4
   ```

5. **Evaluate trained LoRA checkpoint:**
   ```powershell
   .\backend\.venv\Scripts\python.exe -m ml.grpo.evaluate
   ```

6. **Export merged checkpoint (optional):**
   ```python
   from peft import PeftModel
   from transformers import AutoModelForCausalLM, AutoTokenizer

   base = AutoModelForCausalLM.from_pretrained("Qwen/Qwen2.5-0.5B-Instruct")
   merged = PeftModel.from_pretrained(base, "ml/grpo/checkpoints/grpo_lora").merge_and_unload()
   merged.save_pretrained("ml/grpo/checkpoints/merged")
   AutoTokenizer.from_pretrained("ml/grpo/checkpoints/grpo_lora").save_pretrained("ml/grpo/checkpoints/merged")
   ```
