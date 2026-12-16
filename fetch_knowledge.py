#!/usr/bin/env python3
"""
Opsiyonel Bilgi Bankasi Indirici (OWASP CheatSheetSeries, OWASP WSTG, OWASP MASTG ve secili HackTricks CTF kategorileri).
Tum dosyalar upstream acik kaynak repolarindan sparse-checkout ile cekilir ve temizlenerek knowledge/ altina yerlestirilir.
"""

from __future__ import annotations

import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

BASE_DIR = pathlib.Path(__file__).resolve().parent
KNOWLEDGE_DIR = BASE_DIR / "knowledge"


def run_git(args: list[str], cwd: pathlib.Path | None = None) -> None:
    res = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} basarisiz:\n{res.stderr.strip()}")


def clean_md(text: str) -> str:
    text = re.sub(r"^---\s*\n.*?\n---\s*\n", "", text, count=1, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<div[^>]*>.*?</div>", "", text, flags=re.S | re.I)
    text = re.sub(r"<figure[^>]*>.*?</figure>", "", text, flags=re.S | re.I)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def copy_selected(
    files: list[pathlib.Path],
    dest_dir: pathlib.Path,
    max_chars: int = 20000,
    use_parent_for_readme: bool = False,
) -> int:
    if dest_dir.exists():
        shutil.rmtree(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    for f in files:
        if not f.is_file():
            continue
        try:
            raw = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        cleaned = clean_md(raw)
        if len(cleaned) < 250:
            continue
        if len(cleaned) > max_chars:
            cleaned = cleaned[:max_chars] + "\n\n[...kisaltildi...]"
        base_name = (f.parent.name + ".md") if (use_parent_for_readme and f.name.lower() == "readme.md") else f.name
        name = re.sub(r"[^a-zA-Z0-9._-]", "_", base_name)
        out = dest_dir / name
        if out.exists():
            ptag = re.sub(r"[^a-zA-Z0-9_-]", "_", f.parent.name)[:20]
            out = dest_dir / f"{ptag}_{name}"
        out.write_text(cleaned, encoding="utf-8")
        copied += 1
    return copied


def sparse_fetch(url: str, target: pathlib.Path, paths: list[str]) -> None:
    print(f"[Indiriliyor] {url} ...")
    run_git(["clone", "--depth", "1", "--filter=blob:none", "--sparse", url, str(target)])
    run_git(["-C", str(target), "config", "core.longpaths", "true"])
    run_git(["-C", str(target), "sparse-checkout", "set", *paths])


def main() -> int:
    tmp_root = pathlib.Path(tempfile.mkdtemp(prefix="ctf_rag_repos_"))
    try:
        sparse_fetch(
            "https://github.com/OWASP/CheatSheetSeries.git",
            tmp_root / "owasp-cheatsheets",
            ["cheatsheets"],
        )
        sparse_fetch(
            "https://github.com/OWASP/wstg.git",
            tmp_root / "owasp-wstg",
            [
                "document/05-Information_Gathering",
                "document/08-Authentication",
                "document/09-Authorization",
                "document/10-Session_Management",
                "document/11-Injection",
                "document/13-Weak_Cryptography",
                "document/15-Client-side",
                "document/16-API_Testing",
            ],
        )
        sparse_fetch(
            "https://github.com/OWASP/owasp-mastg.git",
            tmp_root / "owasp-mastg",
            ["Document"],
        )
        sparse_fetch(
            "https://github.com/HackTricks-wiki/hacktricks.git",
            tmp_root / "hacktricks",
            [
                "src/reversing",
                "src/stego",
                "src/binary-exploitation",
                "src/crypto",
                "src/linux-hardening",
                "src/windows-hardening",
                "src/generic-methodologies-and-resources/basic-forensic-methodology",
                "src/pentesting-web",
                "src/network-services-pentesting",
            ],
        )

        cs_keywords = (
            "SQL_Injection", "Cross_Site_Scripting", "JSON_Web_Token", "Authentication",
            "Authorization", "Session_Management", "Server_Side_Request_Forgery",
            "XML_External_Entity", "Deserialization", "Cryptographic_Storage",
            "Password_Storage", "File_Upload", "HTTP_Headers", "REST_Security",
            "GraphQL", "Cross-Site_Request_Forgery", "Input_Validation", "OS_Command_Injection",
            "Clickjacking", "Access_Control", "Docker_Security", "Error_Handling",
            "Logging", "Multifactor", "OAuth", "Secrets_Management", "TLS",
            "Insecure_Direct_Object", "DOM_based_XSS", "Injection_Prevention",
        )
        c1 = copy_selected(
            [
                f
                for f in sorted((tmp_root / "owasp-cheatsheets/cheatsheets").glob("*.md"))
                if any(k.lower() in f.name.lower() for k in cs_keywords)
            ][:32],
            KNOWLEDGE_DIR / "owasp-cheatsheets",
        )
        c2 = copy_selected(
            [
                f
                for f in sorted((tmp_root / "owasp-wstg/document").rglob("*.md"))
                if f.name.lower() != "readme.md" and re.match(r"^\d+-", f.name)
            ][:40],
            KNOWLEDGE_DIR / "owasp-wstg",
        )
        c3 = copy_selected(
            [
                f
                for f in sorted((tmp_root / "owasp-mastg/Document").glob("*.md"))
                if any(t in f.name.lower() for t in ("0x05", "0x06", "0x04"))
            ][:24],
            KNOWLEDGE_DIR / "owasp-mastg",
        )
        c4 = copy_selected(
            sorted((tmp_root / "hacktricks/src/reversing").rglob("*.md")),
            KNOWLEDGE_DIR / "hacktricks-reversing",
            18000,
            True,
        )
        c5 = copy_selected(
            sorted((tmp_root / "hacktricks/src/stego").rglob("*.md"))
            + sorted(
                (tmp_root / "hacktricks/src/generic-methodologies-and-resources/basic-forensic-methodology").rglob("*.md")
            ),
            KNOWLEDGE_DIR / "hacktricks-forensics",
            18000,
            True,
        )

        web_keys = (
            "sql-injection", "xss", "ssti", "ssrf", "file-inclusion", "idor", "jwt",
            "cors", "csrf", "xxe", "deserialization", "graphql", "file-upload",
            "command-injection", "race-condition", "open-redirect", "nosql", "oauth",
            "path-traversal", "prototype-pollution", "http-request-smuggling", "web-cache",
        )
        ht_web = [
            f
            for f in sorted((tmp_root / "hacktricks/src/pentesting-web").rglob("*.md"))
            if any(k in f.parent.name.lower() or k in f.name.lower() for k in web_keys)
            and (f.name.lower() == "readme.md" or f.parent == (tmp_root / "hacktricks/src/pentesting-web"))
        ][:24]
        net_keys = (
            "pentesting-ssh", "pentesting-ftp", "pentesting-smb", "pentesting-dns",
            "pentesting-snmp", "pentesting-smtp", "pentesting-rdp", "pentesting-mysql",
            "pentesting-postgresql", "pentesting-redis", "pentesting-ldap", "pentesting-winrm",
            "pentesting-kerberos", "pentesting-telnet", "pentesting-nfs",
        )
        ht_net = [
            f
            for f in sorted((tmp_root / "hacktricks/src/network-services-pentesting").rglob("*.md"))
            if any(k in f.parent.name.lower() or k in f.name.lower() for k in net_keys)
            and "php-tricks" not in str(f).lower()
        ][:18]
        c6 = copy_selected(ht_web + ht_net, KNOWLEDGE_DIR / "hacktricks-web-network", 18000, True)

        pcp_files = (
            sorted((tmp_root / "hacktricks/src/binary-exploitation").rglob("*.md"))[:12]
            + sorted((tmp_root / "hacktricks/src/crypto").rglob("*.md"))[:10]
            + [
                f
                for f in sorted((tmp_root / "hacktricks/src/linux-hardening").rglob("*.md"))
                if "privilege-escalation" in str(f).lower()
            ][:10]
            + [
                f
                for f in sorted((tmp_root / "hacktricks/src/windows-hardening").rglob("*.md"))
                if "privilege-escalation" in str(f).lower() or "active-directory" in str(f).lower()
            ][:10]
        )
        c7 = copy_selected(pcp_files, KNOWLEDGE_DIR / "hacktricks-pwn-crypto-privesc", 18000, True)

        total = len(list(KNOWLEDGE_DIR.rglob("*.md")))
        print(
            f"[Tamamlandi] owasp-cheatsheets:{c1}, owasp-wstg:{c2}, owasp-mastg:{c3}, "
            f"reversing:{c4}, forensics:{c5}, web-network:{c6}, pwn-crypto-privesc:{c7} | Toplam bilgi bankasi: {total} dosya"
        )
        print("Simdi indekslemek icin: python rag_assistant.py --index-only")
        return 0
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
