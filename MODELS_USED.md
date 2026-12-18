# AI & ML Models Used — Instantiation & Code Snippets

This document lists every AI/ML model used in **CareerPilot AI**, along with the exact files, line numbers, and verbatim code snippets where each model is configured, instantiated, and invoked.

| # | Model / Package | Provider / Framework | Instantiation File | Status |
|---|---|---|---|---|
| 1 | `BAAI/bge-small-en-v1.5` | Hugging Face / `sentence-transformers` | `backend/app/services/embeddings.py` (`L15-L27`) | Active (384-d local CPU/GPU) |
| 2 | `en_core_web_sm` | `spaCy` | `backend/app/services/resume_intelligence.py` (`L25-L30`) | Active (local NER pipeline) |
| 3 | `gemini-3.5-flash-lite` | Google Gemini REST API (`httpx`) | `backend/app/services/llm_client.py` (`L12-L60`) | Active when `GEMINI_API_KEY` is set |
| 4 | `Qwen/Qwen2.5-0.5B-Instruct` + LoRA | `transformers` + `peft` + `trl` (`GRPOTrainer`) | `ml/grpo/train_grpo.py` (`L52-L115`) | Standalone Research (**Untrained**) |

---

## 1. `BAAI/bge-small-en-v1.5` — Dense Semantic Embeddings (384-dim)

**Role:** Converts resumes and job descriptions into L2-normalized 384-dimensional vectors for cosine similarity and hybrid job ranking (`0.55` semantic weight).

### Configuration (`backend/app/core/config.py`, line 54)
```python
    # Embeddings
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
```

### Model Instantiation (`backend/app/services/embeddings.py`, lines 11–27)
```python
_MODEL_LOCK = threading.Lock()
_MODEL: SentenceTransformer | None = None


def get_embedding_model() -> SentenceTransformer:
    """Lazy-load BAAI/bge-small-en-v1.5 exactly once per worker."""
    global _MODEL
    if _MODEL is None:
        with _MODEL_LOCK:
            if _MODEL is None:
                device = "cuda" if torch.cuda.is_available() else "cpu"
                logger.info("Loading embedding model %s on %s", settings.EMBEDDING_MODEL, device)
                try:
                    _MODEL = SentenceTransformer(settings.EMBEDDING_MODEL, device=device, local_files_only=True)
                except Exception:
                    _MODEL = SentenceTransformer(settings.EMBEDDING_MODEL, device=device)
    return _MODEL
```

### Inference & Cosine Similarity (`backend/app/services/embeddings.py`, lines 78–110)
```python
    all_vecs = model.encode(
        all_chunks,
        batch_size=32,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
...
def cosine_similarity(vec_a: List[float] | None, vec_b: List[float] | None) -> float:
    """Compute cosine similarity clamped to [0.0, 1.0]."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    sim = float(np.dot(a, b) / (na * nb))
    return max(0.0, min(1.0, sim))
```

---

## 2. `en_core_web_sm` (`spaCy`) — Named Entity Recognition & Document Parsing

**Role:** Identifies `PERSON` named entities in uploaded PDF/DOCX resumes (with safe fallback to `spacy.blank("en")` if the model package is unavailable), paired with `pdfminer.six` column-aware layout extraction.

### Model Instantiation (`backend/app/services/resume_intelligence.py`, lines 25–29)
```python
# Load spaCy model once with safe fallback to blank English pipeline
try:
    _NLP = spacy.load("en_core_web_sm")
except Exception:
    _NLP = spacy.blank("en")
```

### Entity Extraction Call Site (`backend/app/services/resume_intelligence.py`, lines 220–231)
```python
    doc = _NLP("\n".join(top_lines[:4]))
    for ent in doc.ents:
        cand = ent.text.strip()
        if "\n" in cand or "," in cand:
            continue
        ent_low = cand.lower()
        if ent.label_ == "PERSON" and 2 <= len(cand.split()) <= 4:
            if ent_low in section_words or any(w in section_words for w in ent_low.split()):
                continue
            if extract_skill_names(cand):
                continue
            return cand
```

---

## 3. `gemini-3.5-flash-lite` (Google Gemini REST API) — Structured Extraction & Prep LLM

**Role:** Performs schema-constrained JSON classification/extraction for recruitment emails, generates outreach email drafts, and builds contextual interview prep Q&A (kept strictly server-side; returns HTTP `503` if `GEMINI_API_KEY` is missing).

### Configuration (`backend/app/core/config.py`, lines 49–51)
```python
    # LLM (server-side only)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
```

### API Request & Schema Enforcement (`backend/app/services/llm_client.py`, lines 12–45)
```python
async def generate_structured_json(
    system_prompt: str,
    user_prompt: str,
    response_schema: Dict[str, Any],
    temperature: float = 0.1,
) -> Dict[str, Any]:
    """Call Google Gemini API with strict JSON schema output and retry/timeout safety."""
    if not settings.is_gemini_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GEMINI_API_KEY is not configured in backend/.env. Configure it server-side to enable AI extraction and generation.",
        )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "responseMimeType": "application/json",
            "responseSchema": response_schema,
        },
    }
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": settings.GEMINI_API_KEY,
    }
```

**Called by:**
- `backend/app/services/email_intelligence.py` (`analyze_and_store_email` → `temperature=0.1`, `EMAIL_EXTRACTION_SCHEMA`)
- `backend/app/services/interview_prep.py` (`generate_interview_prep_session` → `temperature=0.35`, `PREP_SCHEMA`)
- `backend/app/services/outreach.py` (`generate_outreach_draft_service` → `temperature=0.4`, `OUTREACH_SCHEMA`)

---

## 4. `Qwen/Qwen2.5-0.5B-Instruct` + `PEFT LoRA` + `TRL GRPOTrainer` (GRPO Research Module)

**Role:** Standalone offline reinforcement learning pipeline (`ml/grpo/`) designed for constrained 6 GB VRAM GPUs to optimize structured recruitment email JSON extraction without an external critic model. *(Status: Untrained — decoupled from app runtime.)*

### Model, LoRA Adapter & GRPOTrainer Instantiation (`ml/grpo/train_grpo.py`, lines 42–115)
```python
    parser.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
...
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
...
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
```

### Zero-Shot / Few-Shot Baseline & Checkpoint Evaluation Loaders
- **`ml/grpo/baselines.py` (`L23-L25`):**
```python
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype=dtype).to(device)
    model.eval()
```
- **`ml/grpo/evaluate.py` (`L25-L30`):**
```python
    tokenizer = AutoTokenizer.from_pretrained(base_model)
    model = AutoModelForCausalLM.from_pretrained(base_model, torch_dtype=dtype)
    if adapter_dir is not None:
        model = PeftModel.from_pretrained(model, str(adapter_dir))
    model = model.to(device)
    model.eval()
```
