#!/usr/bin/env python3
"""
Yerel CTF & Siber Guvenlik RAG Asistani — Giris Noktasi (CLI & Web UI)
Moduler sifir-bagimlilikli mimari: core/ (config, db, rag, providers), server/http_api.py, ui/index.html
"""

from __future__ import annotations

import argparse
import sys
from typing import Any

from core.config import (
    DEFAULT_CHAT_MODEL,
    DEFAULT_EMBED_MODEL,
    DEFAULT_VISION_MODEL,
)
from core.db import ChatStore
from core.providers import stream_assistant
from core.rag import LocalRAGStore
from server.http_api import run_web_server


def run_cli(store: LocalRAGStore, chat_store: ChatStore, model: str, embed_model: str) -> None:
    print("=== Yerel CTF RAG Asistani ===")
    print(f"Model: {model} | Embedding: {embed_model}")
    print("Komutlar: /new (yeni sohbet), /reindex (notlari guncelle), /sources (dosyalari listele), /quit\n")
    session = chat_store.create_session("Terminal Sohbeti")

    while True:
        try:
            q = input("Sen > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nCikiliyor...")
            break
        if not q:
            continue
        if q == "/quit":
            break
        if q == "/new":
            session = chat_store.create_session("Terminal Sohbeti")
            print(f"Yeni sohbet baslatildi ({session['id']}).\n")
            continue
        if q == "/sources":
            for d in store.list_documents():
                print(f"  - {d}")
            print()
            continue
        if q == "/reindex":
            stats = store.index_knowledge(embed_model=embed_model, force=True)
            print(f"Indeks guncellendi: {stats}\n")
            continue

        try:
            history = chat_store.get_history_for_llm(session["id"], limit=6)
            chat_store.add_message(session["id"], "user", q)
            parts: list[str] = []
            sources: list[dict[str, Any]] = []
            started = False
            for evt in stream_assistant(store, q, history, model=model, embed_model=embed_model):
                if evt["type"] == "status" and not started:
                    print(f"[{evt['text']}]", end="\r", flush=True)
                elif evt["type"] == "sources":
                    sources = evt["sources"]
                elif evt["type"] == "token":
                    if not started:
                        print(" " * 60, end="\r")
                        print("\nAsistan >")
                        started = True
                    print(evt["text"], end="", flush=True)
                    parts.append(evt["text"])
            print("\n")
            if sources:
                doc_hits = [h for h in sources if not h.get("notice") and h.get("doc_path")]
                notices = [h.get("text", "") for h in sources if h.get("notice")]
                if doc_hits:
                    src = ", ".join(f"{h['doc_path']} ({h['score']})" for h in doc_hits)
                    print(f"[Kaynaklar: {src}]\n")
                elif notices:
                    print(f"[Not: {notices[0]}]\n")
            answer = "".join(parts).strip()
            if answer:
                chat_store.add_message(session["id"], "assistant", answer, sources=sources)
        except Exception as exc:
            print(f"\nHata: {exc}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Yerel CTF & Siber Guvenlik RAG Asistani")
    parser.add_argument("--model", default=DEFAULT_CHAT_MODEL, help="Ollama sohbet modeli (varsayilan: ctf-tutor)")
    parser.add_argument("--vision-model", default=DEFAULT_VISION_MODEL, help="Ollama gorsel modeli (varsayilan: ctf-vision)")
    parser.add_argument("--embed-model", default=DEFAULT_EMBED_MODEL, help="Ollama embedding modeli")
    parser.add_argument("--index-only", action="store_true", help="Sadece bilgi bankasini indeksle ve cik")
    parser.add_argument("--force-reindex", action="store_true", help="Tum dosyalari bastan indeksle")
    parser.add_argument("--ask", help="Tek seferlik soru sor ve cik")
    parser.add_argument("--web", action="store_true", help="Yerel web arayuzunu baslat")
    parser.add_argument("--host", default="127.0.0.1", help="Web sunucu adresi")
    parser.add_argument("--port", type=int, default=8765, help="Web sunucu portu")
    args = parser.parse_args()

    store = LocalRAGStore()
    chat_store = ChatStore()
    stats = store.index_knowledge(embed_model=args.embed_model, force=args.force_reindex)
    print(
        f"[RAG] Toplam {stats['total_docs']} dosya, {stats['total_chunks']} parca hazir "
        f"(yeni/guncellenen dosya: {stats['updated_files']}, embed: {stats['embedded_chunks']})."
    )

    if args.index_only:
        return 0

    if args.ask:
        sources: list[dict[str, Any]] = []
        for evt in stream_assistant(store, args.ask, [], model=args.model, embed_model=args.embed_model):
            if evt["type"] == "sources":
                sources = evt["sources"]
            elif evt["type"] == "token":
                print(evt["text"], end="", flush=True)
        print()
        if sources:
            print("\nKaynaklar:", ", ".join(f"{h['doc_path']} ({h['score']})" for h in sources))
        return 0

    if args.web:
        run_web_server(store, chat_store, args.model, args.vision_model, args.embed_model, args.host, args.port)
        return 0

    run_cli(store, chat_store, args.model, args.embed_model)
    return 0


if __name__ == "__main__":
    sys.exit(main())
