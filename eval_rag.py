#!/usr/bin/env python3
"""
Yerel CTF RAG Benchmark (Hit@1, Hit@3, Hit@5, MRR ve Ortalama Arama Gecikmesi).
Sifir harici bagimlilikla mevcut rag_index.db uzerinde 28 gercekci CTF sorusuyla olcum yapar.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import statistics
import sys
import time
from typing import Any

from core.config import DEFAULT_EMBED_MODEL
from core.rag import LocalRAGStore, expand_technical_query, get_embedding

BENCHMARK_QUERIES: list[dict[str, Any]] = [
    # Web Security (8)
    {
        "category": "Web",
        "query": "MySQL UNION SELECT SQL injection ile kolon sayisi nasil bulunur?",
        "expected": ["sql", "injection", "web-security-checklist"],
    },
    {
        "category": "Web",
        "query": "DOM based XSS ve Cross Site Scripting korunma yontemleri nelerdir?",
        "expected": ["cross_site_scripting", "xss", "dom_based_xss"],
    },
    {
        "category": "Web",
        "query": "JWT alg none ve zayif HMAC imzasi ile token manipule etme kontrolu",
        "expected": ["jwt", "json_web_token"],
    },
    {
        "category": "Web",
        "query": "SSRF Server Side Request Forgery ile ic ag ve cloud metadata testi",
        "expected": ["ssrf", "server_side_request_forgery"],
    },
    {
        "category": "Web",
        "query": "CSRF token eksikligi ve SameSite cookie koruma analizi",
        "expected": ["csrf", "cross_site_request_forgery"],
    },
    {
        "category": "Web",
        "query": "IDOR Insecure Direct Object Reference yetkilendirme atlama testi",
        "expected": ["idor", "insecure_direct_object", "authorization"],
    },
    {
        "category": "Web",
        "query": "SSTI Server Side Template Injection Jinja2 tespit payloadlari",
        "expected": ["ssti", "template", "web-security"],
    },
    {
        "category": "Web",
        "query": "LFI path traversal dosya okuma ve file upload guvenlik testleri",
        "expected": ["file-inclusion", "file_include", "directory_traversal", "path-traversal", "file_upload", "file-upload"],
    },
    # Mobile Security (3)
    {
        "category": "Mobile",
        "query": "Android APK AndroidManifest.xml debuggable exported activity inceleme",
        "expected": ["mobile-security-masvs", "owasp-mastg"],
    },
    {
        "category": "Mobile",
        "query": "Mobil uygulamada HTTPS trafiği incelemek icin SSL pinning ve proxy testi",
        "expected": ["mobile-security-masvs", "owasp-mastg"],
    },
    {
        "category": "Mobile",
        "query": "adb ile cihazdan APK cekme ve logcat inceleme adimlari",
        "expected": ["mobile-security-masvs", "owasp-mastg"],
    },
    # Reverse Engineering (3)
    {
        "category": "Reversing",
        "query": "ELF binary dosyasini Ghidra ve radare2 ile statik analiz etme",
        "expected": ["reverse-engineering", "hacktricks-reversing"],
    },
    {
        "category": "Reversing",
        "query": "GDB ve ltrace strace kullanarak Linux binary dinamik debugging",
        "expected": ["reverse-engineering", "hacktricks-reversing"],
    },
    {
        "category": "Reversing",
        "query": "UPX packer tespit etme ve strings objdump ile tersine muhendislik",
        "expected": ["reverse-engineering", "hacktricks-reversing"],
    },
    # Forensics & Stego (3)
    {
        "category": "Forensics",
        "query": "tshark ve Wireshark ile PCAP ag trafiginden HTTP dosya ve kimlik bilgisi cikarma",
        "expected": ["forensics", "hacktricks-forensics"],
    },
    {
        "category": "Forensics",
        "query": "PNG goruntude LSB steganografi steghide zsteg exiftool analizi",
        "expected": ["stego", "forensics", "hacktricks-forensics"],
    },
    {
        "category": "Forensics",
        "query": "Disk imaji dosya kurtarma ve bellek adli bilisim forensics metodolojisi",
        "expected": ["forensics", "hacktricks-forensics"],
    },
    # Network Services (3)
    {
        "category": "Network",
        "query": "Nmap ile SMB 445 paylasim listeleme ve smbclient enum4linux kontrolu",
        "expected": ["smb", "network-host-assessment", "hacktricks-web-network"],
    },
    {
        "category": "Network",
        "query": "Acik SSH 22 ve FTP 21 servislerinde banner ve anonymous giris denetimi",
        "expected": ["ssh", "ftp", "network-host-assessment", "hacktricks-web-network"],
    },
    {
        "category": "Network",
        "query": "SNMP DNS ve LDAP servislerinin yerel agda enumeration adimlari",
        "expected": ["snmp", "dns", "ldap", "network-host-assessment", "hacktricks-web-network"],
    },
    # Binary Exploitation / Pwn (3)
    {
        "category": "Pwn",
        "query": "checksec ile NX Stack Canary PIE RELRO bellek korumalari nasil yorumlanir?",
        "expected": ["pwn", "binary-exploitation", "hacktricks-pwn-crypto-privesc"],
    },
    {
        "category": "Pwn",
        "query": "Buffer overflow sonrasinda ROP chain ve ret2libc gadget bulma",
        "expected": ["pwn", "rop", "ret2", "hacktricks-pwn-crypto-privesc"],
    },
    {
        "category": "Pwn",
        "query": "Format string zafiyetinde %p ile stack sizintisi ve %n yazma analizi",
        "expected": ["pwn", "format", "hacktricks-pwn-crypto-privesc"],
    },
    # Cryptography (3)
    {
        "category": "Crypto",
        "query": "RSA kucuk public exponent e=3 veya ortak asal faktor saldirisi",
        "expected": ["crypto", "rsa", "cryptographic", "hacktricks-pwn-crypto-privesc"],
    },
    {
        "category": "Crypto",
        "query": "AES ECB blok tekrari ve CBC padding oracle zafiyeti nasil tespit edilir?",
        "expected": ["crypto", "cryptographic", "weak_cryptography", "hacktricks-pwn-crypto-privesc"],
    },
    {
        "category": "Crypto",
        "query": "Tekrarlayan XOR anahtari ve frekans analizi ile CTF kripto cozumu",
        "expected": ["crypto", "hacktricks-pwn-crypto-privesc"],
    },
    # Privilege Escalation (2)
    {
        "category": "PrivEsc",
        "query": "Linux SUID bitleri sudo -l izinleri ve GTFOBins ile yetki yukseltme denetimi",
        "expected": ["privesc", "linux", "privilege", "hacktricks-pwn-crypto-privesc"],
    },
    {
        "category": "PrivEsc",
        "query": "Windows SeImpersonatePrivilege servis izinleri ve Active Directory hardening",
        "expected": ["privesc", "windows", "privilege", "active-directory", "hacktricks-pwn-crypto-privesc"],
    },
]


def is_match(doc_path: str, expected_substrings: list[str]) -> bool:
    low = doc_path.lower()
    return any(exp.lower() in low for exp in expected_substrings)


def main() -> int:
    parser = argparse.ArgumentParser(description="CTF RAG Arama Kalitesi Benchmark (Hit@K, MRR, Gecikme)")
    parser.add_argument("--embed-model", default=DEFAULT_EMBED_MODEL)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--verbose", action="store_true", help="Her sorunun eslesen kaynaklarini yazdir")
    args = parser.parse_args()

    store = LocalRAGStore()
    docs = store.list_documents()
    if not docs:
        print("[Hata] rag_index.db bos. Once 'python rag_assistant.py --index-only' calistirin.", file=sys.stderr)
        return 1

    t_warm = time.perf_counter()
    store._load_cache()
    warm_ms = (time.perf_counter() - t_warm) * 1000.0
    # CPU embed modelini olcum oncesi isit (soguk yukleme ayri gosterilir)
    t_emb_warm = time.perf_counter()
    get_embedding("warmup", embed_model=args.embed_model)
    emb_warm_ms = (time.perf_counter() - t_emb_warm) * 1000.0
    print(
        f"Benchmark baslatiliyor: {len(BENCHMARK_QUERIES)} soru | {len(docs)} dokuman | "
        f"top_k={args.top_k} | cache_yukleme={warm_ms:.0f} ms | embed_isitma={emb_warm_ms:.0f} ms\n"
    )

    hit1 = hit3 = hit5 = 0
    rr_total = 0.0
    latencies_ms: list[float] = []
    embed_latencies_ms: list[float] = []
    scan_latencies_ms: list[float] = []
    cat_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "hit1": 0, "hit3": 0, "hit5": 0})
    misses: list[tuple[str, str, list[str], str]] = []

    for idx, item in enumerate(BENCHMARK_QUERIES, start=1):
        t0 = time.perf_counter()
        q_vec = get_embedding(expand_technical_query(item["query"]), embed_model=args.embed_model)
        t1 = time.perf_counter()
        results = store.search(
            item["query"],
            top_k=args.top_k,
            embed_model=args.embed_model,
            precomputed_vec=q_vec,
            use_precomputed=True,
        )
        t2 = time.perf_counter()
        embed_ms = (t1 - t0) * 1000.0
        scan_ms = (t2 - t1) * 1000.0
        elapsed_ms = (t2 - t0) * 1000.0
        embed_latencies_ms.append(embed_ms)
        scan_latencies_ms.append(scan_ms)
        latencies_ms.append(elapsed_ms)

        rank = None
        for r_idx, res in enumerate(results, start=1):
            if is_match(res["doc_path"], item["expected"]):
                rank = r_idx
                break

        cat = item["category"]
        cat_stats[cat]["total"] += 1
        if rank is not None:
            rr_total += 1.0 / rank
            if rank <= 1:
                hit1 += 1
                cat_stats[cat]["hit1"] += 1
            if rank <= 3:
                hit3 += 1
                cat_stats[cat]["hit3"] += 1
            if rank <= 5:
                hit5 += 1
                cat_stats[cat]["hit5"] += 1
        else:
            unfiltered = store.search(
                item["query"],
                top_k=3,
                embed_model=args.embed_model,
                min_score=0.0,
                precomputed_vec=q_vec,
                use_precomputed=True,
            )
            diag = (
                f"esik-alti en iyi: {unfiltered[0]['doc_path']} ({unfiltered[0]['score']})"
                if unfiltered
                else "aday yok"
            )
            misses.append((cat, item["query"], [r["doc_path"] for r in results[:3]], diag))

        if args.verbose:
            top_str = f"{results[0]['doc_path']} ({results[0]['score']})" if results else "-"
            status = f"HIT@{rank}" if rank else "MISS"
            print(
                f"[{idx:02d}] {cat:<9} | {status:<6} | {elapsed_ms:5.1f} ms "
                f"(embed {embed_ms:5.1f} + scan {scan_ms:4.1f}) | {top_str}"
            )

    n = len(BENCHMARK_QUERIES)
    avg_ms = statistics.mean(latencies_ms)
    med_ms = statistics.median(latencies_ms)
    avg_embed = statistics.mean(embed_latencies_ms)
    avg_scan = statistics.mean(scan_latencies_ms)
    print("=" * 78)
    print(f"GENEL SONUC ({n} CTF sorusu):")
    print(f"  Hit@1        : {hit1}/{n} ({hit1 / n * 100:.1f}%)")
    print(f"  Hit@3        : {hit3}/{n} ({hit3 / n * 100:.1f}%)")
    print(f"  Hit@5        : {hit5}/{n} ({hit5 / n * 100:.1f}%)")
    print(f"  MRR          : {rr_total / n:.4f}")
    print(
        f"  Ortalama Hiz : {avg_ms:.1f} ms/sorgu (Medyan: {med_ms:.1f} ms) "
        f"-> CPU Embed: {avg_embed:.1f} ms + Bellek Ici Kosinus Tarama: {avg_scan:.1f} ms"
    )
    print("-" * 78)
    print("Kategori Bazli Dagilim:")
    for cat, st in cat_stats.items():
        t = st["total"]
        print(f"  {cat:<10} : Hit@1 {st['hit1']}/{t} | Hit@3 {st['hit3']}/{t} | Hit@5 {st['hit5']}/{t}")
    if misses:
        print("-" * 78)
        print("Kacan Sorgular (Top-5 disi / esik-alti teshis):")
        for cat, q, tops, diag in misses:
            top_txt = ", ".join(tops) if tops else "(esik < 0.50)"
            print(f"  [{cat}] {q} -> Top3: {top_txt} | {diag}")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
