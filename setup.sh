#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

export OLLAMA_FLASH_ATTENTION="${OLLAMA_FLASH_ATTENTION:-1}"
export OLLAMA_KV_CACHE_TYPE="${OLLAMA_KV_CACHE_TYPE:-q8_0}"

echo "1) Ollama kontrol ediliyor..."
if ! command -v ollama >/dev/null 2>&1; then
    echo "[Hata] 'ollama' komutu bulunamadi."
    echo "Linux kurulumu icin: curl -fsSL https://ollama.com/install.sh | sh"
    echo "Veya bir VM icindeyseniz Windows/Linux host'taki Ollama'yi kullanmak icin:"
    echo "  OLLAMA_HOST=http://<HOST_IP>:11434 python3 rag_assistant.py --index-only"
    exit 1
fi

echo "2) Temel modeller indiriliyor (qwen3:8b, gemma3:4b, paraphrase-multilingual)..."
ollama pull qwen3:8b
ollama pull gemma3:4b
ollama pull paraphrase-multilingual

echo "3) Ozel CTF asistan modelleri olusturuluyor (ctf-tutor ve ctf-vision)..."
ollama create ctf-tutor -f ./Modelfile
ollama create ctf-vision -f ./Modelfile.vision

echo "4) Bilgi bankasi indeksleniyor..."
python3 rag_assistant.py --index-only

echo ""
echo "Kurulum tamamlandi!"
echo "Opsiyonel genis OWASP/HackTricks paketi icin: python3 fetch_knowledge.py && python3 rag_assistant.py --index-only"
echo "Web arayuzu icin                            : ./start-web.sh"
echo "Terminal sohbeti icin                       : python3 rag_assistant.py"
