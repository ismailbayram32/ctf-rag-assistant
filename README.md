# Local CTF & Cybersecurity RAG Assistant

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20Only)-brightgreen)
![Ollama](https://img.shields.io/badge/Runtime-Ollama-black)
![Tests](https://img.shields.io/badge/Tests-14%20Unit%20Tests%20Passing-success)
[![Security & RAG Tests](https://github.com/ismailbayram32/ctf-rag-assistant/actions/workflows/test.yml/badge.svg)](https://github.com/ismailbayram32/ctf-rag-assistant/actions/workflows/test.yml)
![License](https://img.shields.io/badge/License-MIT-yellow)

A **100% offline, zero-dependency** modular local AI assistant built purely on Python's standard library and Ollama, tailored for **CTF (Capture The Flag)** learning, static code review, reverse engineering, forensics, binary exploitation, cryptography, and authorized security assessments.

Optimized specifically for consumer **8 GB VRAM GPUs (e.g., RTX 4060)** to run at **100% GPU speed (~43–71 tok/s)** with multilingual hybrid RAG, 2-stage vision-to-RAG screenshot analysis, OCR follow-up caching, hardened localhost security, and persistent SQLite WAL chat history.

---

## Key Features

- **Zero External Python Packages & Modular Layout:** Built purely on Python stdlib (`http.server`, `sqlite3`, `urllib.request`, `json`, `math`, `hmac`, `secrets`) organized cleanly into `core/`, `server/`, `ui/`, and `tests/`. No `pip install` or C++ toolchains required.
- **100% GPU Speed on 8 GB VRAM:**
  - **Text / Code / Terminal (`ctf-tutor` — `qwen3:8b`):** ~43.5 tok/s, 8192 context window, anti-loop tuned with collapsible live **Deep Thinking (`Düşünme`)** enabled by default.
  - **Screenshot / Vision (`ctf-vision` — `gemma3:4b`):** ~70.9 tok/s, auto-routed on `Ctrl+V` / drag-and-drop screenshots.
  - **2-Stage `Görsel→RAG` + OCR Follow-up Cache:** Optionally extracts structured OCR/terminal output via `ctf-vision`, queries the RAG knowledge base, and answers with `ctf-tutor`. Extracted OCR text is cached in SQLite (`messages.ocr_text`) so follow-up questions reuse `ctf-tutor` without swapping VRAM back to `ctf-vision`.
  - **Multilingual CPU Embedding (`paraphrase-multilingual`):** Runs on CPU (`num_gpu: 0`) so 100% of GPU VRAM remains dedicated to the active LLM.
  - **Optional Hybrid Cloud Mode (`Gemini API`):** Switch anytime in the composer toolbar between offline Ollama and your own Gemini API key (`GEMINI_API_KEY` env var takes priority over `settings.json`), with live model discovery.
- **Code-Block-Aware Hybrid RAG:**
  - Markdown-aware chunker preserves `[doc > H1 > H2 > H3]` heading breadcrumbs and **never splits fenced code blocks** (` ```...``` `).
  - In-memory vector cache + hybrid semantic (`0.72`) and stem-aware keyword (`0.28`) scoring across **8 CTF domains** (Web, Mobile MASVS/MASTG, Reversing, Forensics/Stego, Network, Pwn, Crypto, PrivEsc).
  - Clickable **Source Cards** under every RAG-backed response and a review/edit **CTF Knowledge Card** workflow before saving chats back into `knowledge/`.
- **Hardened Localhost Security:**
  - Per-launch random **CSP `nonce`** (`script-src 'self' 'nonce-...'` — no `'unsafe-inline'` for scripts), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cross-Origin-Resource-Policy: same-origin`, and no `Access-Control-Allow-Origin`.
  - Strict `Host` allowlist (DNS Rebinding defense), `Sec-Fetch-Site: cross-site` blocking on `GET /api/*`, and `Origin` + constant-time `X-CSRF-Token` validation on all mutations (`POST`/`PUT`/`PATCH`/`DELETE`).
  - **Path Traversal & Active-Content Defenses:** `Path.resolve().is_relative_to(...)` enforcement on `knowledge/` writes and `/uploads/` serving, plus strict **PNG/JPEG/WebP allowlist + magic-byte validation** (SVG and spoofed payloads rejected with `400`/`403`).
  - **Indirect Prompt Injection Delimiters:** Attached files (`.log`, `.php`, `.js`, `.nmap`) and cached OCR outputs are isolated inside explicit `<untrusted_attachment>` and `<untrusted_ocr>` boundary tags with a data-only system rule.
  - Strict HTML escaping before Markdown rendering + `http://`/`https://`-only link scheme enforcement (`javascript:`/`data:` blocked).
  - **Thread-Safe Concurrency:** Multi-threaded `ThreadingHTTPServer`, SQLite `WAL` mode (`busy_timeout=5000`), and `threading.RLock`-protected in-memory vector cache (`math.sumprod` accelerated).
- **CTF Workflow & UX:**
  - Auto-updating, bounded **CTF Target Scratchpad (`Hedef`)** that extracts target IPs, URLs, open ports, credentials, and findings from text and screenshots (and prunes disproven hypotheses).
  - Live **Context Token Meter** (`~X.Xk / 8.1k token`) and smart head+tail trimming for attached `.nmap`, `.py`, `.c`, `.log`, `.json`, `.xml` files.
  - Background per-session streaming (switching or deleting other chats never aborts active generation), smart scroll lock (`↓ En Alta İn`), inline **Edit (`✎`)**, **Regenerate (`↻`)**, automatic smart chat titles, and one-click **Unload VRAM (`VRAM Boşalt`)**.

---

## Architecture

```mermaid
flowchart LR
    UI["Browser SPA (ui/index.html)<br/>CSP Nonce · Token Meter · Markdown"] <-->|"NDJSON Stream / REST<br/>Host · Origin · CSRF · Sec-Fetch-Site"| API["server/http_api.py<br/>ThreadingHTTPServer"]
    API <--> DB["core/db.py (chats.db)<br/>SQLite WAL · Scratchpad · OCR Cache"]
    API <--> RAG["core/rag.py (rag_index.db)<br/>RLock Cache · math.sumprod Hybrid"]
    RAG -->|"num_gpu: 0 (CPU)"| EMB["Ollama /api/embed<br/>paraphrase-multilingual (~41 ms)"]
    API <--> PROV["core/providers.py<br/>2-Stage Vision->RAG · Untrusted Framing"]
    PROV -->|"100% GPU (~43.5 tok/s)"| TUTOR["Ollama ctf-tutor<br/>qwen3:8b (8192 ctx)"]
    PROV -->|"100% GPU (~70.9 tok/s)"| VIS["Ollama ctf-vision<br/>gemma3:4b (OCR / Vision)"]
    PROV -.->|"Optional Cloud<br/>GEMINI_API_KEY"| GEM["Gemini API<br/>gemini-4-* / 2.5-*"]
```

```text
ctf-rag-assistant/
├── .github/workflows/test.yml    # GitHub Actions CI (Python 3.11 & 3.13, -W error)
├── rag_assistant.py              # Thin CLI & Web entrypoint (zero external deps)
├── core/
│   ├── config.py                 # Paths, OLLAMA_HOST normalization, GEMINI_API_KEY env priority
│   ├── db.py                     # SQLite WAL ChatStore (sessions, scratchpad, ocr_text cache)
│   ├── rag.py                    # Code-block-aware chunker, RLock cache & math.sumprod hybrid RAG
│   └── providers.py              # Ollama / Gemini streaming, PNG/JPEG/WebP magic-byte guard, OCR
├── server/
│   └── http_api.py               # Hardened ThreadingHTTPServer (CSP nonce, CSRF, path guards)
├── ui/
│   └── index.html                # Single-file SPA with CSP nonce, token meter, untrusted tags
├── tests/
│   └── test_security_and_rag.py  # 14 stdlib unittest security, path, thread-safety & RAG tests
├── eval_rag.py                   # 28-query CTF RAG benchmark (Hit@K, MRR, Embed vs Scan ms)
├── fetch_knowledge.py            # Curated OWASP + HackTricks sparse-checkout fetcher
├── knowledge/                    # 9 starter CTF guides + optional fetched packs (gitignored)
├── Modelfile / Modelfile.vision  # Custom Ollama model specs (qwen3:8b & gemma3:4b)
├── setup.ps1 / start-web.bat     # Windows setup & one-click launchers
└── setup.sh  / start-web.sh      # Linux / Kali / VM-to-Host launchers
```

---

## Evaluation & Verification

### Security & RAG Unit Tests (`unittest` + GitHub Actions CI)
Run locally with warnings treated as errors (also automated via [`.github/workflows/test.yml`](.github/workflows/test.yml) on Python 3.11 and 3.13):
```bash
python3 -W error -m unittest discover -s tests -v
```
Covers (**14/14 passing**): CSP `nonce` enforcement, `Host` DNS-rebinding rejection (`403`), `Sec-Fetch-Site: cross-site` blocking (`403`), `Origin` + `X-CSRF-Token` mutation checks (`403`), `knowledge/` & `uploads/` path-traversal blocking, SVG & spoofed magic-byte rejection, Markdown `javascript:`/`data:` link blocking, `<untrusted_attachment>`/`<untrusted_ocr>` delimiters, `GEMINI_API_KEY` env-var priority, SQLite `WAL` mode, OCR follow-up cache injection, `RLock` concurrent cache thread-safety, and fenced code-block chunk integrity.

### RAG Retrieval Benchmark (`eval_rag.py`)
Measured on the full curated knowledge base (**232 Markdown documents / 4,891 code-aware chunks**, CPU `paraphrase-multilingual` embeddings + `math.sumprod` in-memory cosine scan, 28 realistic Turkish/English CTF queries across all 8 categories):

| Metric | Result |
| :--- | :--- |
| **Hit@1** | **85.7%** (24 / 28) |
| **Hit@3 / Hit@5** | **85.7%** (24 / 28) |
| **MRR** | **0.8571** |
| **Average Total Query Latency** | **~103.8 ms/query** (median **105.1 ms**) |
| **↳ CPU Embedding (`paraphrase-multilingual`)** | **33.5 ms/query** |
| **↳ In-Memory Cosine + Keyword Scan (4,886 chunks)** | **70.3 ms/query** (`math.sumprod`) |

> **Precision vs. Recall Threshold Note:** Hybrid weights (`0.72` semantic + `0.28` keyword) are paired with a strict **`min_score = 0.50`** cutoff plus a zero-keyword-overlap guard (`sem_score >= 0.70`) to prevent weak off-topic chunks from hijacking general chat turns (verified during live testing: lowering the threshold to `0.45` increased `Hit@5` to `92.9%` on this 28-query dev set but allowed noisy `0.458` matches on broad prompts). The 4 below-threshold misses cleanly prefer falling back to the LLM's own knowledge over injecting irrelevant documents.

```bash
python3 eval_rag.py --verbose
```

---

## Quickstart

### Prerequisites
- **Python 3.10+**
- **Ollama** (installed automatically by `setup.ps1` on Windows, or from [ollama.com](https://ollama.com))
- Recommended: **8 GB+ VRAM GPU** (also runs on CPU / Apple Silicon)

### 1. Clone & Setup Models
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

### 2. (Optional) Populate Curated OWASP & HackTricks Knowledge Base
The repository includes 9 starter CTF guides in `knowledge/`. To pull curated open-source references from **OWASP CheatSheetSeries**, **OWASP WSTG**, **OWASP MASTG**, and selected **HackTricks** categories (**Reversing, Forensics/Stego, Web/Network, Pwn, Crypto, PrivEsc** — 232 total documents):
```bash
python3 fetch_knowledge.py
python3 rag_assistant.py --index-only
```

### 3. Launch
- **Windows Web UI:** Double-click `start-web.bat` (auto-starts Ollama with Flash Attention + Q8 KV Cache and opens `http://127.0.0.1:8765`).
- **Windows CLI:** Double-click `start-cli.bat`.
- **Linux / Kali Web UI:** `./start-web.sh` (or `python3 rag_assistant.py --web`).

### Running from a Kali / Linux VM Using the Windows Host GPU
If you solve CTFs inside a Linux/Kali VM while your GPU runs Ollama on the Windows host:
1. On the Windows host, set `OLLAMA_HOST=0.0.0.0:11434` (restricted to your host-only/LAN firewall interface) and start Ollama.
2. Inside the Kali VM, point the assistant to the host's Ollama endpoint:
   ```bash
   OLLAMA_HOST=http://<WINDOWS_HOST_IP>:11434 ./start-web.sh
   ```

---

## Configuration & Environment Variables

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `OLLAMA_HOST` | `http://127.0.0.1:11434` | Local or remote Ollama server URL (`host:port` is auto-normalized) |
| `GEMINI_API_KEY` | *(unset)* | Optional Gemini API key — takes priority over `settings.json` |
| `CTF_MODEL` | `ctf-tutor` | Default text/code model |
| `CTF_VISION_MODEL` | `ctf-vision` | Default vision/OCR model |
| `CTF_EMBED_MODEL` | `paraphrase-multilingual` | CPU embedding model for RAG |
| `GEMINI_MODEL` | `gemini-4-hydrogen` | Default cloud model when Gemini mode is selected |

---

## Credits & License Separation

The **MIT License** in [LICENSE](LICENSE) applies strictly to this repository's source code (`rag_assistant.py`, `core/`, `server/`, `ui/`, `tests/`, `eval_rag.py`, `fetch_knowledge.py`, scripts, `Modelfile`s) and the 9 original starter guides included in `knowledge/`.

When you run `fetch_knowledge.py`, optional third-party study materials are downloaded directly from their upstream repositories into gitignored subfolders and remain governed by their respective upstream licenses:
- [OWASP Cheat Sheet Series](https://github.com/OWASP/CheatSheetSeries) (CC BY-SA 4.0)
- [OWASP Web Security Testing Guide (WSTG)](https://github.com/OWASP/wstg) (CC BY-SA 4.0)
- [OWASP Mobile Application Security Testing Guide (MASTG)](https://github.com/OWASP/owasp-mastg) (CC BY-SA 4.0)
- [HackTricks](https://github.com/HackTricks-wiki/hacktricks) (see upstream repository license)

---

## Disclaimer

This tool is built strictly for **educational purposes, Capture The Flag (CTF) competitions, defensive code review, and authorized security assessments** on systems you own or have explicit written permission to test.

## License

MIT License — see [LICENSE](LICENSE).
