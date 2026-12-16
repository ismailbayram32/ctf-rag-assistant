# Yerel Ağ ve 2. Bilgisayar Sızma Testi / Güvenlik Değerlendirmesi (Windows / Linux Lab — PTES)

Bu notlar, aynı yerel ağda bulunan **kendi sahip olduğunuz** 2. bilgisayar, test bilgisayarı veya izole sanal makine (VM) üzerinde yetkili sızma testi (pentest), güvenlik değerlendirmesi ve sıkılaştırma (hardening) çalışması yapmak için adım adım yol haritasını özetler.

## 1. Kapsam ve Hazırlık
- Hedef bilgisayarın yerel IP adresini kendi cihazından doğrula (`ipconfig` veya `ip a`) ve yanlışlıkla ağdaki başka bir cihazı taramadığından emin ol.
- Önemli verilerin yedeğini al; pratik yaparken mümkünse VirtualBox/VMware üzerinde kurulu izole bir test VM'i (ör. Metasploitable, Windows/Linux lab VM) kullan.

## 2. Ağ ve Port Keşfi (Enumeration)
1. **Aktif Host Doğrulama:** `nmap -sn <hedef_ip>`
2. **Açık TCP Portları ve Servis Sürümleri:**
   - Hızlı tarama: `nmap -sV -sC <hedef_ip>`
   - Tüm portlar: `nmap -p- --min-rate 1000 <hedef_ip>`
3. **Temel UDP Servisleri (DNS, SNMP, NTP):** `nmap -sU --top-ports 20 <hedef_ip>`
4. **İşletim Sistemi ve Banner İnceleme:** Açık servislerin sürümlerini not al ve güncel yama durumlarıyla (CVE/vendor duyuruları) karşılaştır.

## 3. Yaygın Servislerin Yapılandırma Denetimi
- **SMB (Port 445 — Windows/Samba):**
  - Anonim/misafir paylaşım erişimi var mı? (`smbclient -L //<hedef_ip> -N`)
  - SMBv1 kapalı mı ve SMB imzalama (signing) etkin mi? (`nmap --script smb2-security-mode -p 445 <hedef_ip>`)
- **SSH (Port 22 — Linux/Windows OpenSSH):**
  - Parola ile giriş yerine anahtar tabanlı doğrulama (`PasswordAuthentication no`) ve `PermitRootLogin no` ayarlı mı?
- **RDP (Port 3389 — Windows):**
  - NLA (Network Level Authentication) etkin mi, güçlü parola ve kilitleme politikası var mı?
- **Yerel Web / Veritabanı Servisleri (80, 443, 8080, 3306, 5432):**
  - Varsayılan yönetici parolaları değiştirilmiş mi, sadece `localhost`'ta dinlemesi gereken veritabanı dışa açık mı?

## 4. Yerel Sistem Güvenlik ve Sıkılaştırma Denetimi (Host Hardening)
- **Windows Test Bilgisayarı:**
  - Güvenlik duvarı profilleri (`Get-NetFirewallProfile`), açık dinleyen portlar (`Get-NetTCPConnection -State Listen`), Windows Update durumu, gereksiz paylaşımlar (`Get-SmbShare`) ve yönetici grup üyeleri (`Get-LocalGroupMember Administrators`).
- **Linux Test Bilgisayarı:**
  - Dinleyen servisler (`ss -tulnp`), güvenlik duvarı (`ufw status` / `nft list ruleset`), SUID/SGID dosyaları (`find / -perm -4000 2>/dev/null`), zamanlanmış görevler (`crontab -l`, `/etc/cron*`) ve güncelleme durumu.

## 5. Raporlama ve İyileştirme
Her bulgu için üç bilgiyi kaydet: **Açık port/yapılandırma ne?**, **Riski nedir?**, **Nasıl kapatılır/sıkılaştırılır?** (gereksiz servisi durdurma, güvenlik duvarı kuralı ekleme, yazılımı güncelleme).
