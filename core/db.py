"""Kalici sohbet oturumlari, CTF Hedef Paneli (Scratchpad) ve gorsel OCR onbellegi (SQLite WAL)."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
import json
from pathlib import Path
import re
import sqlite3
from typing import Any, Iterator
import uuid

from core.config import CHAT_DB_PATH


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class ChatStore:
    """Kalici sohbet oturumlari ve mesaj gecmisi (SQLite WAL - chats.db)."""

    def __init__(self, db_path: Path = CHAT_DB_PATH):
        self.db_path = db_path
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    scratchpad TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            s_cols = {r[1] for r in conn.execute("PRAGMA table_info(sessions)").fetchall()}
            if "scratchpad" not in s_cols:
                conn.execute("ALTER TABLE sessions ADD COLUMN scratchpad TEXT DEFAULT ''")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    sources_json TEXT,
                    images_json TEXT,
                    ocr_text TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                )
                """
            )
            m_cols = {r[1] for r in conn.execute("PRAGMA table_info(messages)").fetchall()}
            if "images_json" not in m_cols:
                conn.execute("ALTER TABLE messages ADD COLUMN images_json TEXT")
            if "ocr_text" not in m_cols:
                conn.execute("ALTER TABLE messages ADD COLUMN ocr_text TEXT")
            conn.commit()

    def create_session(self, title: str = "Yeni Sohbet") -> dict[str, Any]:
        sid = uuid.uuid4().hex[:12]
        ts = now_iso()
        clean_title = (title or "Yeni Sohbet").strip()[:80]
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (sid, clean_title, ts, ts),
            )
            conn.commit()
        return {"id": sid, "title": clean_title, "created_at": ts, "updated_at": ts, "message_count": 0}

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT s.id, s.title, s.created_at, s.updated_at, COUNT(m.id)
                FROM sessions s
                LEFT JOIN messages m ON m.session_id = s.id
                GROUP BY s.id
                ORDER BY s.updated_at DESC
                """
            ).fetchall()
        return [
            {
                "id": r[0],
                "title": r[1],
                "created_at": r[2],
                "updated_at": r[3],
                "message_count": r[4],
            }
            for r in rows
        ]

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, title, COALESCE(scratchpad, ''), created_at, updated_at FROM sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
            if not row:
                return None
            msg_rows = conn.execute(
                "SELECT id, role, content, sources_json, images_json, COALESCE(ocr_text, ''), created_at "
                "FROM messages WHERE session_id = ? ORDER BY id ASC",
                (session_id,),
            ).fetchall()
        messages = []
        for m in msg_rows:
            sources = []
            if m[3]:
                try:
                    sources = json.loads(m[3])
                except Exception:
                    sources = []
            images = []
            if m[4]:
                try:
                    images = json.loads(m[4])
                except Exception:
                    images = []
            messages.append(
                {
                    "id": m[0],
                    "role": m[1],
                    "content": m[2],
                    "sources": sources,
                    "images": images,
                    "ocr_text": m[5],
                    "created_at": m[6],
                }
            )
        return {
            "id": row[0],
            "title": row[1],
            "scratchpad": row[2],
            "created_at": row[3],
            "updated_at": row[4],
            "messages": messages,
        }

    def rename_session(self, session_id: str, new_title: str) -> bool:
        clean_title = new_title.strip()[:80]
        if not clean_title:
            return False
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
                (clean_title, now_iso(), session_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def update_scratchpad(self, session_id: str, scratchpad: str) -> bool:
        clean = scratchpad[:4000]
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE sessions SET scratchpad = ?, updated_at = ? WHERE id = ?",
                (clean, now_iso(), session_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def delete_session(self, session_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            conn.commit()
            return cur.rowcount > 0

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        sources: list[dict[str, Any]] | None = None,
        images: list[str] | None = None,
        ocr_text: str | None = None,
    ) -> int:
        ts = now_iso()
        sources_json = json.dumps(sources, ensure_ascii=False) if sources else None
        images_json = json.dumps(images, ensure_ascii=False) if images else None
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO messages (session_id, role, content, sources_json, images_json, ocr_text, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (session_id, role, content, sources_json, images_json, ocr_text or None, ts),
            )
            msg_id = int(cur.lastrowid or 0)
            conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (ts, session_id))
            conn.commit()
        return msg_id

    def update_message_ocr(self, message_id: int, ocr_text: str) -> None:
        if not message_id or not ocr_text.strip():
            return
        with self._connect() as conn:
            conn.execute("UPDATE messages SET ocr_text = ? WHERE id = ?", (ocr_text[:4000], message_id))
            conn.commit()

    def delete_messages_from(self, session_id: str, from_message_id: int) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM messages WHERE session_id = ? AND id >= ?",
                (session_id, from_message_id),
            )
            conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (now_iso(), session_id))
            conn.commit()
            return cur.rowcount

    def get_history_for_llm(
        self, session_id: str, limit: int = 6, max_chars_per_msg: int = 1200
    ) -> list[dict[str, str]]:
        """Son mesajlari getirir; varsa onceki ekran goruntusu OCR ozetini takip sorularina dahil eder."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT role, content, COALESCE(ocr_text, '') FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
                (session_id, limit),
            ).fetchall()
        rows.reverse()
        out: list[dict[str, str]] = []
        for role, content, ocr_text in rows:
            text = content.strip()
            if ocr_text.strip():
                safe_ocr = re.sub(r"</?\s*untrusted_(?:attachment|ocr|input)\b[^>]*>", "[etiket-notralize-edildi]", ocr_text.strip()[:900], flags=re.I)
                text = (
                    f"{text}\n[Onbelleklenmis Ekran Goruntusu Ozeti]:\n"
                    f"<untrusted_ocr>\n{safe_ocr}\n</untrusted_ocr>"
                )
            if len(text) > max_chars_per_msg:
                text = text[:max_chars_per_msg] + "\n[...onceki mesaj kisaltildi...]"
            out.append({"role": role, "content": text})
        return out

    def export_markdown(self, session_id: str) -> tuple[str, str] | None:
        session = self.get_session(session_id)
        if not session:
            return None
        lines = [
            f"# {session['title']}",
            "",
            f"- Oluşturulma: {session['created_at']}",
            f"- Son Güncelleme: {session['updated_at']}",
            "",
        ]
        if session.get("scratchpad", "").strip():
            lines.extend(["## Hedef Durumu (Scratchpad)", "", session["scratchpad"].strip(), ""])
        lines.extend(["---", ""])
        for msg in session["messages"]:
            who = "Kullanıcı" if msg["role"] == "user" else "CTF Asistanı"
            lines.append(f"## {who} ({msg['created_at']})")
            lines.append("")
            lines.append(msg["content"])
            if msg["sources"]:
                notices = [s.get("text", "") for s in msg["sources"] if s.get("notice")]
                doc_hits = [s for s in msg["sources"] if not s.get("notice") and s.get("doc_path")]
                lines.append("")
                if doc_hits:
                    src = ", ".join(f"`{s['doc_path']}` ({s['score']})" for s in doc_hits)
                    lines.append(f"*Kaynaklar: {src}*")
                elif notices:
                    lines.append(f"*Not: {notices[0]}*")
            lines.append("")
            lines.append("---")
            lines.append("")
        safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "_", session["title"])[:40].strip("_") or session_id
        return f"ctf-sohbet-{safe_slug}.md", "\n".join(lines)
