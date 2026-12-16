# 🛡️ Local CTF & Cybersecurity RAG Assistant

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20Only)-brightgreen)
![Ollama](https://img.shields.io/badge/Runtime-Ollama-black)
[![Security & RAG Tests](https://github.com/ismailbayram32/ctf-rag-assistant/actions/workflows/test.yml/badge.svg)](https://github.com/ismailbayram32/ctf-rag-assistant/actions/workflows/test.yml)
![License](https://img.shields.io/badge/License-MIT-yellow)

A **100% offline, zero-dependency** modular AI assistant built purely with **Python's standard library** and **Ollama**, tailored for **CTF (Capture The Flag)** learning, static code review, reverse engineering, forensics, and authorized security assessments.

Optimized for consumer **8 GB VRAM GPUs** (e.g., RTX 4060) to run at **100% GPU speed (~43–71 tok/s)** with multilingual hybrid RAG, screenshot analysis, hardened localhost security, and persistent SQLite chat history.

---

## 🚀 Features

### 🧠 Models & Performance
- **Zero external Python dependencies** (`http.server`, `sqlite3`, `urllib`, `math.sumprod` only)
- **Text & Code (`ctf-tutor` / `qwen3:8b`)** — 100% GPU (~43.5 tok/s), 8192 context, collapsible Deep Thinking mode
- **Vision & OCR (`ctf-vision` / `gemma3:4b`)** — 100% GPU (~70.9 tok/s), auto-routed on pasted screenshots
- **CPU Embeddings (`paraphrase-multilingual`)** — runs on CPU (`num_gpu: 0`) to keep 100% VRAM free for LLMs
- **Optional Gemini API mode** — switch anytime between offline Ollama and cloud Gemini models (`GEMINI_API_KEY` env priority)

### 📚 Hybrid RAG Engine
- Code-block-aware Markdown chunking (never splits fenced code blocks; preserves `[doc > H1 > H2 > H3]` breadcrumbs)
- Thread-safe (`RLock`) in-memory vector cache with `math.sumprod` cosine acceleration
- Covers **8 CTF categories** across 9 starter guides + optional OWASP & HackTricks packs (**232 docs / 4,891 chunks**)
- Transparent source cards under RAG-backed answers + explicit fallback notice when no note matches
- Reviewable **CTF Knowledge Card** workflow before saving chats back into `knowledge/`

### 💻 CTF Workflow & Web UI
- Live NDJSON streaming with background per-session generation and smart scroll lock
- **2-Stage `Görsel→RAG` + OCR cache** — follow-up questions reuse `ctf-tutor` without swapping VRAM
- Auto-updating, bounded **CTF Target Scratchpad (`Hedef`)** for target IPs, ports, and findings
- Drag-and-drop `.nmap`, `.py`, `.c`, `.log`, `.json`, `.xml` attachments with smart trimming & live token meter
- Persistent SQLite `WAL` history (`chats.db`) with inline Edit, Regenerate, Markdown Export, and one-click VRAM unload

### 🔒 Localhost Security
- Per-launch random **CSP `nonce`** (`script-src 'self' 'nonce-...'`), `X-Frame-Options: DENY`, `CORP: same-origin`
- Strict `Host` allowlist (DNS Rebinding), `Sec-Fetch-Site: cross-site` blocking on `GET /api/*`, and `Origin` + `X-CSRF-Token` checks
- Path-traversal protection (`Path.resolve().is_relative_to(...)`) on `knowledge/` and `/uploads/`
- **PNG / JPEG / WebP allowlist + magic-byte validation** (SVG and spoofed payloads rejected)
- HTML escaping + `http://`/`https://`-only Markdown links (`javascript:`/`data:` blocked)
- Indirect prompt injection delimiters (`<untrusted_attachment>`, `<untrusted_ocr>`) with tag-breakout neutralization

---

## 🏗️ Architecture

```mermaid
flowchart LR
    UI["Browser SPA (ui/index.html)<br/>CSP Nonce · Token Meter · Markdown"] <-->|"NDJSON Stream / REST<br/>Host · Origin · CSRF · Sec-Fetch-Site"| API["server/http_api.py<br/>ThreadingHTTPServer"]
    API <--> DB["core/db.py (chats.db)<br/>SQLite WAL · Scratchpad · OCR Cache"]
    API <--> RAG["core/rag.py (rag_index.db)<br/>RLock Cache · math.sumprod Hybrid"]
    RAG -->|"num_gpu: 0 (CPU)"| EMB["Ollama /api/embed<br/>paraphrase-multilingual (~31 ms)"]
    API <--> PROV["core/providers.py<br/>2-Stage Vision->RAG · Untrusted Framing"]
    PROV -->|"100% GPU (~43.5 tok/s)"| TUTOR["Ollama ctf-tutor<br/>qwen3:8b (8192 ctx)"]
    PROV -->|"100% GPU (~70.9 tok/s)"| VIS["Ollama ctf-vision<br/>gemma3:4b (OCR / Vision)"]
    PROV -.->|"Optional Cloud<br/>GEMINI_API_KEY"| GEM["Gemini API<br/>gemini-4-* / 2.5-*"]
```

### 📂 Project Structure
```text
ctf-rag-assistant/
├── .github/workflows/test.yml    # GitHub Actions CI (Python 3.11 & 3.13, -W error)
├── rag_assistant.py              # CLI & Web entrypoint
├── core/
│   ├── config.py                 # Paths, OLLAMA_HOST, GEMINI_API_KEY env priority
│   ├── db.py                     # SQLite WAL ChatStore (sessions, scratchpad, OCR cache)
│   ├── rag.py                    # Code-aware chunker, RLock cache & hybrid RAG engine
│   └── providers.py              # Ollama / Gemini streaming, magic-byte check, 2-stage OCR
├── server/
│   └── http_api.py               # Hardened ThreadingHTTPServer (CSP nonce, CSRF, path guards)
├── ui/
│   └── index.html                # Single-file SPA
├── tests/
│   └── test_security_and_rag.py  # 14 stdlib unittest security, path, concurrency & RAG tests
├── eval_rag.py                   # 28-query CTF RAG benchmark
├── fetch_knowledge.py            # Curated OWASP & HackTricks sparse-checkout fetcher
├── knowledge/                    # 9 starter CTF guides + optional fetched packs (gitignored)
├── Modelfile / Modelfile.vision  # Custom Ollama model specs
├── setup.ps1 / start-web.bat     # Windows setup & launchers
└── setup.sh  / start-web.sh      # Linux / Kali / VM launchers
```

---

## 📊 Benchmarks & Tests

### 🧪 Automated Unit Tests (`14/14 Passing`)
```bash
python3 -W error -m unittest discover -s tests -v
```
Runs automatically via GitHub Actions on Python 3.11 & 3.13, verifying CSP `nonce`, `Host`/`Origin`/`Sec-Fetch-Site`/`X-CSRF-Token` `403` guards, path-traversal blocking, SVG/magic-byte rejection, Markdown XSS safety, untrusted tag-breakout neutralization, `RLock` cache concurrency, SQLite `WAL`, OCR follow-up caching, and code-block chunk integrity.

### 🎯 RAG Retrieval Benchmark (`eval_rag.py`)
Measured across **232 documents / 4,891 chunks** with 28 Turkish/English CTF queries (`min_score = 0.50`):

| Metric | Result |
| :--- | :--- |
| **Hit@1 / Hit@3 / Hit@5** | **85.7%** (24 / 28) |
| **MRR** | **0.8571** |
| **Average Total Latency** | **~86 ms / query** |
| **↳ CPU Embedding (`paraphrase-multilingual`)** | **~31 ms / query** |
| **↳ In-Memory Cosine + Keyword Scan** | **~55 ms / query** (`math.sumprod`) |

> **Threshold Note:** The `0.50` cutoff + zero-keyword guard (`sem_score >= 0.70`) prioritizes precision so off-topic notes never hijack general prompts; when no match clears the threshold, the UI explicitly displays a fallback notice.

---

## ⚡ Quickstart

### Prerequisites
- **Python 3.10+**
- **Ollama** ([ollama.com](https://ollama.com) — auto-installed by `setup.ps1` on Windows)
- **8 GB+ VRAM GPU** recommended (also works on CPU / Apple Silicon)

### 1. Clone & Setup
**Windows (PowerShell):**
```powershell
git clone https://github.com/ismailbayram32/ctf-rag-assistant.git
cd ctf-rag-assistant
.\setup.ps1
```

**Linux / Kali / macOS:**
```bash
git clone https://github.com/ismailbayram32/ctf-rag-assistant.git
cd ctf-rag-assistant
chmod +x setup.sh start-web.sh
./setup.sh
```

### 2. Populate Curated OWASP & HackTricks Pack *(Optional)*
```bash
python3 fetch_knowledge.py
python3 rag_assistant.py --index-only
```

### 3. Launch
- **Windows Web UI:** Double-click `start-web.bat` (opens `http://127.0.0.1:8765`)
- **Windows CLI:** Double-click `start-cli.bat`
- **Linux / Kali Web UI:** `./start-web.sh`
- **Kali VM → Windows Host GPU:**
  ```bash
  OLLAMA_HOST=http://<WINDOWS_HOST_IP>:11434 ./start-web.sh
  ```

---

## ⚙️ Configuration

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `OLLAMA_HOST` | `http://127.0.0.1:11434` | Local or remote Ollama server URL |
| `GEMINI_API_KEY` | *(unset)* | Optional Gemini API key (overrides `settings.json`) |
| `CTF_MODEL` | `ctf-tutor` | Default text/code model |
| `CTF_VISION_MODEL` | `ctf-vision` | Default vision/OCR model |
| `CTF_EMBED_MODEL` | `paraphrase-multilingual` | CPU embedding model |
| `GEMINI_MODEL` | `gemini-4-hydrogen` | Default cloud model |

---

## 📄 Credits, Disclaimer & License

- **Source Code & Starter Guides:** Released under the **MIT License** — see [LICENSE](LICENSE).
- **Third-Party Knowledge Packs:** When running `fetch_knowledge.py`, optional study guides are downloaded directly from upstream repositories into gitignored folders and remain under their respective licenses: [OWASP Cheat Sheet Series](https://github.com/OWASP/CheatSheetSeries) (CC BY-SA 4.0), [OWASP WSTG](https://github.com/OWASP/wstg) (CC BY-SA 4.0), [OWASP MASTG](https://github.com/OWASP/owasp-mastg) (CC BY-SA 4.0), and [HackTricks](https://github.com/HackTricks-wiki/hacktricks).
- **Disclaimer:** Built strictly for **educational purposes, CTF competitions, defensive code review, and authorized security assessments** on systems you own or have explicit written permission to test.
