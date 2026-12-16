"""Guvenlik sikilastirmali (CSP nonce, Host/Origin/Sec-Fetch-Site/CSRF) yerel HTTP & Streaming API sunucusu."""

from __future__ import annotations

import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
from typing import Any

from core.config import (
    SETTINGS_PATH,
    UI_DIR,
    UPLOADS_DIR,
    load_settings,
    mask_key,
    save_settings,
)
from core.db import ChatStore
from core.providers import (
    ask_assistant,
    extract_updated_scratchpad,
    fetch_gemini_models,
    generate_smart_title,
    save_uploaded_images,
    stream_assistant,
    summarize_session_for_rag,
    unload_ollama_models,
)
from core.rag import LocalRAGStore


SAFE_UPLOAD_MIMES: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def resolve_safe_knowledge_path(knowledge_dir: Path, raw_name: str) -> tuple[str, Path] | None:
    """Path traversal'i engelleyerek knowledge/ altinda guvenli .md/.txt yolu dondurur."""
    raw = (raw_name or "").strip()
    if not raw or "\x00" in raw or "/" in raw or "\\" in raw or ".." in raw:
        return None
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", raw).strip(".")
    if not safe_name or ".." in safe_name:
        return None
    if not safe_name.endswith((".md", ".txt")):
        safe_name += ".md"
    stem = safe_name.rsplit(".", 1)[0].strip("._-")
    if not stem:
        return None
    base = knowledge_dir.resolve()
    target = (base / safe_name).resolve()
    if not target.is_relative_to(base):
        return None
    return safe_name, target


def load_ui_html() -> str:
    index_path = UI_DIR / "index.html"
    return index_path.read_text(encoding="utf-8")


def create_web_server(
    store: LocalRAGStore,
    chat_store: ChatStore,
    model: str,
    vision_model: str,
    embed_model: str,
    host: str,
    port: int,
    settings_path: Path | None = None,
    uploads_dir: Path | None = None,
) -> ThreadingHTTPServer:
    cfg_path = settings_path or SETTINGS_PATH
    up_dir = uploads_dir or UPLOADS_DIR

    csrf_token = secrets.token_hex(32)
    csp_nonce = secrets.token_urlsafe(18)
    allowed_hosts = {
        f"{host}:{port}",
        f"127.0.0.1:{port}",
        f"localhost:{port}",
        f"[::1]:{port}",
        host,
        "127.0.0.1",
        "localhost",
    }
    allowed_origins = {
        f"http://{host}:{port}",
        f"http://127.0.0.1:{port}",
        f"http://localhost:{port}",
        f"http://[::1]:{port}",
    }
    csp_header = (
        "default-src 'self'; "
        "img-src 'self' data: blob:; "
        "style-src 'self' 'unsafe-inline'; "
        f"script-src 'self' 'nonce-{csp_nonce}'; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'none'"
    )
    rendered_html_bytes = (
        load_ui_html()
        .replace("__CSRF_TOKEN__", csrf_token)
        .replace("__CSP_NONCE__", csp_nonce)
        .encode("utf-8")
    )

    class Handler(BaseHTTPRequestHandler):
        def _send_security_headers(self) -> None:
            self.send_header("Content-Security-Policy", csp_header)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")

        def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self._send_security_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _verify_host(self) -> bool:
            req_host = (self.headers.get("Host") or "").strip().lower()
            if req_host not in allowed_hosts:
                self._send_json({"error": "Geçersiz Host başlığı (DNS Rebinding koruması)."}, status=403)
                return False
            return True

        def _verify_read_security(self) -> bool:
            if not self._verify_host():
                return False
            fetch_site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
            if fetch_site == "cross-site":
                self._send_json({"error": "Cross-site API okuma isteği engellendi."}, status=403)
                return False
            return True

        def _verify_mutation_security(self) -> bool:
            if not self._verify_read_security():
                return False
            origin = (self.headers.get("Origin") or "").strip().lower()
            if origin and origin not in allowed_origins:
                self._send_json({"error": "Geçersiz Origin başlığı (CSRF koruması)."}, status=403)
                return False
            tok = (self.headers.get("X-CSRF-Token") or "").strip()
            if not tok or not hmac.compare_digest(tok, csrf_token):
                self._send_json({"error": "Geçersiz veya eksik X-CSRF-Token."}, status=403)
                return False
            return True

        def _read_json(self) -> dict[str, Any] | None:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            try:
                return json.loads(body) if body.strip() else {}
            except json.JSONDecodeError:
                self._send_json({"error": "Geçersiz JSON"}, status=400)
                return None

        def do_GET(self) -> None:
            if not self._verify_host():
                return
            if self.path == "/":
                self.send_response(200)
                self._send_security_headers()
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(rendered_html_bytes)))
                self.end_headers()
                self.wfile.write(rendered_html_bytes)
                return

            if not self._verify_read_security():
                return

            if self.path == "/api/status":
                self._send_json(
                    {
                        "model": model,
                        "vision_model": vision_model,
                        "embed_model": embed_model,
                        "documents": store.list_documents(),
                    }
                )
                return

            if self.path == "/api/settings":
                cfg = load_settings(cfg_path)
                self._send_json(
                    {
                        "provider": cfg["provider"],
                        "gemini_model": cfg["gemini_model"],
                        "has_gemini_key": bool(cfg["gemini_api_key"]),
                        "gemini_key_source": cfg.get("gemini_key_source", "none"),
                        "gemini_key_preview": mask_key(cfg["gemini_api_key"]),
                    }
                )
                return

            m_up = re.match(r"^/uploads/([a-zA-Z0-9._-]+)$", self.path)
            if m_up:
                fname = m_up.group(1)
                if ".." in fname:
                    self._send_json({"error": "Geçersiz dosya yolu."}, status=403)
                    return
                ext = Path(fname).suffix.lower()
                mime = SAFE_UPLOAD_MIMES.get(ext)
                if not mime:
                    self._send_json({"error": "Desteklenmeyen dosya türü (yalnızca PNG/JPEG/WebP)."}, status=403)
                    return
                base_up = up_dir.resolve()
                fpath = (base_up / fname).resolve()
                if not fpath.is_relative_to(base_up):
                    self._send_json({"error": "Geçersiz dosya yolu."}, status=403)
                    return
                if not fpath.is_file():
                    self.send_error(404)
                    return
                raw = fpath.read_bytes()
                self.send_response(200)
                self._send_security_headers()
                self.send_header("Content-Type", mime)
                self.send_header("Content-Disposition", "inline")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            if self.path == "/api/sessions":
                self._send_json({"sessions": chat_store.list_sessions()})
                return

            m_exp = re.match(r"^/api/sessions/([a-zA-Z0-9_-]+)/export$", self.path)
            if m_exp:
                exported = chat_store.export_markdown(m_exp.group(1))
                if not exported:
                    self.send_error(404)
                    return
                fname, md_text = exported
                raw = md_text.encode("utf-8")
                self.send_response(200)
                self._send_security_headers()
                self.send_header("Content-Type", "text/markdown; charset=utf-8")
                self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            m_get = re.match(r"^/api/sessions/([a-zA-Z0-9_-]+)$", self.path)
            if m_get:
                session = chat_store.get_session(m_get.group(1))
                if not session:
                    self._send_json({"error": "Sohbet bulunamadı"}, status=404)
                    return
                self._send_json(session)
                return

            self.send_error(404)

        def do_PATCH(self) -> None:
            if not self._verify_mutation_security():
                return
            m_patch = re.match(r"^/api/sessions/([a-zA-Z0-9_-]+)$", self.path)
            if not m_patch:
                self.send_error(404)
                return
            data = self._read_json()
            if data is None:
                return
            ok = chat_store.rename_session(m_patch.group(1), str(data.get("title", "")))
            if not ok:
                self._send_json({"error": "Sohbet güncellenemedi"}, status=400)
                return
            self._send_json({"ok": True})

        def do_PUT(self) -> None:
            if not self._verify_mutation_security():
                return
            m_sp = re.match(r"^/api/sessions/([a-zA-Z0-9_-]+)/scratchpad$", self.path)
            if not m_sp:
                self.send_error(404)
                return
            data = self._read_json()
            if data is None:
                return
            ok = chat_store.update_scratchpad(m_sp.group(1), str(data.get("scratchpad", "")))
            if not ok:
                self._send_json({"error": "Hedef notu güncellenemedi"}, status=404)
                return
            self._send_json({"ok": True})

        def do_DELETE(self) -> None:
            if not self._verify_mutation_security():
                return
            m_del = re.match(r"^/api/sessions/([a-zA-Z0-9_-]+)$", self.path)
            if not m_del:
                self.send_error(404)
                return
            ok = chat_store.delete_session(m_del.group(1))
            if not ok:
                self._send_json({"error": "Sohbet bulunamadı"}, status=404)
                return
            self._send_json({"ok": True})

        def do_POST(self) -> None:
            if not self._verify_mutation_security():
                return
            data = self._read_json()
            if data is None:
                return

            if self.path == "/api/settings":
                cfg = save_settings(data, cfg_path)
                self._send_json(
                    {
                        "ok": True,
                        "provider": cfg["provider"],
                        "gemini_model": cfg["gemini_model"],
                        "has_gemini_key": bool(cfg["gemini_api_key"]),
                        "gemini_key_source": cfg.get("gemini_key_source", "none"),
                        "gemini_key_preview": mask_key(cfg["gemini_api_key"]),
                    }
                )
                return

            if self.path == "/api/gemini_models":
                cfg = load_settings(cfg_path)
                key = str(data.get("gemini_api_key", "")).strip() or cfg["gemini_api_key"]
                try:
                    models = fetch_gemini_models(key)
                    self._send_json({"ok": True, "models": models})
                except Exception as exc:
                    self._send_json({"error": str(exc)}, status=400)
                return

            if self.path == "/api/sessions":
                session = chat_store.create_session(str(data.get("title", "Yeni Sohbet")))
                self._send_json(session)
                return

            m_trunc = re.match(r"^/api/sessions/([a-zA-Z0-9_-]+)/truncate$", self.path)
            if m_trunc:
                from_id = int(data.get("from_message_id", 0))
                if from_id <= 0:
                    self._send_json({"error": "Geçersiz mesaj kimliği"}, status=400)
                    return
                deleted = chat_store.delete_messages_from(m_trunc.group(1), from_id)
                self._send_json({"ok": True, "deleted": deleted})
                return

            m_sum = re.match(r"^/api/sessions/([a-zA-Z0-9_-]+)/summarize_for_rag$", self.path)
            if m_sum:
                ses = chat_store.get_session(m_sum.group(1))
                if not ses:
                    self._send_json({"error": "Sohbet bulunamadı"}, status=404)
                    return
                cfg = load_settings(cfg_path)
                req_prov = str(data.get("provider", cfg["provider"])).strip()
                active_prov = req_prov if req_prov in ("ollama", "gemini") else cfg["provider"]
                try:
                    suggested_name, md_text = summarize_session_for_rag(
                        ses,
                        model=model,
                        provider=active_prov,
                        gemini_api_key=cfg["gemini_api_key"],
                        gemini_model=cfg["gemini_model"],
                    )
                    self._send_json({"ok": True, "suggested_name": suggested_name, "markdown": md_text})
                except Exception as exc:
                    self._send_json({"error": str(exc)}, status=500)
                return

            m_rag = re.match(r"^/api/sessions/([a-zA-Z0-9_-]+)/save_to_rag$", self.path)
            if m_rag:
                exported = chat_store.export_markdown(m_rag.group(1))
                if not exported:
                    self._send_json({"error": "Sohbet bulunamadı"}, status=404)
                    return
                fname, md_text = exported
                resolved = resolve_safe_knowledge_path(store.knowledge_dir, fname)
                if not resolved:
                    self._send_json({"error": "Geçersiz hedef dosya adı."}, status=400)
                    return
                safe_name, target = resolved
                target.write_text(md_text, encoding="utf-8")
                stats = store.index_knowledge(embed_model=embed_model)
                self._send_json({"saved": safe_name, **stats})
                return

            if self.path == "/api/reindex":
                stats = store.index_knowledge(embed_model=embed_model, force=True)
                self._send_json(stats)
                return

            if self.path == "/api/unload":
                unloaded = unload_ollama_models(list(dict.fromkeys([model, vision_model, embed_model])))
                self._send_json({"ok": True, "unloaded": unloaded})
                return

            if self.path == "/api/add_note":
                raw_name = str(data.get("name", "")).strip()
                content = str(data.get("content", "")).strip()
                resolved = resolve_safe_knowledge_path(store.knowledge_dir, raw_name)
                if not resolved or not content:
                    self._send_json(
                        {"error": "Geçersiz dosya adı veya boş içerik (dizin geçişine izin verilmez)."},
                        status=400,
                    )
                    return
                safe_name, target = resolved
                target.write_text(content, encoding="utf-8")
                stats = store.index_knowledge(embed_model=embed_model)
                self._send_json({"saved": safe_name, **stats})
                return

            if self.path == "/api/ask":
                question = str(data.get("question", "")).strip()
                history = data.get("history", [])
                if not question:
                    self._send_json({"error": "Soru boş olamaz."}, status=400)
                    return
                try:
                    answer, hits = ask_assistant(
                        store, question, history, model=model, embed_model=embed_model
                    )
                    self._send_json({"answer": answer, "sources": hits})
                except Exception as exc:
                    self._send_json({"error": str(exc)}, status=500)
                return

            if self.path == "/api/ask_stream":
                question = str(data.get("question", "")).strip()
                session_id = data.get("session_id")
                use_rag = bool(data.get("use_rag", True))
                think = bool(data.get("think", True))
                vision_rag = bool(data.get("vision_rag", False))
                auto_scratchpad = bool(data.get("auto_scratchpad", True))
                cfg = load_settings(cfg_path)
                req_provider = str(data.get("provider", cfg["provider"])).strip()
                active_provider = req_provider if req_provider in ("ollama", "gemini") else cfg["provider"]
                images_payload = data.get("images") or []
                saved_urls, images_meta = save_uploaded_images(images_payload, up_dir)
                if images_payload and not images_meta and not question:
                    self._send_json(
                        {"error": "Yalnızca PNG, JPEG ve WebP görselleri desteklenir (SVG/aktif içerik reddedilir)."},
                        status=400,
                    )
                    return
                if not question and not images_meta:
                    self._send_json({"error": "Soru veya ekran görüntüsü boş olamaz."}, status=400)
                    return
                if not question:
                    question = "Bu ekran görüntüsünü teknik olarak analiz et ve önemli bulguları açıkla."

                if not session_id or chat_store.get_session(str(session_id)) is None:
                    created = chat_store.create_session("Yeni Sohbet")
                    session_id = created["id"]
                else:
                    session_id = str(session_id)

                history = chat_store.get_history_for_llm(session_id, limit=6)
                user_msg_id = chat_store.add_message(session_id, "user", question, images=saved_urls)
                updated_session = chat_store.get_session(session_id)
                active_scratchpad = (updated_session or {}).get("scratchpad", "")

                self.send_response(200)
                self._send_security_headers()
                self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()

                def send_event(evt: dict[str, Any]) -> None:
                    line = (json.dumps(evt, ensure_ascii=False) + "\n").encode("utf-8")
                    self.wfile.write(line)
                    self.wfile.flush()

                collected: list[str] = []
                saved_sources: list[dict[str, Any]] = []
                extracted_ocr = ""
                client_aborted = False
                try:
                    if updated_session:
                        send_event(
                            {
                                "type": "session",
                                "session": {"id": updated_session["id"], "title": updated_session["title"]},
                            }
                        )
                    for evt in stream_assistant(
                        store,
                        question,
                        history,
                        model=model,
                        vision_model=vision_model,
                        embed_model=embed_model,
                        use_rag=use_rag,
                        images_meta=images_meta,
                        think=think,
                        provider=active_provider,
                        gemini_api_key=cfg["gemini_api_key"],
                        gemini_model=cfg["gemini_model"],
                        scratchpad=active_scratchpad,
                        vision_rag=vision_rag,
                    ):
                        if evt["type"] == "ocr_meta":
                            extracted_ocr = evt["text"]
                            continue
                        if evt["type"] == "sources":
                            saved_sources = evt["sources"]
                        elif evt["type"] == "token":
                            collected.append(evt["text"])
                        send_event(evt)
                except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
                    client_aborted = True
                except Exception as exc:
                    try:
                        send_event({"type": "error", "error": str(exc)})
                    except Exception:
                        pass
                finally:
                    answer_text = "".join(collected).strip()
                    if answer_text:
                        chat_store.add_message(session_id, "assistant", answer_text, sources=saved_sources)
                        # Ekran goruntusu OCR/analiz ozetini takip sorularinda vision modeline donmeden kullanmak icin sakla
                        if images_meta:
                            cached_ocr = extracted_ocr or answer_text[:1500]
                            chat_store.update_message_ocr(user_msg_id, cached_ocr)

                        if not client_aborted:
                            hot_model = vision_model if (bool(images_meta) and not vision_rag) else model
                            cur_ses = chat_store.get_session(session_id)
                            if cur_ses and cur_ses["title"] == "Yeni Sohbet":
                                smart_title = generate_smart_title(
                                    question,
                                    answer_text,
                                    model=hot_model,
                                    provider=active_provider,
                                    gemini_api_key=cfg["gemini_api_key"],
                                    gemini_model=cfg["gemini_model"],
                                )
                                if smart_title and smart_title != "Yeni Sohbet":
                                    chat_store.rename_session(session_id, smart_title)
                                    try:
                                        send_event(
                                            {
                                                "type": "session",
                                                "session": {"id": session_id, "title": smart_title},
                                            }
                                        )
                                    except Exception:
                                        pass
                            if auto_scratchpad and cur_ses:
                                new_sp = extract_updated_scratchpad(
                                    current_scratchpad=cur_ses.get("scratchpad", ""),
                                    question=question,
                                    answer=answer_text,
                                    ocr_context=extracted_ocr,
                                    model=hot_model,
                                    provider=active_provider,
                                    gemini_api_key=cfg["gemini_api_key"],
                                    gemini_model=cfg["gemini_model"],
                                )
                                if new_sp:
                                    chat_store.update_scratchpad(session_id, new_sp)
                                    try:
                                        send_event({"type": "scratchpad", "scratchpad": new_sp})
                                    except Exception:
                                        pass
                return

            self.send_error(404)

        def log_message(self, fmt: str, *args: Any) -> None:
            pass

    return ThreadingHTTPServer((host, port), Handler)


def run_web_server(
    store: LocalRAGStore,
    chat_store: ChatStore,
    model: str,
    vision_model: str,
    embed_model: str,
    host: str,
    port: int,
) -> None:
    server = create_web_server(store, chat_store, model, vision_model, embed_model, host, port)
    print(f"Web arayuzu hazir: http://{host}:{port}")
    print(f"Metin modeli: {model} | Gorsel modeli: {vision_model} | Embedding: {embed_model}")
    print(f"Sohbet veritabani: {chat_store.db_path}")
    print("Durdurmak icin Ctrl+C basin.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu kapatiliyor, modeller GPU VRAM'den bosaltiliyor...")
        unload_ollama_models(list(dict.fromkeys([model, vision_model, embed_model])))
        print("Sunucu kapatildi ve VRAM temizlendi.")
