import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.core.config import settings


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _today_iso() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _jloads(val: Any, default: Any) -> Any:
    if val is None:
        return default
    if isinstance(val, (dict, list)):
        return val
    try:
        return json.loads(val)
    except Exception:
        return default


class SQLiteRepository:
    """Parameterized local SQLite repository mirroring the Supabase schema for offline dev & pytest."""

    def __init__(self, db_path: Optional[str] = None, upload_dir: Optional[str] = None) -> None:
        self.db_path = Path(db_path or settings.SQLITE_DB_PATH)
        self.upload_dir = Path(upload_dir or settings.LOCAL_UPLOAD_DIR)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        cur = self.conn.cursor()
        cur.executescript(
            """
            PRAGMA foreign_keys = ON;

            CREATE TABLE IF NOT EXISTS profiles (
              id TEXT PRIMARY KEY,
              full_name TEXT NOT NULL,
              first_name TEXT NOT NULL,
              email TEXT NOT NULL UNIQUE,
              title TEXT DEFAULT 'Software Engineer' NOT NULL,
              phone TEXT,
              city TEXT DEFAULT 'Bengaluru' NOT NULL,
              state TEXT DEFAULT 'Karnataka' NOT NULL,
              country_code TEXT DEFAULT 'IN' NOT NULL,
              initials TEXT DEFAULT 'CP' NOT NULL,
              plan TEXT DEFAULT 'Free' NOT NULL,
              preferred_currency TEXT DEFAULT 'INR' NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_settings (
              user_id TEXT PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
              preferred_titles TEXT DEFAULT '["Software Engineer","Full-stack Engineer"]' NOT NULL,
              preferred_locations TEXT DEFAULT '["Bengaluru","Hyderabad","Pune","Remote"]' NOT NULL,
              work_modes TEXT DEFAULT '["Remote","Hybrid"]' NOT NULL,
              min_salary INTEGER DEFAULT 1200000 NOT NULL,
              salary_currency TEXT DEFAULT 'INR' NOT NULL,
              email_digest TEXT DEFAULT 'Daily' NOT NULL,
              notifications TEXT DEFAULT '{"recruiterReplies":true,"interviews":true,"deadlines":true,"followUps":true,"statusChanges":true,"product":false}' NOT NULL,
              ai_tone TEXT DEFAULT 'Professional' NOT NULL,
              ai_creativity INTEGER DEFAULT 50 NOT NULL,
              require_approval_before_send INTEGER DEFAULT 1 NOT NULL,
              share_anonymized_data INTEGER DEFAULT 0 NOT NULL,
              integrations TEXT DEFAULT '{"gmail":false,"calendar":false}' NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS companies (
              id TEXT PRIMARY KEY,
              slug TEXT NOT NULL UNIQUE,
              name TEXT NOT NULL,
              tier TEXT DEFAULT 'Startup' NOT NULL,
              industry TEXT DEFAULT 'Technology' NOT NULL,
              size TEXT DEFAULT 'Unknown' NOT NULL,
              headquarters_city TEXT DEFAULT 'Bengaluru' NOT NULL,
              headquarters_country TEXT DEFAULT 'IN' NOT NULL,
              india_locations TEXT DEFAULT '[]' NOT NULL,
              website_url TEXT NOT NULL,
              careers_url TEXT NOT NULL,
              overview TEXT NOT NULL,
              products TEXT DEFAULT '[]' NOT NULL,
              role_fit_notes TEXT,
              interview_stages TEXT DEFAULT '[]' NOT NULL,
              reported_topics TEXT DEFAULT '[]' NOT NULL,
              practice_questions TEXT DEFAULT '[]' NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS jobs (
              id TEXT PRIMARY KEY,
              company_id TEXT REFERENCES companies(id) ON DELETE SET NULL,
              company_name TEXT NOT NULL,
              title TEXT NOT NULL,
              department TEXT,
              city TEXT,
              state TEXT,
              country_code TEXT DEFAULT 'IN' NOT NULL,
              raw_location TEXT,
              work_mode TEXT NOT NULL,
              remote_country_scope TEXT DEFAULT 'IN',
              level TEXT NOT NULL,
              employment_type TEXT DEFAULT 'Full-time' NOT NULL,
              min_experience_years REAL DEFAULT 0 NOT NULL,
              max_experience_years REAL,
              currency TEXT DEFAULT 'INR' NOT NULL,
              salary_min INTEGER,
              salary_max INTEGER,
              salary_period TEXT DEFAULT 'annual' NOT NULL,
              salary_is_disclosed INTEGER DEFAULT 0 NOT NULL,
              description TEXT NOT NULL,
              responsibilities TEXT DEFAULT '[]' NOT NULL,
              requirements TEXT DEFAULT '[]' NOT NULL,
              matched_skills TEXT DEFAULT '[]' NOT NULL,
              source TEXT DEFAULT 'direct_ats' NOT NULL,
              source_platform TEXT,
              source_job_id TEXT,
              external_hash TEXT,
              apply_url TEXT NOT NULL,
              posted_at TEXT NOT NULL,
              indexed_at TEXT NOT NULL,
              expires_at TEXT,
              last_verified_at TEXT NOT NULL,
              is_active INTEGER DEFAULT 1 NOT NULL,
              embedding TEXT,
              embedding_model TEXT,
              embedding_updated_at TEXT,
              UNIQUE(source_platform, source_job_id)
            );

            CREATE TABLE IF NOT EXISTS resumes (
              id TEXT PRIMARY KEY,
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              file_name TEXT NOT NULL,
              file_size_bytes INTEGER NOT NULL,
              storage_path TEXT NOT NULL,
              target_role TEXT,
              headline TEXT,
              summary TEXT,
              raw_text TEXT,
              parsed_data TEXT NOT NULL,
              ats_score INTEGER NOT NULL,
              ats_breakdown TEXT DEFAULT '[]' NOT NULL,
              strengths TEXT DEFAULT '[]' NOT NULL,
              improvements TEXT DEFAULT '[]' NOT NULL,
              recommendations TEXT DEFAULT '[]' NOT NULL,
              recommended_titles TEXT DEFAULT '[]' NOT NULL,
              bullet_rewrites TEXT DEFAULT '[]' NOT NULL,
              compatibility TEXT DEFAULT '[]' NOT NULL,
              coverage TEXT DEFAULT '[]' NOT NULL,
              analysis_metadata TEXT DEFAULT '{}' NOT NULL,
              embedding TEXT,
              is_primary INTEGER DEFAULT 1 NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_saved_jobs (
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
              saved_at TEXT NOT NULL,
              PRIMARY KEY (user_id, job_id)
            );

            CREATE TABLE IF NOT EXISTS user_saved_companies (
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
              saved_at TEXT NOT NULL,
              PRIMARY KEY (user_id, company_id)
            );

            CREATE TABLE IF NOT EXISTS applications (
              id TEXT PRIMARY KEY,
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
              company_id TEXT REFERENCES companies(id) ON DELETE SET NULL,
              role_title TEXT NOT NULL,
              company_name TEXT NOT NULL,
              status TEXT DEFAULT 'Saved' NOT NULL,
              match_score INTEGER DEFAULT 0 NOT NULL,
              applied_date TEXT,
              last_contact_date TEXT,
              next_action TEXT DEFAULT 'Tailor resume and apply' NOT NULL,
              next_due_date TEXT,
              application_url TEXT,
              resume_used_id TEXT REFERENCES resumes(id) ON DELETE SET NULL,
              resume_version_name TEXT,
              notes TEXT DEFAULT '' NOT NULL,
              recruiter_name TEXT,
              recruiter_email TEXT,
              assessment_deadline TEXT,
              interview_scheduled_at TEXT,
              follow_up_date TEXT,
              salary_offered INTEGER,
              salary_currency TEXT DEFAULT 'INR' NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS application_timeline (
              id TEXT PRIMARY KEY,
              application_id TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
              label TEXT NOT NULL,
              from_status TEXT,
              to_status TEXT,
              event_date TEXT NOT NULL,
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS interviews (
              id TEXT PRIMARY KEY,
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              application_id TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
              company_name TEXT NOT NULL,
              role_title TEXT NOT NULL,
              round TEXT NOT NULL,
              interview_date TEXT NOT NULL,
              interview_time TEXT NOT NULL,
              time_zone TEXT DEFAULT 'Asia/Kolkata' NOT NULL,
              format TEXT DEFAULT 'Google Meet' NOT NULL,
              status TEXT DEFAULT 'Upcoming' NOT NULL,
              prep_notes TEXT,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS emails (
              id TEXT PRIMARY KEY,
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              sender_name TEXT NOT NULL,
              sender_email TEXT NOT NULL,
              organization TEXT DEFAULT '' NOT NULL,
              subject TEXT NOT NULL,
              body TEXT NOT NULL,
              summary TEXT NOT NULL,
              received_at TEXT NOT NULL,
              priority TEXT DEFAULT 'P3' NOT NULL,
              category TEXT DEFAULT 'Other' NOT NULL,
              reply_required INTEGER DEFAULT 0 NOT NULL,
              deadline_date TEXT,
              detected_intent TEXT,
              suggested_next_action TEXT,
              extracted_dates TEXT DEFAULT '[]' NOT NULL,
              extracted_json TEXT DEFAULT '{}' NOT NULL,
              related_company_id TEXT REFERENCES companies(id) ON DELETE SET NULL,
              related_application_id TEXT REFERENCES applications(id) ON DELETE SET NULL,
              proposed_application_id TEXT REFERENCES applications(id) ON DELETE SET NULL,
              proposed_stage TEXT,
              proposed_interview_date TEXT,
              proposed_interview_time TEXT,
              confirmation_status TEXT DEFAULT 'none' NOT NULL,
              external_message_id TEXT,
              content_hash TEXT,
              source TEXT DEFAULT 'manual' NOT NULL,
              unread INTEGER DEFAULT 1 NOT NULL,
              reviewed INTEGER DEFAULT 0 NOT NULL,
              created_at TEXT NOT NULL
            );

            CREATE UNIQUE INDEX IF NOT EXISTS uq_sqlite_emails_ext ON emails(user_id, external_message_id) WHERE external_message_id IS NOT NULL;
            CREATE UNIQUE INDEX IF NOT EXISTS uq_sqlite_emails_hash ON emails(user_id, content_hash) WHERE content_hash IS NOT NULL;

            CREATE TABLE IF NOT EXISTS oauth_tokens (
              user_id TEXT PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
              provider TEXT DEFAULT 'google_gmail' NOT NULL,
              provider_email TEXT,
              access_token TEXT NOT NULL,
              refresh_token TEXT,
              scope TEXT,
              expires_at TEXT,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS outreach_drafts (
              id TEXT PRIMARY KEY,
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
              recipient_email TEXT NOT NULL,
              recipient_name TEXT,
              purpose TEXT NOT NULL,
              tone TEXT NOT NULL,
              subject TEXT NOT NULL,
              body TEXT NOT NULL,
              rationale TEXT DEFAULT '[]' NOT NULL,
              status TEXT DEFAULT 'Draft' NOT NULL,
              model_used TEXT,
              sent_at TEXT,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS notifications (
              id TEXT PRIMARY KEY,
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              type TEXT NOT NULL,
              title TEXT NOT NULL,
              description TEXT NOT NULL,
              link TEXT NOT NULL,
              read INTEGER DEFAULT 0 NOT NULL,
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS interview_prep_sessions (
              id TEXT PRIMARY KEY,
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              application_id TEXT REFERENCES applications(id) ON DELETE SET NULL,
              job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
              target_role TEXT NOT NULL,
              company_name TEXT,
              difficulty TEXT DEFAULT 'Mid' NOT NULL,
              missing_skills TEXT DEFAULT '[]' NOT NULL,
              checklist TEXT DEFAULT '{}' NOT NULL,
              notes TEXT DEFAULT '' NOT NULL,
              model_used TEXT,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS interview_prep_items (
              id TEXT PRIMARY KEY,
              session_id TEXT NOT NULL REFERENCES interview_prep_sessions(id) ON DELETE CASCADE,
              user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
              category TEXT NOT NULL,
              difficulty TEXT DEFAULT 'Mid' NOT NULL,
              question TEXT NOT NULL,
              suggested_answer TEXT NOT NULL,
              key_points TEXT DEFAULT '[]' NOT NULL,
              user_answer TEXT DEFAULT '' NOT NULL,
              completed INTEGER DEFAULT 0 NOT NULL,
              sort_order INTEGER DEFAULT 0 NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );
            """
        )
        self.conn.commit()

    # -- Profiles & Settings -------------------------------------------------
    async def ensure_profile(self, user_id: str, email: Optional[str]) -> dict[str, Any]:
        row = self.conn.execute("SELECT * FROM profiles WHERE id = ?", (user_id,)).fetchone()
        if row:
            return dict(row)
        now = _utc_now()
        safe_email = (email or f"{user_id}@placeholder.careerpilot.internal").lower()
        name_part = safe_email.split("@")[0].replace(".", " ").title() or "CareerPilot User"
        first_name = name_part.split(" ")[0][:60]
        initials = (first_name[:1] + (name_part.split(" ")[1][:1] if len(name_part.split(" ")) > 1 else "")).upper() or "CP"
        self.conn.execute(
            """
            INSERT INTO profiles (id, full_name, first_name, email, title, city, state, country_code, initials, plan, preferred_currency, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'Software Engineer', 'Bengaluru', 'Karnataka', 'IN', ?, 'Free', 'INR', ?, ?)
            """,
            (user_id, name_part[:120], first_name, safe_email, initials[:4], now, now),
        )
        self.conn.execute(
            "INSERT OR IGNORE INTO user_settings (user_id, updated_at) VALUES (?, ?)",
            (user_id, now),
        )
        self.conn.commit()
        return dict(self.conn.execute("SELECT * FROM profiles WHERE id = ?", (user_id,)).fetchone())

    async def get_profile(self, user_id: str, email: Optional[str] = None) -> dict[str, Any]:
        return await self.ensure_profile(user_id, email)

    async def update_profile(self, user_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        allowed = {"full_name", "title", "phone", "city", "state", "country_code"}
        updates = {k: v for k, v in patch.items() if k in allowed and v is not None}
        if "full_name" in updates:
            fn = str(updates["full_name"]).strip()
            parts = fn.split()
            updates["first_name"] = (parts[0] if parts else fn)[:60]
            updates["initials"] = ((parts[0][:1] + (parts[1][:1] if len(parts) > 1 else "")) if parts else "CP").upper()[:4]
        if updates:
            updates["updated_at"] = _utc_now()
            cols = ", ".join(f"{k} = ?" for k in updates)
            self.conn.execute(f"UPDATE profiles SET {cols} WHERE id = ?", (*updates.values(), user_id))
            self.conn.commit()
        return dict(self.conn.execute("SELECT * FROM profiles WHERE id = ?", (user_id,)).fetchone())

    async def get_settings(self, user_id: str, email: Optional[str] = None) -> dict[str, Any]:
        await self.ensure_profile(user_id, email)
        row = dict(self.conn.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,)).fetchone())
        return self._format_settings(row)

    def _format_settings(self, row: dict[str, Any]) -> dict[str, Any]:
        return {
            "user_id": row["user_id"],
            "preferred_titles": _jloads(row["preferred_titles"], []),
            "preferred_locations": _jloads(row["preferred_locations"], []),
            "work_modes": _jloads(row["work_modes"], []),
            "min_salary": int(row["min_salary"]),
            "salary_currency": row["salary_currency"],
            "email_digest": row["email_digest"],
            "notifications": _jloads(row["notifications"], {}),
            "ai_tone": row["ai_tone"],
            "ai_creativity": int(row["ai_creativity"]),
            "require_approval_before_send": bool(row["require_approval_before_send"]),
            "share_anonymized_data": bool(row["share_anonymized_data"]),
            "integrations": _jloads(row["integrations"], {"gmail": False, "calendar": False}),
        }

    async def update_settings(self, user_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        json_cols = {"preferred_titles", "preferred_locations", "work_modes", "notifications", "integrations"}
        bool_cols = {"require_approval_before_send", "share_anonymized_data"}
        allowed = json_cols | bool_cols | {"min_salary", "salary_currency", "email_digest", "ai_tone", "ai_creativity"}
        updates: dict[str, Any] = {}
        for k, v in patch.items():
            if k not in allowed or v is None:
                continue
            if k in json_cols:
                updates[k] = json.dumps(v)
            elif k in bool_cols:
                updates[k] = 1 if v else 0
            else:
                updates[k] = v
        if updates:
            updates["updated_at"] = _utc_now()
            cols = ", ".join(f"{k} = ?" for k in updates)
            self.conn.execute(f"UPDATE user_settings SET {cols} WHERE user_id = ?", (*updates.values(), user_id))
            self.conn.commit()
        return await self.get_settings(user_id)

    # -- Storage & Resumes ---------------------------------------------------
    async def store_resume_file(self, user_id: str, filename: str, content: bytes, content_type: str) -> str:
        safe_name = Path(filename).name.replace(" ", "_")
        rel = f"{user_id}/{uuid.uuid4().hex}_{safe_name}"
        dest = self.upload_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        return rel

    async def delete_resume_file(self, storage_path: str) -> None:
        target = self.upload_dir / storage_path
        if target.exists():
            target.unlink()

    async def save_resume(self, user_id: str, record: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        now = _utc_now()
        rid = record.get("id") or str(uuid.uuid4())
        self.conn.execute("UPDATE resumes SET is_primary = 0 WHERE user_id = ?", (user_id,))
        self.conn.execute(
            """
            INSERT INTO resumes (
              id, user_id, file_name, file_size_bytes, storage_path, target_role,
              headline, summary, raw_text, parsed_data, ats_score, ats_breakdown,
              strengths, improvements, recommendations, recommended_titles,
              bullet_rewrites, compatibility, coverage, analysis_metadata, embedding,
              is_primary, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                rid,
                user_id,
                record["file_name"],
                record["file_size_bytes"],
                record["storage_path"],
                record.get("target_role"),
                record.get("headline", ""),
                record.get("summary", ""),
                record.get("raw_text", ""),
                json.dumps(record["parsed_data"]),
                int(record["ats_score"]),
                json.dumps(record["ats_breakdown"]),
                json.dumps(record.get("strengths", [])),
                json.dumps(record.get("improvements", [])),
                json.dumps(record.get("recommendations", [])),
                json.dumps(record.get("recommended_titles", [])),
                json.dumps(record.get("bullet_rewrites", [])),
                json.dumps(record.get("compatibility", [])),
                json.dumps(record.get("coverage", [])),
                json.dumps(record.get("analysis_metadata", {})),
                json.dumps(record.get("embedding")) if record.get("embedding") is not None else None,
                now,
                now,
            ),
        )
        self.conn.commit()
        return (await self.get_primary_resume(user_id))  # type: ignore[return-value]

    def _format_resume(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        for k, default in [
            ("parsed_data", {}),
            ("ats_breakdown", []),
            ("strengths", []),
            ("improvements", []),
            ("recommendations", []),
            ("recommended_titles", []),
            ("bullet_rewrites", []),
            ("compatibility", []),
            ("coverage", []),
            ("analysis_metadata", {}),
            ("embedding", None),
        ]:
            d[k] = _jloads(d.get(k), default)
        return d

    async def update_resume(self, user_id: str, resume_id: str, record: dict[str, Any]) -> dict[str, Any]:
        now = _utc_now()
        self.conn.execute(
            """
            UPDATE resumes SET
              target_role = ?, headline = ?, summary = ?, raw_text = ?, parsed_data = ?,
              ats_score = ?, ats_breakdown = ?, strengths = ?, improvements = ?,
              recommendations = ?, recommended_titles = ?, bullet_rewrites = ?,
              compatibility = ?, coverage = ?, analysis_metadata = ?, embedding = ?,
              updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                record.get("target_role"),
                record.get("headline", ""),
                record.get("summary", ""),
                record.get("raw_text", ""),
                json.dumps(record["parsed_data"]),
                int(record["ats_score"]),
                json.dumps(record["ats_breakdown"]),
                json.dumps(record.get("strengths", [])),
                json.dumps(record.get("improvements", [])),
                json.dumps(record.get("recommendations", [])),
                json.dumps(record.get("recommended_titles", [])),
                json.dumps(record.get("bullet_rewrites", [])),
                json.dumps(record.get("compatibility", [])),
                json.dumps(record.get("coverage", [])),
                json.dumps(record.get("analysis_metadata", {})),
                json.dumps(record.get("embedding")) if record.get("embedding") is not None else None,
                now,
                resume_id,
                user_id,
            ),
        )
        self.conn.commit()
        row = self.conn.execute(
            "SELECT * FROM resumes WHERE id = ? AND user_id = ?",
            (resume_id, user_id),
        ).fetchone()
        return self._format_resume(row) if row else {}

    async def get_primary_resume(self, user_id: str) -> Optional[dict[str, Any]]:
        row = self.conn.execute(
            "SELECT * FROM resumes WHERE user_id = ? AND is_primary = 1 ORDER BY updated_at DESC LIMIT 1",
            (user_id,),
        ).fetchone()
        return self._format_resume(row) if row else None

    async def list_resumes(self, user_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM resumes WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
        return [self._format_resume(r) for r in rows]

    async def delete_resume(self, user_id: str, resume_id: str) -> bool:
        row = self.conn.execute(
            "SELECT storage_path FROM resumes WHERE id = ? AND user_id = ?",
            (resume_id, user_id),
        ).fetchone()
        if not row:
            return False
        await self.delete_resume_file(row["storage_path"])
        self.conn.execute("DELETE FROM resumes WHERE id = ? AND user_id = ?", (resume_id, user_id))
        self.conn.commit()
        return True

    # -- Companies & Jobs ----------------------------------------------------
    async def upsert_company(self, company: dict[str, Any]) -> str:
        now = _utc_now()
        existing = self.conn.execute("SELECT id FROM companies WHERE slug = ?", (company["slug"],)).fetchone()
        cid = existing["id"] if existing else (company.get("id") or str(uuid.uuid4()))
        if existing:
            self.conn.execute(
                """
                UPDATE companies SET name=?, tier=?, industry=?, size=?, headquarters_city=?,
                  headquarters_country=?, india_locations=?, website_url=?, careers_url=?,
                  overview=?, products=?, updated_at=? WHERE id=?
                """,
                (
                    company["name"],
                    company.get("tier", "Startup"),
                    company.get("industry", "Technology"),
                    company.get("size", "Not disclosed"),
                    company.get("headquarters_city", "Bengaluru"),
                    company.get("headquarters_country", "IN"),
                    json.dumps(company.get("india_locations", [])),
                    company["website_url"],
                    company["careers_url"],
                    company["overview"],
                    json.dumps(company.get("products", [])),
                    now,
                    cid,
                ),
            )
        else:
            self.conn.execute(
                """
                INSERT INTO companies (
                  id, slug, name, tier, industry, size, headquarters_city, headquarters_country,
                  india_locations, website_url, careers_url, overview, products,
                  interview_stages, reported_topics, practice_questions, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '[]', '[]', '[]', ?, ?)
                """,
                (
                    cid,
                    company["slug"],
                    company["name"],
                    company.get("tier", "Startup"),
                    company.get("industry", "Technology"),
                    company.get("size", "Not disclosed"),
                    company.get("headquarters_city", "Bengaluru"),
                    company.get("headquarters_country", "IN"),
                    json.dumps(company.get("india_locations", [])),
                    company["website_url"],
                    company["careers_url"],
                    company["overview"],
                    json.dumps(company.get("products", [])),
                    now,
                    now,
                ),
            )
        self.conn.commit()
        return cid

    async def list_companies(self) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT c.*, COUNT(j.id) AS open_jobs_count
            FROM companies c
            LEFT JOIN jobs j ON j.company_id = c.id AND j.is_active = 1
            GROUP BY c.id
            ORDER BY open_jobs_count DESC, c.name ASC
            """
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            for k in ("india_locations", "products", "interview_stages", "reported_topics", "practice_questions"):
                d[k] = _jloads(d.get(k), [])
            out.append(d)
        return out

    async def toggle_saved_company(self, user_id: str, company_id: str) -> bool:
        await self.ensure_profile(user_id, None)
        exists = self.conn.execute(
            "SELECT 1 FROM user_saved_companies WHERE user_id = ? AND company_id = ?",
            (user_id, company_id),
        ).fetchone()
        if exists:
            self.conn.execute("DELETE FROM user_saved_companies WHERE user_id = ? AND company_id = ?", (user_id, company_id))
            self.conn.commit()
            return False
        self.conn.execute(
            "INSERT INTO user_saved_companies (user_id, company_id, saved_at) VALUES (?, ?, ?)",
            (user_id, company_id, _utc_now()),
        )
        self.conn.commit()
        return True

    async def list_saved_company_ids(self, user_id: str) -> list[str]:
        rows = self.conn.execute("SELECT company_id FROM user_saved_companies WHERE user_id = ?", (user_id,)).fetchall()
        return [r["company_id"] for r in rows]

    async def upsert_jobs(self, jobs: list[dict[str, Any]]) -> int:
        now = _utc_now()
        count = 0
        for j in jobs:
            existing = self.conn.execute(
                "SELECT id, embedding FROM jobs WHERE source_platform = ? AND source_job_id = ?",
                (j.get("source_platform"), j.get("source_job_id")),
            ).fetchone()
            jid = existing["id"] if existing else str(uuid.uuid4())
            if existing:
                self.conn.execute(
                    """
                    UPDATE jobs SET company_id=?, company_name=?, title=?, department=?, city=?, state=?,
                      country_code=?, raw_location=?, work_mode=?, remote_country_scope=?, level=?,
                      employment_type=?, min_experience_years=?, max_experience_years=?, currency=?,
                      salary_min=?, salary_max=?, salary_period=?, salary_is_disclosed=?,
                      description=?, responsibilities=?, requirements=?, matched_skills=?,
                      external_hash=?, apply_url=?, posted_at=?, last_verified_at=?, is_active=1
                    WHERE id=?
                    """,
                    (
                        j.get("company_id"),
                        j["company_name"],
                        j["title"],
                        j.get("department"),
                        j.get("city"),
                        j.get("state"),
                        j.get("country_code", "IN"),
                        j.get("raw_location"),
                        j["work_mode"],
                        j.get("remote_country_scope", "IN"),
                        j["level"],
                        j.get("employment_type", "Full-time"),
                        j.get("min_experience_years", 0.0),
                        j.get("max_experience_years"),
                        j.get("currency", "INR"),
                        j.get("salary_min"),
                        j.get("salary_max"),
                        j.get("salary_period", "annual"),
                        1 if j.get("salary_is_disclosed") else 0,
                        j["description"],
                        json.dumps(j.get("responsibilities", [])),
                        json.dumps(j.get("requirements", [])),
                        json.dumps(j.get("matched_skills", [])),
                        j.get("external_hash"),
                        j["apply_url"],
                        j["posted_at"],
                        now,
                        jid,
                    ),
                )
            else:
                self.conn.execute(
                    """
                    INSERT INTO jobs (
                      id, company_id, company_name, title, department, city, state, country_code,
                      raw_location, work_mode, remote_country_scope, level, employment_type,
                      min_experience_years, max_experience_years, currency, salary_min, salary_max,
                      salary_period, salary_is_disclosed, description, responsibilities, requirements,
                      matched_skills, source, source_platform, source_job_id, external_hash, apply_url,
                      posted_at, indexed_at, last_verified_at, is_active
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                    """,
                    (
                        jid,
                        j.get("company_id"),
                        j["company_name"],
                        j["title"],
                        j.get("department"),
                        j.get("city"),
                        j.get("state"),
                        j.get("country_code", "IN"),
                        j.get("raw_location"),
                        j["work_mode"],
                        j.get("remote_country_scope", "IN"),
                        j["level"],
                        j.get("employment_type", "Full-time"),
                        j.get("min_experience_years", 0.0),
                        j.get("max_experience_years"),
                        j.get("currency", "INR"),
                        j.get("salary_min"),
                        j.get("salary_max"),
                        j.get("salary_period", "annual"),
                        1 if j.get("salary_is_disclosed") else 0,
                        j["description"],
                        json.dumps(j.get("responsibilities", [])),
                        json.dumps(j.get("requirements", [])),
                        json.dumps(j.get("matched_skills", [])),
                        j.get("source", "direct_ats"),
                        j.get("source_platform"),
                        j.get("source_job_id"),
                        j.get("external_hash"),
                        j["apply_url"],
                        j["posted_at"],
                        now,
                        now,
                    ),
                )
            count += 1
        self.conn.commit()
        return count

    async def deactivate_missing_board_jobs(self, source_platform: str, company_name: str, active_ids: set[str]) -> int:
        rows = self.conn.execute(
            "SELECT id, source_job_id FROM jobs WHERE source_platform = ? AND company_name = ? AND is_active = 1",
            (source_platform, company_name),
        ).fetchall()
        deactivated = 0
        for r in rows:
            if r["source_job_id"] not in active_ids:
                self.conn.execute("UPDATE jobs SET is_active = 0 WHERE id = ?", (r["id"],))
                deactivated += 1
        if deactivated:
            self.conn.commit()
        return deactivated

    def _format_job(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["salary_is_disclosed"] = bool(d.get("salary_is_disclosed"))
        d["is_active"] = bool(d.get("is_active"))
        for k in ("responsibilities", "requirements", "matched_skills"):
            d[k] = _jloads(d.get(k), [])
        d["embedding"] = _jloads(d.get("embedding"), None)
        return d

    async def list_jobs(self, active_only: bool = True) -> list[dict[str, Any]]:
        sql = "SELECT * FROM jobs WHERE is_active = 1 ORDER BY posted_at DESC" if active_only else "SELECT * FROM jobs ORDER BY posted_at DESC"
        rows = self.conn.execute(sql).fetchall()
        return [self._format_job(r) for r in rows]

    async def get_job(self, job_id: str) -> Optional[dict[str, Any]]:
        row = self.conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return self._format_job(row) if row else None

    async def update_job_embedding(self, job_id: str, embedding: list[float], model_name: str) -> None:
        self.conn.execute(
            "UPDATE jobs SET embedding = ?, embedding_model = ?, embedding_updated_at = ? WHERE id = ?",
            (json.dumps(embedding), model_name, _utc_now(), job_id),
        )
        self.conn.commit()

    async def toggle_saved_job(self, user_id: str, job_id: str) -> bool:
        await self.ensure_profile(user_id, None)
        exists = self.conn.execute(
            "SELECT 1 FROM user_saved_jobs WHERE user_id = ? AND job_id = ?",
            (user_id, job_id),
        ).fetchone()
        if exists:
            self.conn.execute("DELETE FROM user_saved_jobs WHERE user_id = ? AND job_id = ?", (user_id, job_id))
            self.conn.commit()
            return False
        self.conn.execute(
            "INSERT INTO user_saved_jobs (user_id, job_id, saved_at) VALUES (?, ?, ?)",
            (user_id, job_id, _utc_now()),
        )
        self.conn.commit()
        return True

    async def list_saved_job_ids(self, user_id: str) -> list[str]:
        rows = self.conn.execute("SELECT job_id FROM user_saved_jobs WHERE user_id = ?", (user_id,)).fetchall()
        return [r["job_id"] for r in rows]

    # -- Applications & Timeline ---------------------------------------------
    def _format_app(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        tl = self.conn.execute(
            "SELECT id, event_date AS date, label, from_status, to_status FROM application_timeline WHERE application_id = ? ORDER BY created_at ASC",
            (d["id"],),
        ).fetchall()
        d["timeline"] = [dict(x) for x in tl]
        return d

    async def list_applications(self, user_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM applications WHERE user_id = ? ORDER BY updated_at DESC",
            (user_id,),
        ).fetchall()
        return [self._format_app(r) for r in rows]

    async def get_application(self, user_id: str, app_id: str) -> Optional[dict[str, Any]]:
        row = self.conn.execute("SELECT * FROM applications WHERE id = ? AND user_id = ?", (app_id, user_id)).fetchone()
        return self._format_app(row) if row else None

    async def create_application(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        now = _utc_now()
        aid = str(uuid.uuid4())
        today = _today_iso()
        status = data.get("status", "Saved")
        self.conn.execute(
            """
            INSERT INTO applications (
              id, user_id, job_id, company_id, role_title, company_name, status, match_score,
              applied_date, last_contact_date, next_action, next_due_date, application_url,
              resume_used_id, resume_version_name, notes, recruiter_name, recruiter_email,
              assessment_deadline, interview_scheduled_at, follow_up_date, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                aid,
                user_id,
                data.get("job_id"),
                data.get("company_id"),
                data["role_title"],
                data["company_name"],
                status,
                int(data.get("match_score", 0)),
                data.get("applied_date") or (today if status != "Saved" else None),
                data.get("last_contact_date"),
                data.get("next_action") or "Tailor resume and apply",
                data.get("next_due_date") or today,
                data.get("application_url"),
                data.get("resume_used_id"),
                data.get("resume_version_name"),
                data.get("notes", ""),
                data.get("recruiter_name"),
                data.get("recruiter_email"),
                data.get("assessment_deadline"),
                data.get("interview_scheduled_at"),
                data.get("follow_up_date"),
                now,
                now,
            ),
        )
        self.conn.execute(
            """
            INSERT INTO application_timeline (id, application_id, label, to_status, event_date, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (str(uuid.uuid4()), aid, f"Added as {status}", status, today, now),
        )
        self.conn.commit()
        return (await self.get_application(user_id, aid))  # type: ignore[return-value]

    async def update_application(self, user_id: str, app_id: str, patch: dict[str, Any]) -> Optional[dict[str, Any]]:
        current = await self.get_application(user_id, app_id)
        if not current:
            return None
        allowed = {
            "role_title", "company_name", "status", "applied_date", "last_contact_date",
            "next_action", "next_due_date", "application_url", "resume_used_id",
            "resume_version_name", "notes", "recruiter_name", "recruiter_email",
            "assessment_deadline", "interview_scheduled_at", "follow_up_date", "salary_offered",
        }
        updates = {k: v for k, v in patch.items() if k in allowed and v is not None}
        if not updates:
            return current
        now = _utc_now()
        updates["updated_at"] = now
        cols = ", ".join(f"{k} = ?" for k in updates)
        self.conn.execute(f"UPDATE applications SET {cols} WHERE id = ? AND user_id = ?", (*updates.values(), app_id, user_id))
        if "status" in updates and updates["status"] != current["status"]:
            self.conn.execute(
                """
                INSERT INTO application_timeline (id, application_id, label, from_status, to_status, event_date, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (str(uuid.uuid4()), app_id, f"Moved to {updates['status']}", current["status"], updates["status"], _today_iso(), now),
            )
        self.conn.commit()
        return await self.get_application(user_id, app_id)

    async def delete_application(self, user_id: str, app_id: str) -> bool:
        cur = self.conn.execute("DELETE FROM applications WHERE id = ? AND user_id = ?", (app_id, user_id))
        self.conn.commit()
        return cur.rowcount > 0

    # -- Interviews ----------------------------------------------------------
    async def list_interviews(self, user_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM interviews WHERE user_id = ? ORDER BY interview_date ASC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    async def create_interview(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        now = _utc_now()
        iid = str(uuid.uuid4())
        self.conn.execute(
            """
            INSERT INTO interviews (
              id, user_id, application_id, company_name, role_title, round,
              interview_date, interview_time, time_zone, format, status, prep_notes,
              created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                iid,
                user_id,
                data["application_id"],
                data["company_name"],
                data["role_title"],
                data["round"],
                data["interview_date"],
                data["interview_time"],
                data.get("time_zone", "Asia/Kolkata"),
                data.get("format", "Google Meet"),
                data.get("status", "Upcoming"),
                data.get("prep_notes"),
                now,
                now,
            ),
        )
        self.conn.commit()
        return dict(self.conn.execute("SELECT * FROM interviews WHERE id = ?", (iid,)).fetchone())

    # -- Emails & OAuth Tokens -----------------------------------------------
    def _format_email(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["reply_required"] = bool(d.get("reply_required"))
        d["unread"] = bool(d.get("unread"))
        d["reviewed"] = bool(d.get("reviewed"))
        d["extracted_dates"] = _jloads(d.get("extracted_dates"), [])
        d["extracted_json"] = _jloads(d.get("extracted_json"), {})
        return d

    async def list_emails(self, user_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM emails WHERE user_id = ? ORDER BY received_at DESC",
            (user_id,),
        ).fetchall()
        return [self._format_email(r) for r in rows]

    async def get_email(self, user_id: str, email_id: str) -> Optional[dict[str, Any]]:
        row = self.conn.execute("SELECT * FROM emails WHERE id = ? AND user_id = ?", (email_id, user_id)).fetchone()
        return self._format_email(row) if row else None

    async def find_duplicate_email(self, user_id: str, content_hash: Optional[str], external_message_id: Optional[str]) -> Optional[dict[str, Any]]:
        if external_message_id:
            row = self.conn.execute(
                "SELECT * FROM emails WHERE user_id = ? AND external_message_id = ?",
                (user_id, external_message_id),
            ).fetchone()
            if row:
                return self._format_email(row)
        if content_hash:
            row = self.conn.execute(
                "SELECT * FROM emails WHERE user_id = ? AND content_hash = ?",
                (user_id, content_hash),
            ).fetchone()
            if row:
                return self._format_email(row)
        return None

    async def create_email(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        eid = str(uuid.uuid4())
        self.conn.execute(
            """
            INSERT INTO emails (
              id, user_id, sender_name, sender_email, organization, subject, body, summary,
              received_at, priority, category, reply_required, deadline_date, detected_intent,
              suggested_next_action, extracted_dates, extracted_json, related_company_id,
              related_application_id, proposed_application_id, proposed_stage,
              proposed_interview_date, proposed_interview_time, confirmation_status,
              external_message_id, content_hash, source, unread, reviewed, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                eid,
                user_id,
                data["sender_name"],
                data["sender_email"],
                data.get("organization", ""),
                data["subject"],
                data["body"],
                data["summary"],
                data["received_at"],
                data.get("priority", "P3"),
                data.get("category", "Other"),
                1 if data.get("reply_required") else 0,
                data.get("deadline_date"),
                data.get("detected_intent"),
                data.get("suggested_next_action"),
                json.dumps(data.get("extracted_dates", [])),
                json.dumps(data.get("extracted_json", {})),
                data.get("related_company_id"),
                data.get("related_application_id"),
                data.get("proposed_application_id"),
                data.get("proposed_stage"),
                data.get("proposed_interview_date"),
                data.get("proposed_interview_time"),
                data.get("confirmation_status", "none"),
                data.get("external_message_id"),
                data.get("content_hash"),
                data.get("source", "manual"),
                1 if data.get("unread", True) else 0,
                1 if data.get("reviewed", False) else 0,
                _utc_now(),
            ),
        )
        self.conn.commit()
        return (await self.get_email(user_id, eid))  # type: ignore[return-value]

    async def update_email(self, user_id: str, email_id: str, patch: dict[str, Any]) -> Optional[dict[str, Any]]:
        allowed = {
            "priority", "category", "unread", "reviewed", "related_application_id",
            "proposed_application_id", "confirmation_status",
        }
        updates: dict[str, Any] = {}
        for k, v in patch.items():
            if k not in allowed:
                continue
            if k in ("unread", "reviewed") and v is not None:
                updates[k] = 1 if v else 0
            else:
                updates[k] = v
        if not updates:
            return await self.get_email(user_id, email_id)
        cols = ", ".join(f"{k} = ?" for k in updates)
        self.conn.execute(f"UPDATE emails SET {cols} WHERE id = ? AND user_id = ?", (*updates.values(), email_id, user_id))
        self.conn.commit()
        return await self.get_email(user_id, email_id)

    async def upsert_oauth_token(self, user_id: str, token_data: dict[str, Any]) -> None:
        await self.ensure_profile(user_id, None)
        now = _utc_now()
        self.conn.execute(
            """
            INSERT INTO oauth_tokens (user_id, provider, provider_email, access_token, refresh_token, scope, expires_at, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
              provider_email=excluded.provider_email,
              access_token=excluded.access_token,
              refresh_token=COALESCE(excluded.refresh_token, oauth_tokens.refresh_token),
              scope=excluded.scope,
              expires_at=excluded.expires_at,
              updated_at=excluded.updated_at
            """,
            (
                user_id,
                token_data.get("provider", "google_gmail"),
                token_data.get("provider_email"),
                token_data["access_token"],
                token_data.get("refresh_token"),
                token_data.get("scope"),
                token_data.get("expires_at"),
                now,
                now,
            ),
        )
        self.conn.commit()

    async def get_oauth_token(self, user_id: str) -> Optional[dict[str, Any]]:
        row = self.conn.execute("SELECT * FROM oauth_tokens WHERE user_id = ?", (user_id,)).fetchone()
        return dict(row) if row else None

    async def delete_oauth_token(self, user_id: str) -> None:
        self.conn.execute("DELETE FROM oauth_tokens WHERE user_id = ?", (user_id,))
        self.conn.commit()

    # -- Outreach Drafts -----------------------------------------------------
    async def list_outreach_drafts(self, user_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM outreach_drafts WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["rationale"] = _jloads(d.get("rationale"), [])
            out.append(d)
        return out

    async def create_outreach_draft(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        now = _utc_now()
        oid = str(uuid.uuid4())
        self.conn.execute(
            """
            INSERT INTO outreach_drafts (
              id, user_id, job_id, recipient_email, recipient_name, purpose, tone,
              subject, body, rationale, status, model_used, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                oid,
                user_id,
                data.get("job_id"),
                data.get("recipient_email", ""),
                data.get("recipient_name"),
                data["purpose"],
                data["tone"],
                data["subject"],
                data["body"],
                json.dumps(data.get("rationale", [])),
                data.get("status", "Draft"),
                data.get("model_used"),
                now,
                now,
            ),
        )
        self.conn.commit()
        row = dict(self.conn.execute("SELECT * FROM outreach_drafts WHERE id = ?", (oid,)).fetchone())
        row["rationale"] = _jloads(row.get("rationale"), [])
        return row

    # -- Interview Prep ------------------------------------------------------
    def _format_prep_session(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["missing_skills"] = _jloads(d.get("missing_skills"), [])
        d["checklist"] = _jloads(d.get("checklist"), {})
        items_rows = self.conn.execute(
            "SELECT * FROM interview_prep_items WHERE session_id = ? ORDER BY sort_order ASC",
            (d["id"],),
        ).fetchall()
        items = []
        for ir in items_rows:
            it = dict(ir)
            it["key_points"] = _jloads(it.get("key_points"), [])
            it["completed"] = bool(it.get("completed"))
            items.append(it)
        d["items"] = items
        d["total_count"] = len(items)
        d["completed_count"] = sum(1 for x in items if x["completed"])
        return d

    async def create_prep_session(self, user_id: str, session_data: dict[str, Any], items: list[dict[str, Any]]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        now = _utc_now()
        sid = str(uuid.uuid4())
        self.conn.execute(
            """
            INSERT INTO interview_prep_sessions (
              id, user_id, application_id, job_id, target_role, company_name,
              difficulty, missing_skills, checklist, notes, model_used, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sid,
                user_id,
                session_data.get("application_id"),
                session_data.get("job_id"),
                session_data["target_role"],
                session_data.get("company_name"),
                session_data.get("difficulty", "Mid"),
                json.dumps(session_data.get("missing_skills", [])),
                json.dumps(session_data.get("checklist", {})),
                session_data.get("notes", ""),
                session_data.get("model_used"),
                now,
                now,
            ),
        )
        for idx, it in enumerate(items):
            self.conn.execute(
                """
                INSERT INTO interview_prep_items (
                  id, session_id, user_id, category, difficulty, question,
                  suggested_answer, key_points, user_answer, completed, sort_order, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, '', 0, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    sid,
                    user_id,
                    it["category"],
                    it.get("difficulty", session_data.get("difficulty", "Mid")),
                    it["question"],
                    it["suggested_answer"],
                    json.dumps(it.get("key_points", [])),
                    idx,
                    now,
                    now,
                ),
            )
        self.conn.commit()
        return (await self.get_prep_session(user_id, sid))  # type: ignore[return-value]

    async def list_prep_sessions(self, user_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM interview_prep_sessions WHERE user_id = ? ORDER BY updated_at DESC",
            (user_id,),
        ).fetchall()
        return [self._format_prep_session(r) for r in rows]

    async def get_prep_session(self, user_id: str, session_id: str) -> Optional[dict[str, Any]]:
        row = self.conn.execute(
            "SELECT * FROM interview_prep_sessions WHERE id = ? AND user_id = ?",
            (session_id, user_id),
        ).fetchone()
        return self._format_prep_session(row) if row else None

    async def update_prep_session(self, user_id: str, session_id: str, patch: dict[str, Any]) -> Optional[dict[str, Any]]:
        updates: dict[str, Any] = {}
        if "checklist" in patch and patch["checklist"] is not None:
            updates["checklist"] = json.dumps(patch["checklist"])
        if "notes" in patch and patch["notes"] is not None:
            updates["notes"] = patch["notes"]
        if updates:
            updates["updated_at"] = _utc_now()
            cols = ", ".join(f"{k} = ?" for k in updates)
            self.conn.execute(f"UPDATE interview_prep_sessions SET {cols} WHERE id = ? AND user_id = ?", (*updates.values(), session_id, user_id))
            self.conn.commit()
        return await self.get_prep_session(user_id, session_id)

    async def update_prep_item(self, user_id: str, item_id: str, patch: dict[str, Any]) -> Optional[dict[str, Any]]:
        updates: dict[str, Any] = {}
        if "user_answer" in patch and patch["user_answer"] is not None:
            updates["user_answer"] = patch["user_answer"]
        if "completed" in patch and patch["completed"] is not None:
            updates["completed"] = 1 if patch["completed"] else 0
        if not updates:
            return None
        updates["updated_at"] = _utc_now()
        cols = ", ".join(f"{k} = ?" for k in updates)
        self.conn.execute(f"UPDATE interview_prep_items SET {cols} WHERE id = ? AND user_id = ?", (*updates.values(), item_id, user_id))
        self.conn.commit()
        row = self.conn.execute("SELECT * FROM interview_prep_items WHERE id = ? AND user_id = ?", (item_id, user_id)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["key_points"] = _jloads(d.get("key_points"), [])
        d["completed"] = bool(d.get("completed"))
        return d

    # -- Notifications -------------------------------------------------------
    async def list_notifications(self, user_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["read"] = bool(d.get("read"))
            out.append(d)
        return out

    async def create_notification(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        nid = str(uuid.uuid4())
        now = _utc_now()
        self.conn.execute(
            "INSERT INTO notifications (id, user_id, type, title, description, link, read, created_at) VALUES (?, ?, ?, ?, ?, ?, 0, ?)",
            (nid, user_id, data["type"], data["title"], data["description"], data.get("link", "/app"), now),
        )
        self.conn.commit()
        row = dict(self.conn.execute("SELECT * FROM notifications WHERE id = ?", (nid,)).fetchone())
        row["read"] = bool(row["read"])
        return row

    async def mark_notification(self, user_id: str, notif_id: str, read: bool) -> bool:
        cur = self.conn.execute(
            "UPDATE notifications SET read = ? WHERE id = ? AND user_id = ?",
            (1 if read else 0, notif_id, user_id),
        )
        self.conn.commit()
        return cur.rowcount > 0

    async def mark_all_notifications(self, user_id: str) -> int:
        cur = self.conn.execute("UPDATE notifications SET read = 1 WHERE user_id = ?", (user_id,))
        self.conn.commit()
        return cur.rowcount
