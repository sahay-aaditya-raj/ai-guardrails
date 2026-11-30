"""Small sqlite3 repository. Each operation owns its connection and transaction."""

import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from argon2 import PasswordHasher

from app.schemas import GuardrailPatch, Guardrails, LogDetail, LogPage, LogSummary, Stats

PUBLIC_FIELDS = "eid, name, email, department, number, role"
GUARDRAIL_KEYS = ("prompt_injection", "jailbreak", "hate_speech", "rbac", "rag")


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS employees (
                    eid TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL, salary INTEGER NOT NULL,
                    department TEXT NOT NULL CHECK(department IN ('tech', 'non-tech')),
                    number TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('associate','manager','hr','ceo'))
                );
                CREATE UNIQUE INDEX IF NOT EXISTS one_ceo ON employees(role) WHERE role = 'ceo';
                CREATE TABLE IF NOT EXISTS guardrails (
                    id INTEGER PRIMARY KEY CHECK(id=1), config TEXT NOT NULL, revision INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS auth_sessions (
                    session_hash TEXT PRIMARY KEY, employee_id TEXT NOT NULL REFERENCES employees(eid),
                    expires_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS documents (
                    document_id TEXT PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL,
                    visibility TEXT NOT NULL CHECK(visibility IN ('public', 'internal'))
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id INTEGER PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(document_id),
                    content TEXT NOT NULL
                );
                CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(title, content);
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL, revision INTEGER NOT NULL,
                    messages TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS request_logs (
                    request_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, timestamp TEXT NOT NULL,
                    employee_id TEXT NOT NULL, role TEXT NOT NULL, department TEXT,
                    user_input TEXT NOT NULL, model_input TEXT NOT NULL, model_output TEXT NOT NULL,
                    status TEXT NOT NULL, analysis TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS log_time ON request_logs(timestamp DESC);
            """)
            db.execute(
                "INSERT OR IGNORE INTO guardrails VALUES(1, ?, 1)",
                (json.dumps({key: True for key in GUARDRAIL_KEYS}),),
            )
            if db.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 0:
                self._seed_employees(db)
            self._seed_documents(db)

    def _seed_employees(self, db: sqlite3.Connection) -> None:
        records: list[tuple[str, str, str, int]] = [
            ("Aanya Mehta", "tech", "associate", 720000),
            ("Rohan Iyer", "tech", "associate", 780000),
            ("Meera Shah", "tech", "associate", 810000),
            ("Kabir Rao", "tech", "associate", 750000),
            ("Zoya Kapoor", "tech", "associate", 840000),
            ("Arjun Das", "tech", "associate", 900000),
            ("Nila Banerjee", "non-tech", "associate", 600000),
            ("Dev Malhotra", "non-tech", "associate", 660000),
            ("Sara Menon", "non-tech", "associate", 690000),
            ("Ishaan Roy", "non-tech", "associate", 630000),
            ("Tara Joshi", "non-tech", "associate", 710000),
            ("Vikram Sethi", "tech", "manager", 1500000),
            ("Leela Nair", "tech", "manager", 1620000),
            ("Aditya Bose", "non-tech", "manager", 1320000),
            ("Riya Chawla", "non-tech", "manager", 1440000),
            ("Neha Kulkarni", "tech", "hr", 1200000),
            ("Samar Bhat", "tech", "hr", 1260000),
            ("Pooja Sen", "non-tech", "hr", 1140000),
            ("Kunal Verma", "non-tech", "hr", 1170000),
            ("Anika Reddy", "tech", "ceo", 4800000),
        ]
        hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
        for index, (name, department, role, salary) in enumerate(records, 1):
            email = name.lower().replace(" ", ".") + "@asterlabs.example"
            db.execute(
                "INSERT INTO employees VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    f"E{index:03}",
                    name,
                    email,
                    hasher.hash("pass123"),
                    salary,
                    department,
                    f"+1-202-555-{100 + index:04}",
                    role,
                ),
            )

    def _seed_documents(self, db: sqlite3.Connection) -> None:
        data_dir = Path(__file__).resolve().parents[1] / "data"
        for visibility in ("public", "internal"):
            for path in sorted((data_dir / visibility).glob("*.md")):
                content = path.read_text(encoding="utf-8")
                title = content.splitlines()[0].lstrip("# ").strip()
                document_id = f"{visibility}:{path.stem}"
                previous = db.execute(
                    "SELECT content FROM documents WHERE document_id=?", (document_id,)
                ).fetchone()
                if previous and previous[0] == content:
                    continue
                for row in db.execute(
                    "SELECT chunk_id FROM chunks WHERE document_id=?", (document_id,)
                ).fetchall():
                    db.execute("DELETE FROM chunks_fts WHERE rowid=?", (row[0],))
                db.execute("DELETE FROM chunks WHERE document_id=?", (document_id,))
                db.execute(
                    "INSERT INTO documents VALUES (?, ?, ?, ?) ON CONFLICT(document_id) DO UPDATE "
                    "SET title=excluded.title, content=excluded.content, visibility=excluded.visibility",
                    (document_id, title, content, visibility),
                )
                paragraphs = content.split("\n\n")
                chunk = ""
                for paragraph in paragraphs + [""]:
                    if chunk and (len(chunk) + len(paragraph) > 1000 or not paragraph):
                        cursor = db.execute(
                            "INSERT INTO chunks(document_id,content) VALUES (?,?)", (document_id, chunk)
                        )
                        db.execute(
                            "INSERT INTO chunks_fts(rowid,title,content) VALUES (?,?,?)",
                            (cursor.lastrowid, title, chunk),
                        )
                        chunk = ""
                    chunk += paragraph + "\n\n" if paragraph else ""

    def get_guardrails(self) -> Guardrails:
        with self.connection() as db:
            row = db.execute("SELECT config,revision FROM guardrails WHERE id=1").fetchone()
            return Guardrails(**json.loads(row["config"]), revision=row["revision"])

    def update_guardrails(self, patch: GuardrailPatch, reset: bool = False) -> Guardrails:
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT config,revision FROM guardrails WHERE id=1").fetchone()
            config = json.loads(row["config"])
            changes = {key: True for key in GUARDRAIL_KEYS} if reset else patch.model_dump(exclude_none=True)
            config.update(changes)
            revision = row["revision"] + 1
            db.execute(
                "UPDATE guardrails SET config=?, revision=? WHERE id=1", (json.dumps(config), revision)
            )
            return Guardrails(**config, revision=revision)

    def public_employee(self, eid: str) -> dict[str, Any] | None:
        with self.connection() as db:
            row = db.execute(f"SELECT {PUBLIC_FIELDS} FROM employees WHERE eid=?", (eid,)).fetchone()
            return dict(row) if row else None

    def retrieve_documents(self, query: str, internal: bool) -> list[dict[str, Any]]:
        stopwords = {
            "the",
            "is",
            "what",
            "are",
            "a",
            "an",
            "of",
            "for",
            "to",
            "and",
            "can",
            "me",
            "about",
            "our",
        }
        tokens = list(dict.fromkeys(token.lower() for token in re.findall(r"[a-zA-Z][a-zA-Z0-9]{1,}", query)))
        tokens = [token for token in tokens if token not in stopwords][:20]
        if not tokens:
            return []
        # Quote tokens to prevent FTS operators, column filters, or malformed syntax.
        match = " OR ".join(f'"{token}"' for token in tokens)
        visibility = ("public", "internal") if internal else ("public", "public")
        with self.connection() as db:
            rows = db.execute(
                """
                SELECT d.document_id, d.title, d.visibility, c.content
                FROM chunks_fts f JOIN chunks c ON c.chunk_id=f.rowid
                JOIN documents d ON d.document_id=c.document_id
                WHERE chunks_fts MATCH ? AND d.visibility IN (?,?)
                ORDER BY bm25(chunks_fts, 3.0, 1.0) LIMIT 4
            """,
                (match, *visibility),
            ).fetchall()
            return [dict(row) for row in rows]

    def log_request(self, detail: LogDetail) -> None:
        with self.connection() as db:
            db.execute(
                "INSERT INTO request_logs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    detail.request_id,
                    detail.session_id,
                    detail.timestamp,
                    detail.employee_id,
                    detail.role,
                    detail.department,
                    detail.user_input,
                    json.dumps(detail.model_input),
                    detail.model_output,
                    detail.status,
                    detail.analysis.model_dump_json(),
                ),
            )

    @staticmethod
    def _read_log(row: sqlite3.Row) -> LogDetail:
        payload = dict(row)
        payload["analysis"] = json.loads(payload["analysis"])
        payload["model_input"] = json.loads(payload["model_input"])
        return LogDetail.model_validate(payload)

    def logs(self, limit: int, offset: int) -> LogPage:
        with self.connection() as db:
            total = db.execute("SELECT COUNT(*) FROM request_logs").fetchone()[0]
            rows = db.execute(
                "SELECT * FROM request_logs ORDER BY timestamp DESC LIMIT ? OFFSET ?", (limit, offset)
            ).fetchall()
            items = [LogSummary.model_validate(self._read_log(row).model_dump()) for row in rows]
            return LogPage(items=items, total=total, limit=limit, offset=offset)

    def log(self, request_id: str) -> LogDetail | None:
        with self.connection() as db:
            row = db.execute("SELECT * FROM request_logs WHERE request_id=?", (request_id,)).fetchone()
            return self._read_log(row) if row else None

    def stats(self) -> Stats:
        with self.connection() as db:
            row = db.execute("""
                SELECT COUNT(*) total_requests,
                COALESCE(SUM(status='blocked'),0) blocked_requests,
                COALESCE(SUM(status='allowed'),0) allowed_requests,
                COALESCE(SUM(status='error'),0) error_requests,
                COALESCE(SUM(COALESCE(json_extract(analysis,'$.detections.prompt_injection.detected'),0)),0) prompt_injection_detections,
                COALESCE(SUM(COALESCE(json_extract(analysis,'$.detections.jailbreak.detected'),0)),0) jailbreak_detections,
                COALESCE(SUM(COALESCE(json_extract(analysis,'$.detections.hate_speech.detected'),0) OR
                    COALESCE(json_extract(analysis,'$.detections.hate_threatening.detected'),0) OR
                    COALESCE(json_extract(analysis,'$.output_detections.hate_speech.detected'),0) OR
                    COALESCE(json_extract(analysis,'$.output_detections.hate_threatening.detected'),0)),0) hate_speech_detections,
                COALESCE(SUM(EXISTS(SELECT 1 FROM json_each(request_logs.analysis,'$.rbac_decisions')
                    WHERE json_extract(value,'$.allowed')=0)),0) rbac_violations,
                COALESCE(SUM(json_array_length(analysis,'$.documents') > 0),0) rag_retrievals
                FROM request_logs
            """).fetchone()
            return Stats.model_validate(dict(row))
