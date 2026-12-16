# İç Ağ Keşfi, Ağ Segmentasyonu ve İzole Lab Tüneli (Yetkili Değerlendirme & Savunma)

Bu rehber, kendi izole test laboratuvarınız veya çok makineli CTF ağlarında iç ağ topolojisini inceleme, ağ segmentasyonu denetimi, yetkili SSH tüneli (port forwarding) ve yatay erişim risklerine karşı savunma adımlarını özetler.

## 1. Pasif İç Ağ Topolojisi Keşfi (Ağa Paket Göndermeden)
İzole bir test makinesinde diğer alt ağları ve komşu cihazları gürültüsüz biçimde görmek için yalnızca yerel sistem tabloları okunur:
- **Linux:**
  - `ip a` — ağ arayüzleri ve yerel alt ağ maskeleri
  - `ip route` — yönlendirme tablosu ve diğer VLAN/alt ağlar
  - `ip neigh` — mevcut ARP komşu tablosu (pasif)
  - `ss -tulnp` — cihazda yerel olarak dinleyen servisler (ör. yalnızca `127.0.0.1`'de açık servisler)
- **Windows:**
  - `ipconfig /all` — arayüz ve DNS bilgileri
  - `route print` — yönlendirme tablosu
  - `arp -a` — mevcut ARP önbelleği (pasif)
  - `netstat -ano` — dinleyen portlar ve aktif bağlantılar

> Not: `arp-scan` ve `nmap` ağa aktif paket gönderir; pasif keşif aracı değildir.

## 2. Yetkili Lab Alt Ağlarına Güvenli Erişim (SSH Tüneli / Port Forwarding)
Çok katmanlı bir CTF veya ev laboratuvarında izole ikinci alt ağdaki kendi test makinenize ulaşmak için standart OpenSSH tünelleri kullanılır:
- **Yerel Port Yönlendirme (Local Port Forward):**
  ```bash
  ssh -L 8080:10.10.20.15:80 kullanici@<lab_gecis_ip>
  ```
  Kendi makinenizdeki `127.0.0.1:8080` portunu izole lab makinesindeki `80` portuna yönlendirir.
- **Dinamik SOCKS5 Proxy (SSH Dynamic Forward):**
  ```bash
  ssh -D 1080 -N kullanici@<lab_gecis_ip>
  ```
  Ardından `/etc/proxychains4.conf` içinde `socks5 127.0.0.1 1080` tanımlanarak yetkili tarama araçları (ör. `proxychains4 nmap -sT -Pn -p 22,80,445 10.10.20.15`) izole alt ağ üzerinde çalıştırılabilir.
- **Diğer Lab Tünel Araçları (Kavramsal):** HTTP tabanlı tünel için `chisel`, kullanıcı alanı TUN arayüzüyle yönlendirme için `ligolo-ng` yaygın CTF laboratuvar araçlarıdır.

## 3. İç Ağ Servis ve Yapılandırma Denetimi
Aynı ağdaki diğer kendi cihazlarınızda gereksiz yatay erişim yüzeyini kontrol edin:
- **Paylaşılan Servisler:** `smbclient -L //<hedef_ip> -N` ile anonim SMB paylaşımı olup olmadığını kontrol edin.
- **Yönetim Portları:** SSH (`22`), RDP (`3389`), WinRM (`5985/5986`) yalnızca yetkili yönetim IP'lerinden erişilebilir olmalıdır.
- **Kimlik Bilgisi Tekrarı:** Farklı makinelerde aynı yönetici parolası veya aynı SSH anahtarının kullanılması tek bir cihazın ihlalinde tüm ağa yayılma riskini doğurur.

## 4. Savunma ve Ağ Segmentasyonu (Hardening)
- **VLAN / Host Firewall Ayrımı:** İstemci cihazların birbirlerinin `445` (SMB), `3389` (RDP) ve `5985` (WinRM) portlarına doğrudan ulaşmasını güvenlik duvarıyla kısıtlayın.
- **Benzersiz Yerel Yönetici Parolaları:** Windows ortamlarında LAPS kullanarak her makinede farklı yerel yönetici parolası sağlayın; Linux'ta root SSH girişini kapatın (`PermitRootLogin no`).
- **Ağ İzleme:** Olağandışı iç port taramalarını ve ani SMB/SSH bağlantı artışlarını loglayın.
