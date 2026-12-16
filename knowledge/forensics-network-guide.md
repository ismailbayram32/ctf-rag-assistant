# Adli Bilişim (Forensics) ve Ağ Analizi — CTF Çalışma Notları

## 1. Dosya Biçimi ve Sihirli Baytlar (Magic Bytes)
Uzantı her zaman gerçek dosya türünü yansıtmaz; ilk baytları `file`, `xxd` veya `hexdump -C` ile kontrol et:
- **PNG:** `89 50 4E 47 0D 0A 1A 0A` (sonu: `IEND`)
- **JPEG:** `FF D8 FF` (sonu: `FF D9`)
- **ZIP / DOCX / APK:** `50 4B 03 04`
- **PDF:** `25 50 44 46` (`%PDF`)
- **GZIP:** `1F 8B`
- **ELF:** `7F 45 4C 46`
- **PCAP:** `D4 C3 B2 A1` veya `A1 B2 C3 D4` | **PCAPNG:** `0A 0D 0D 0A`

## 2. Metadata, Gömülü Dosyalar ve Steganografi
- **Metadata:** `exiftool <dosya>` ile yazar, yorum, GPS, oluşturma tarihi ve özel alanları kontrol et.
- **Gömülü Veri / Ekli Dosyalar:** `binwalk <dosya>` ile dosya sonuna eklenmiş arşiv veya ikili blokları tespit et.
- **PNG/Görsel Kontrolleri:** `pngcheck -v`, bozuk IHDR genişlik/yükseklik değerleri, ek chunk'lar, LSB (Least Significant Bit) ve renk kanalı incelemesi.
- **Ses Dosyaları (WAV/MP3):** Spektrogram incelemesi (Audacity / Sonic Visualiser), DTMF tonları veya Mors kodu desenleri.

## 3. Ağ Trafiği Analizi (Wireshark / tshark)
Bir `.pcap` veya `.pcapng` dosyası incelenirken sistematik ilerle:
1. **Protokol Dağılımı:** `tshark -r capture.pcap -q -z io,phs`
2. **Konuşmalar ve Uç Noktalar:** `tshark -r capture.pcap -q -z conv,tcp`
3. **HTTP Nesneleri ve İstekleri:**
   - Filtre: `http.request || http.response`
   - `tshark -r capture.pcap --export-objects http,./exported_http`
4. **DNS Sorguları (Veri Aktarımı / Alt Alan Adı İncelemesi):**
   - Filtre: `dns.qry.name`
   - `tshark -r capture.pcap -Y "dns.flags.response == 0" -T fields -e dns.qry.name`
5. **TCP Akışı Takibi (Follow TCP Stream):**
   - `tshark -r capture.pcap -q -z follow,tcp,ascii,0`
6. **TLS Trafiği:** Eğer CTF içinde bir `SSLKEYLOGFILE` (pre-master secret) verildiyse Wireshark Preferences -> Protocols -> TLS bölümüne ekleyerek şifreli trafiği çöz.

## 4. Log ve Bellek (Memory) İnceleme
- **Web/Sistem Logları:** Zaman çizelgesi (timeline) çıkar, olağandışı HTTP durum kodları (`500`, `401`, `403`), tekrarlayan User-Agent veya anormal boyutlu yanıtları filtrele.
- **Bellek Dökümü (Volatility 3):**
  - İşletim sistemi profili: `windows.info` / `linux.banners`
  - Çalışan süreçler: `windows.pslist`, `windows.pstree`
  - Komut satırı geçmişi ve ağ bağlantıları: `windows.cmdline`, `windows.netscan`
