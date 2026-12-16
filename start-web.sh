#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

export OLLAMA_FLASH_ATTENTION="${OLLAMA_FLASH_ATTENTION:-1}"
export OLLAMA_KV_CACHE_TYPE="${OLLAMA_KV_CACHE_TYPE:-q8_0}"

OLLAMA_TARGET="${OLLAMA_HOST:-http://127.0.0.1:11434}"
case "$OLLAMA_TARGET" in
    http://*|https://*) ;;
    *) OLLAMA_TARGET="http://${OLLAMA_TARGET}" ;;
esac
OLLAMA_TARGET="${OLLAMA_TARGET%/}"

if command -v curl >/dev/null 2>&1; then
    if ! curl -fsS --max-time 2 "${OLLAMA_TARGET}/" >/dev/null 2>&1; then
        if [[ "$OLLAMA_TARGET" == http://127.0.0.1* || "$OLLAMA_TARGET" == http://localhost* ]]; then
            if command -v ollama >/dev/null 2>&1; then
                echo "[Bilgi] Yerel Ollama servisi baslatiliyor..."
                nohup ollama serve >/tmp/ollama-ctf-rag.log 2>&1 &
                sleep 2
            else
                echo "[Uyari] Yerel Ollama bulunamadi. Uzak host kullanmak icin:"
                echo "        OLLAMA_HOST=http://<WINDOWS_HOST_IP>:11434 ./start-web.sh"
            fi
        else
            echo "[Uyari] Uzak Ollama sunucusuna erisilemedi: ${OLLAMA_TARGET}"
            echo "        Host makinede OLLAMA_HOST=0.0.0.0:11434 ile Ollama'nin acik oldugundan emin olun."
        fi
    fi
fi

echo "Yerel CTF RAG Asistani baslatiliyor (Ollama: ${OLLAMA_TARGET})..."
exec python3 rag_assistant.py --web "$@"
