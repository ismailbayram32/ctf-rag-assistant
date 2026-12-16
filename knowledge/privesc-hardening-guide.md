# Yetki Yükseltme (Privilege Escalation) ve Sistem Sıkılaştırma — Linux & Windows CTF Rehberi

Bu rehber, CTF makinelerinde ve yetkili güvenlik denetimlerinde yerel sistem yapılandırma zayıflıklarını tespit etmek ve sıkılaştırmak (hardening) için standart kontrol sırasını özetler.

## 1. Linux Yerel Keşif ve Yapılandırma Denetimi
1. **Kullanıcı, Grup ve Sudo İzinleri:**
   - `id`, `whoami`, `groups`
   - `sudo -l` — Parolasız veya belirli bir ikili dosyada `NOPASSWD` tanımlı komutlar var mı? (Kavramsal referans: **GTFOBins**)
2. **SUID / SGID ve Capabilities:**
   - `find / -perm -4000 -type f 2>/dev/null`
   - `getcap -r / 2>/dev/null` (ör. `cap_setuid+ep` verilmiş ikili dosyalar)
3. **Zamanlanmış Görevler (Cron) ve Yazılabilir Betikler:**
   - `cat /etc/crontab`, `ls -la /etc/cron*`, `systemctl list-timers`
   - Root tarafından çalıştırılan ancak standart kullanıcı tarafından yazılabilen betik veya PATH dizinleri.
4. **Dosya İzinleri, Ortam ve Ağ:**
   - `/etc/passwd` yazılabilir mi, `~/.ssh`, `.bash_history`, konfigürasyon dosyalarında düz metin sırlar var mı?
   - `ss -tulnp` — Yalnızca `127.0.0.1` üzerinde dinleyen dahili servisler (port yönlendirme gereksinimi).
   - `uname -a`, `/etc/os-release` — Çekirdek ve paket yama durumu.
   - Otomatik denetim betikleri: **LinPEAS**, **linux-exploit-suggester**.

## 2. Windows Yerel Keşif ve Yapılandırma Denetimi
1. **Kullanıcı, Gruplar ve Ayrıcalıklar (Tokens):**
   - `whoami /all` — Özellikle `SeImpersonatePrivilege`, `SeAssignPrimaryTokenPrivilege`, `SeBackupPrivilege`, `SeDebugPrivilege` ayrıcalıklarını incele.
2. **Servisler ve Zamanlanmış Görevler:**
   - Yazılabilir servis ikili yolları, tırnaksız servis yolları (*Unquoted Service Paths*) ve servis yapılandırma izinleri (`sc qc <servis>`, `icacls`, `wmic service`).
   - `schtasks /query /fo LIST /v`
3. **Kayıt Defteri, Dosyalar ve Sırlar:**
   - `AlwaysInstallElevated` politikası, otomatik giriş bilgileri, PowerShell geçmişi (`(Get-PSReadlineOption).HistorySavePath`), `web.config` / `unattend.xml` dosyaları.
   - Otomatik denetim araçları: **WinPEAS**, **PowerUp**, **Seatbelt**.
4. **Active Directory (AD Lab) Temelleri:**
   - Domain yapısı, kullanıcı/grup ilişkileri (**BloodHound**), Kerberoasting / AS-REP Roasting yapılandırma kontrolleri, zayıf ACL izinleri ve SMB imzalama durumu.

## 3. Sıkılaştırma (Hardening) İlkeleri
- En az ayrıcalık ilkesi (Least Privilege): Gereksiz `sudo`, SUID, `cap_setuid` ve Windows servis ayrıcalıklarını kaldır.
- Tüm cron/servis betiklerini yalnızca `root`/`SYSTEM` tarafından yazılabilir dizinlerde tut ve tam yol (`absolute path`) kullan.
- Sistem ve çekirdek güvenlik yamalarını düzenli uygula.
