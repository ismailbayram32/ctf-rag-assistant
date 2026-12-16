"""Kod-korumali Markdown parcalayici ve bellek ici onbellekli hibrit SQLite RAG motoru."""

from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
import threading
import urllib.error
import urllib.request
from typing import Any, Iterator

from core.config import DB_PATH, DEFAULT_EMBED_MODEL, KNOWLEDGE_DIR, OLLAMA_URL, TR_MAP


def ollama_post(endpoint: str, payload: dict[str, Any], timeout: int = 180) -> dict[str, Any]:
    url = f"{OLLAMA_URL}{endpoint}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Ollama sunucusuna baglanilamadi ({url}). Ollama calisiyor mu? Hata: {exc}"
        ) from exc


def get_embeddings_batch(texts: list[str], embed_model: str = DEFAULT_EMBED_MODEL) -> list[list[float]] | None:
    if not texts:
        return []
    try:
        res = ollama_post(
            "/api/embed",
            {"model": embed_model, "input": texts, "options": {"num_gpu": 0}},
            timeout=120,
        )
        embeddings = res.get("embeddings")
        if isinstance(embeddings, list) and len(embeddings) == len(texts):
            return embeddings
        print(f"[RAG Uyari] Beklenmeyen embed yaniti: {list(res.keys())}", file=sys.stderr)
    except Exception as exc:
        print(f"[RAG Uyari] Embedding alinamadi ({embed_model}): {exc}", file=sys.stderr)
        return None
    return None


def get_embedding(text: str, embed_model: str = DEFAULT_EMBED_MODEL) -> list[float] | None:
    batch = get_embeddings_batch([text], embed_model=embed_model)
    return batch[0] if batch else None


_SUMPROD = getattr(math, "sumprod", None)


def cosine_similarity(a: list[float], b: list[float], na: float | None = None, nb: float | None = None) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = _SUMPROD(a, b) if _SUMPROD is not None else sum(x * y for x, y in zip(a, b))
    if na is None:
        na = math.sqrt(_SUMPROD(a, a) if _SUMPROD is not None else sum(x * x for x in a))
    if nb is None:
        nb = math.sqrt(_SUMPROD(b, b) if _SUMPROD is not None else sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


TR_TECH_EXPANSIONS: tuple[tuple[str, str], ...] = (
    (r"\b(yatay hareket|farkli cihaz|diger cihaz|baska cihaz|ic ag|alt ag|tunel|pivoting)", "pivoting proxychains ip neigh ssh"),
    (r"\b(yetki yukseltme|privesc)", "privesc suid gtfobins"),
    (r"\b(tersine muhendislik)", "reversing ghidra objdump"),
    (r"\b(adli bilisim|ag trafigi)", "forensics pcap tshark"),
    (r"\b(bellek tasmasi|tampon tasmasi)", "pwn rop checksec"),
    (r"\b(steganografi|gizli veri)", "stego zsteg exiftool"),
)


def extract_expansion_terms(query: str) -> str:
    """Turkce teknik/CTF sorgulari icin yalnizca yuksek secici eslenik terimleri dondurur."""
    norm = query.translate(TR_MAP).lower()
    extras: list[str] = []
    for pat, terms in TR_TECH_EXPANSIONS:
        if re.search(pat, norm):
            extras.append(terms)
    return " ".join(extras)


def expand_technical_query(query: str) -> str:
    extras = extract_expansion_terms(query)
    return f"{query} ({extras})" if extras else query


def tokenize(text: str) -> set[str]:
    norm = text.translate(TR_MAP).lower()
    raw_tokens = re.findall(r"[a-z0-9_./-]{2,}", norm)
    out: set[str] = set()
    for tok in raw_tokens:
        out.add(tok)
        if len(tok) >= 6:
            out.add(tok[:5])
    return out


def chunk_markdown(text: str, doc_label: str = "", max_chars: int = 950) -> list[str]:
    """Kod bloklarini ve tablolari asla bolmeyen, baslik hiyerarsisini koruyan Markdown parcalayici."""
    lines = text.replace("\r\n", "\n").splitlines()
    h1 = h2 = h3 = ""

    def breadcrumb() -> str:
        parts = [p for p in (doc_label, h1, h2, h3) if p]
        return f"[{' > '.join(parts)}]\n" if parts else ""

    blocks: list[tuple[str, str]] = []
    buf: list[str] = []
    in_code = False
    code_fence = ""

    def flush_buf() -> None:
        nonlocal buf
        joined = "\n".join(buf).strip()
        if joined:
            blocks.append((breadcrumb(), joined))
        buf = []

    for line in lines:
        stripped = line.strip()
        if in_code:
            buf.append(line)
            if stripped.startswith(code_fence) and len(stripped) >= len(code_fence):
                in_code = False
                code_fence = ""
                flush_buf()
            continue

        m_fence = re.match(r"^(`{3,}|~{3,})", stripped)
        if m_fence:
            flush_buf()
            in_code = True
            code_fence = m_fence.group(1)
            buf.append(line)
            continue

        m_head = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if m_head:
            flush_buf()
            lvl = len(m_head.group(1))
            title = m_head.group(2).strip()
            if lvl == 1:
                h1, h2, h3 = title, "", ""
            elif lvl == 2:
                h2, h3 = title, ""
            else:
                h3 = title
            blocks.append((breadcrumb(), stripped))
            continue

        if not stripped:
            flush_buf()
            continue

        buf.append(line)
    flush_buf()

    chunks: list[str] = []
    cur_bc = ""
    cur_parts: list[str] = []
    cur_len = 0

    def flush_chunk() -> None:
        nonlocal cur_parts, cur_len
        if not cur_parts:
            return
        body = "\n\n".join(cur_parts).strip()
        if body:
            chunks.append(f"{cur_bc}{body}" if cur_bc else body)
        cur_parts = []
        cur_len = 0

    for bc, blk in blocks:
        is_atomic_code = blk.startswith(("```", "~~~"))
        if cur_parts and (bc != cur_bc or cur_len + len(blk) + 2 > max_chars):
            flush_chunk()
        if not cur_parts:
            cur_bc = bc
        if len(blk) > max_chars and not is_atomic_code:
            flush_chunk()
            sub_buf: list[str] = []
            sub_len = 0
            for ln in blk.splitlines():
                if sub_buf and sub_len + len(ln) + 1 > max_chars:
                    chunks.append(f"{bc}" + "\n".join(sub_buf))
                    sub_buf = []
                    sub_len = 0
                sub_buf.append(ln)
                sub_len += len(ln) + 1
            if sub_buf:
                chunks.append(f"{bc}" + "\n".join(sub_buf))
            continue
        cur_parts.append(blk)
        cur_len += len(blk) + 2
    flush_chunk()
    return chunks


class LocalRAGStore:
    def __init__(self, db_path: Path = DB_PATH, knowledge_dir: Path = KNOWLEDGE_DIR):
        self.db_path = db_path
        self.knowledge_dir = knowledge_dir
        self.knowledge_dir.mkdir(parents=True, exist_ok=True)
        self._cache_lock = threading.RLock()
        self._cache: list[tuple[str, int, str, set[str], list[float] | None, float]] | None = None
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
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
                CREATE TABLE IF NOT EXISTS documents (
                    path TEXT PRIMARY KEY,
                    sha256 TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    doc_path TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    embedding TEXT
                )
                """
            )
            conn.commit()

    def index_knowledge(self, embed_model: str = DEFAULT_EMBED_MODEL, force: bool = False) -> dict[str, int]:
        files = sorted(
            p
            for p in self.knowledge_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in {".md", ".txt"}
        )
        existing_paths = {str(p.relative_to(self.knowledge_dir)).replace("\\", "/") for p in files}
        indexed_files = 0
        total_chunks = 0
        embedded_chunks = 0

        with self._connect() as conn:
            rows = conn.execute("SELECT path, sha256 FROM documents").fetchall()
            stored = {r[0]: r[1] for r in rows}
            for old_path in set(stored.keys()) - existing_paths:
                conn.execute("DELETE FROM chunks WHERE doc_path = ?", (old_path,))
                conn.execute("DELETE FROM documents WHERE path = ?", (old_path,))

            embed_available = True
            pending_files = []
            for file_path in files:
                rel = str(file_path.relative_to(self.knowledge_dir)).replace("\\", "/")
                raw = file_path.read_text(encoding="utf-8", errors="replace")
                digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
                if not force and stored.get(rel) == digest:
                    continue
                pending_files.append((rel, raw, digest))

            total_pending = len(pending_files)
            for f_idx, (rel, raw, digest) in enumerate(pending_files, 1):
                conn.execute("DELETE FROM chunks WHERE doc_path = ?", (rel,))
                parts = chunk_markdown(raw, doc_label=rel)
                vectors: list[list[float] | None] = [None] * len(parts)
                if embed_available and parts:
                    batch_size = 32
                    for b_start in range(0, len(parts), batch_size):
                        batch = parts[b_start : b_start + batch_size]
                        b_vecs = get_embeddings_batch(batch, embed_model=embed_model)
                        if b_vecs is None:
                            embed_available = False
                            break
                        for offset, vec in enumerate(b_vecs):
                            vectors[b_start + offset] = vec

                for idx, part in enumerate(parts):
                    vec = vectors[idx]
                    if vec is not None:
                        embedded_chunks += 1
                    conn.execute(
                        "INSERT INTO chunks (doc_path, chunk_index, content, embedding) VALUES (?, ?, ?, ?)",
                        (rel, idx, part, json.dumps(vec) if vec is not None else None),
                    )
                    total_chunks += 1

                conn.execute(
                    "INSERT OR REPLACE INTO documents (path, sha256) VALUES (?, ?)",
                    (rel, digest),
                )
                indexed_files += 1
                if total_pending >= 10 and (f_idx % 10 == 0 or f_idx == total_pending):
                    conn.commit()
                    print(f"[RAG] Indeksleniyor: {f_idx}/{total_pending} dosya ({embedded_chunks} vektor)...", flush=True)

            conn.commit()
            all_chunks = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            all_docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]

        with self._cache_lock:
            self._cache = None
        return {
            "updated_files": indexed_files,
            "new_chunks": total_chunks,
            "embedded_chunks": embedded_chunks,
            "total_docs": all_docs,
            "total_chunks": all_chunks,
        }

    def _load_cache(self) -> list[tuple[str, int, str, set[str], list[float] | None, float]]:
        with self._cache_lock:
            if self._cache is not None:
                return self._cache
            with self._connect() as conn:
                rows = conn.execute("SELECT doc_path, chunk_index, content, embedding FROM chunks").fetchall()
            loaded: list[tuple[str, int, str, set[str], list[float] | None, float]] = []
            for doc_path, chunk_index, content, emb_json in rows:
                c_tokens = tokenize(content)
                c_vec: list[float] | None = None
                norm = 0.0
                if emb_json:
                    try:
                        c_vec = json.loads(emb_json)
                        norm = math.sqrt(sum(x * x for x in c_vec))
                    except Exception:
                        c_vec = None
                        norm = 0.0
                loaded.append((doc_path, chunk_index, content, c_tokens, c_vec, norm))
            self._cache = loaded
            return loaded

    def list_documents(self) -> list[str]:
        with self._connect() as conn:
            return [r[0] for r in conn.execute("SELECT path FROM documents ORDER BY path").fetchall()]

    def search(
        self,
        query: str,
        top_k: int = 4,
        embed_model: str = DEFAULT_EMBED_MODEL,
        min_score: float | None = None,
        precomputed_vec: list[float] | None = None,
        use_precomputed: bool = False,
    ) -> list[dict[str, Any]]:
        extras = extract_expansion_terms(query)
        search_query = f"{query} ({extras})" if extras else query
        q_vec = precomputed_vec if use_precomputed else get_embedding(search_query, embed_model=embed_model)
        q_norm = math.sqrt(_SUMPROD(q_vec, q_vec) if _SUMPROD is not None else sum(x * x for x in q_vec)) if q_vec is not None else 0.0
        orig_tokens = tokenize(query)
        q_tokens = orig_tokens | tokenize(extras) if extras else orig_tokens
        denom = max(1, len(orig_tokens))
        cached_rows = self._load_cache()

        scored: list[dict[str, Any]] = []
        threshold = min_score if min_score is not None else (0.50 if q_vec is not None else 0.22)
        for doc_path, chunk_index, content, c_tokens, c_vec, c_norm in cached_rows:
            kw_score = min(1.0, len(q_tokens & c_tokens) / denom) if q_tokens else 0.0

            sem_score = 0.0
            if q_vec is not None and c_vec is not None:
                sem_score = cosine_similarity(q_vec, c_vec, na=q_norm, nb=c_norm)
                score = 0.72 * sem_score + 0.28 * kw_score
                if min_score is None and kw_score == 0.0 and sem_score < 0.70:
                    continue
            else:
                score = kw_score

            if score >= threshold:
                scored.append(
                    {
                        "doc_path": doc_path,
                        "chunk_index": chunk_index,
                        "content": content,
                        "score": round(score, 4),
                    }
                )

        scored.sort(key=lambda item: item["score"], reverse=True)
        selected: list[dict[str, Any]] = []
        per_doc: dict[str, int] = {}
        for item in scored:
            dp = item["doc_path"]
            if per_doc.get(dp, 0) >= 2:
                continue
            per_doc[dp] = per_doc.get(dp, 0) + 1
            selected.append(item)
            if len(selected) >= top_k:
                break
        return selected
