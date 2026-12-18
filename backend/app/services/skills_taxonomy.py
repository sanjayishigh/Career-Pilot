import re
from typing import Dict, List, Optional, Tuple

# Canonical Technical Skill Taxonomy: (canonical_name, category, regex_aliases)
SKILL_DEFINITIONS: List[Tuple[str, str, List[str]]] = [
    # Frontend
    ("TypeScript", "Frontend", [r"typescript", r"\bts\b"]),
    ("JavaScript", "Frontend", [r"javascript", r"\becmascript\b", r"\bes6\b"]),
    ("React", "Frontend", [r"react\.?js", r"\breact\b"]),
    ("Next.js", "Frontend", [r"next\.?js", r"\bnextjs\b"]),
    ("Vue.js", "Frontend", [r"vue\.?js", r"\bvuejs\b"]),
    ("Angular", "Frontend", [r"\bangular\b"]),
    ("Tailwind CSS", "Frontend", [r"tailwind\s*css", r"\btailwind\b"]),
    ("HTML5 / CSS3", "Frontend", [r"\bhtml5?\b", r"\bcss3?\b"]),
    ("Redux", "Frontend", [r"\bredux\b", r"zustand"]),
    ("GraphQL", "Frontend", [r"\bgraphql\b"]),
    ("Design Systems", "Frontend", [r"design\s+systems?", r"radix\s*ui", r"shadcn"]),

    # Backend
    ("Python", "Backend", [r"\bpython\b"]),
    ("FastAPI", "Backend", [r"\bfastapi\b"]),
    ("Django", "Backend", [r"\bdjango\b"]),
    ("Flask", "Backend", [r"\bflask\b"]),
    ("Node.js", "Backend", [r"node\.?js", r"\bnodejs\b"]),
    ("Express.js", "Backend", [r"express\.?js", r"\bexpress\b"]),
    ("Java", "Backend", [r"\bjava\b(?!script)"]),
    ("Spring Boot", "Backend", [r"spring\s*boot", r"spring\s+framework"]),
    ("Go", "Backend", [r"\bgolang\b", r"\bgo\s+(?:lang|services?|backend)\b"]),
    ("Rust", "Backend", [r"\brust\b"]),
    ("C++", "Backend", [r"c\+\+"]),
    ("C#", "Backend", [r"c#", r"\.net\b", r"asp\.net"]),
    ("REST APIs", "Backend", [r"\brest\s*apis?\b", r"\brestful\b"]),
    ("Microservices", "Backend", [r"micro-?services?"]),
    ("Kafka", "Backend", [r"\bkafka\b"]),

    # Databases
    ("PostgreSQL", "Databases", [r"postgres(?:ql)?", r"\bpsql\b"]),
    ("MySQL", "Databases", [r"\bmysql\b"]),
    ("MongoDB", "Databases", [r"\bmongodb\b", r"\bmongo\b"]),
    ("Redis", "Databases", [r"\bredis\b"]),
    ("SQL", "Databases", [r"\bsql\b"]),
    ("Supabase", "Databases", [r"\bsupabase\b"]),
    ("pgvector", "Databases", [r"\bpgvector\b"]),

    # Data & AI
    ("PyTorch", "Data & AI", [r"\bpytorch\b"]),
    ("TensorFlow", "Data & AI", [r"\btensorflow\b"]),
    ("Scikit-learn", "Data & AI", [r"scikit-?learn", r"\bsklearn\b"]),
    ("Hugging Face", "Data & AI", [r"hugging\s*face", r"\btransformers\b"]),
    ("spaCy", "Data & AI", [r"\bspacy\b"]),
    ("Pandas", "Data & AI", [r"\bpandas\b"]),
    ("NumPy", "Data & AI", [r"\bnumpy\b"]),
    ("LangChain", "Data & AI", [r"\blangchain\b"]),
    ("LLMs / GenAI", "Data & AI", [r"\bllms?\b", r"large\s+language\s+models?", r"generative\s+ai", r"\brag\b"]),
    ("Machine Learning", "Data & AI", [r"machine\s+learning", r"deep\s+learning", r"\bnlp\b"]),
    ("Spark", "Data & AI", [r"\bpyspark\b", r"apache\s+spark"]),

    # Cloud & DevOps
    ("AWS", "Cloud & DevOps", [r"\baws\b", r"amazon\s+web\s+services", r"\bec2\b", r"\bs3\b", r"aws\s+lambda"]),
    ("GCP", "Cloud & DevOps", [r"\bgcp\b", r"google\s+cloud"]),
    ("Azure", "Cloud & DevOps", [r"\bazure\b"]),
    ("Docker", "Cloud & DevOps", [r"\bdocker\b"]),
    ("Kubernetes", "Cloud & DevOps", [r"\bkubernetes\b", r"\bk8s\b"]),
    ("Terraform", "Cloud & DevOps", [r"\bterraform\b"]),
    ("CI/CD", "Cloud & DevOps", [r"ci\s*/\s*cd", r"github\s+actions", r"jenkins"]),
    ("Linux", "Cloud & DevOps", [r"\blinux\b"]),
    ("Git", "Cloud & DevOps", [r"\bgit\b", r"\bgithub\b"]),

    # Testing
    ("Pytest", "Testing", [r"\bpytest\b"]),
    ("Playwright", "Testing", [r"\bplaywright\b"]),
    ("Vitest / Jest", "Testing", [r"\bvitest\b", r"\bjest\b"]),
    ("Cypress", "Testing", [r"\bcypress\b"]),
    ("Unit / E2E Testing", "Testing", [r"unit\s+testing", r"integration\s+testing", r"e2e\s+testing", r"automated\s+testing"]),
]

COMPILED_SKILL_PATTERNS: List[Tuple[str, str, List[re.Pattern[str]]]] = [
    (name, cat, [re.compile(pat, re.IGNORECASE) for pat in pats])
    for name, cat, pats in SKILL_DEFINITIONS
]

SOFT_SKILL_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("Cross-functional Collaboration", re.compile(r"cross-?functional|stakeholders?", re.I)),
    ("Technical Writing & Documentation", re.compile(r"technical\s+writing|documentation|rfc|design\s+doc", re.I)),
    ("Mentorship", re.compile(r"mentor(?:ed|ing)?|code\s+reviews?|onboarding", re.I)),
    ("End-to-End Ownership", re.compile(r"end[- ]to[- ]end|ownership|owned", re.I)),
    ("Leadership", re.compile(r"\bled\b|\blead\b|spearheaded|architected", re.I)),
    ("Agile / Scrum", re.compile(r"\bagile\b|\bscrum\b|sprint", re.I)),
    ("Problem Solving", re.compile(r"problem[- ]solving|root[- ]cause|debugging", re.I)),
]


def extract_technical_skills(text: str) -> List[Dict[str, object]]:
    """Extract canonical technical skills with category and evidence-based proficiency estimate."""
    if not text:
        return []
    found: List[Dict[str, object]] = []
    for name, category, patterns in COMPILED_SKILL_PATTERNS:
        mentions = 0
        for pat in patterns:
            mentions += len(pat.findall(text))
        if mentions > 0:
            # Heuristic confidence level (45-96) based on mention frequency across sections
            level = min(96, 48 + mentions * 12)
            found.append({"name": name, "category": category, "mentions": mentions, "level": level})
    found.sort(key=lambda x: (-int(x["level"]), str(x["name"])))
    return found


def extract_skill_names(text: str) -> List[str]:
    return [str(s["name"]) for s in extract_technical_skills(text)]


def extract_soft_skills(text: str) -> List[str]:
    return [label for label, pat in SOFT_SKILL_PATTERNS if pat.search(text or "")]


def compute_skill_coverage(skills: List[Dict[str, object]]) -> List[Dict[str, object]]:
    """Compute radar coverage across core engineering domains."""
    buckets: Dict[str, List[int]] = {
        "Frontend": [],
        "Backend": [],
        "Databases": [],
        "Data & AI": [],
        "Cloud & DevOps": [],
        "Testing": [],
    }
    for s in skills:
        cat = str(s.get("category", ""))
        if cat in buckets:
            buckets[cat].append(int(s.get("level", 60)))

    coverage = []
    for area, levels in buckets.items():
        if not levels:
            score = 0
        else:
            avg = sum(levels) / len(levels)
            breadth_bonus = min(20, len(levels) * 5)
            score = min(100, round(avg * 0.8 + breadth_bonus))
        coverage.append({"area": area, "score": score})
    return coverage


def extract_experience_years_from_text(text: str) -> Optional[float]:
    """Extract required or stated years of experience from job or resume text."""
    if not text:
        return None
    matches = re.findall(
        r"(\d{1,2}(?:\.\d)?)\s*(?:\+|plus)?\s*(?:-|to|–)?\s*(\d{1,2}(?:\.\d)?)?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:relevant\s+|software\s+|industry\s+|professional\s+)?experience",
        text,
        re.IGNORECASE,
    )
    if not matches:
        matches = re.findall(r"(\d{1,2})\s*\+\s*(?:years?|yrs?)", text, re.IGNORECASE)
        if matches:
            vals = [float(m) for m in matches if float(m) <= 20]
            return min(vals) if vals else None
        return None
    candidates: List[float] = []
    for m in matches:
        lo = float(m[0]) if isinstance(m, tuple) else float(m)
        if lo <= 20:
            candidates.append(lo)
    return min(candidates) if candidates else None
