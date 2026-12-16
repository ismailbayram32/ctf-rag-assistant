$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "1) Ollama kontrol ediliyor..." -ForegroundColor Cyan
$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if (-not $ollama) {
    $candidate = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
    if (Test-Path $candidate) {
        $env:PATH = "$(Split-Path $candidate);$env:PATH"
        $ollama = Get-Command ollama -ErrorAction SilentlyContinue
    }
}

if (-not $ollama) {
    Write-Host "Ollama bulunamadi, winget ile kuruluyor..." -ForegroundColor Yellow
    winget install --id Ollama.Ollama -e --accept-package-agreements --accept-source-agreements
    $candidate = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
    if (Test-Path $candidate) {
        $env:PATH = "$(Split-Path $candidate);$env:PATH"
    }
}

Write-Host "2) Temel modeller indiriliyor (qwen3:8b, gemma3:4b ve paraphrase-multilingual)..." -ForegroundColor Cyan
ollama pull qwen3:8b
ollama pull gemma3:4b
ollama pull paraphrase-multilingual

Write-Host "3) Ozel CTF asistan modelleri olusturuluyor (ctf-tutor ve ctf-vision)..." -ForegroundColor Cyan
ollama create ctf-tutor -f .\Modelfile
ollama create ctf-vision -f .\Modelfile.vision

Write-Host "4) Bilgi bankasi indeksleniyor..." -ForegroundColor Cyan
$py = Join-Path $env:LOCALAPPDATA "Programs\Python\Python314\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
& $py .\rag_assistant.py --index-only

Write-Host "`nKurulum tamamlandi!" -ForegroundColor Green
Write-Host "Web arayuzu icin      : .\start-web.bat"
Write-Host "Terminal sohbeti icin : .\start-cli.bat"
