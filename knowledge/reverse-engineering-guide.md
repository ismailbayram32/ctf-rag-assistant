# Reverse Engineering (Tersine Mühendislik) — Statik & Dinamik Analiz Notları

## 1. İlk Dosya İnceleme Adımları (Triage)
Bir binary dosyayla karşılaştığında doğrudan disassembly'ye dalmadan önce temel özellikleri çıkar:
- `file <binary>`: Mimari (x86, x86-64, ARM), dosya biçimi (ELF, PE, Mach-O), dinamik/statik derleme, stripped/unstripped bilgisi.
- `strings -n 6 <binary>`: Okunabilir metinler, hata mesajları, sabit anahtarlar, format dizgileri.
- `checksec` / `readelf -h -S -s <binary>`: Bölüm (section) yapısı (`.text`, `.rodata`, `.data`, `.bss`) ve sembol tablosu.
- `objdump -d -M intel <binary>`: Intel sözdizimiyle hızlı disassembly incelemesi.

## 2. Decompiler (Ghidra / IDA / Radare2) Çalışma Akışı
1. `main` veya giriş noktası (`entry`) fonksiyonunu bul.
2. Kullanıcı girdisinin alındığı çağrıları (`fgets`, `scanf`, `read`, `argv`) takip et.
3. Başarı/hata mesajlarına (ör. `"Correct"`, `"Wrong"`) çapraz referans (XREF) ile ulaş ve kontrol mantığına geri doğru iz sür.
4. Değişken adlarını ve veri tiplerini (struct, array, pointer) anlamlı şekilde yeniden adlandırarak kodu okunabilir hale getir.

## 3. Sık Karşılaşılan CTF Desenleri
- **XOR / Byte Dönüşümleri:** Döngü içinde sabit anahtar veya indeks tabanlı `XOR`, `ADD/SUB`, bit kaydırma (`ROL`/`ROR`) işlemleri genellikle tersine çevrilebilir (invertible) yapıdadır.
- **Karşılaştırma Zincirleri:** Karakter bazlı koşullu dallanmalar (`cmp`, `je`/`jne`) veya özel hash/checksum kontrolleri; karmaşık kısıt sistemlerinde Python + Z3 solver ile denklem çözülebilir.
- **Paketleme / Gizleme (Packing / Obfuscation):** `UPX` gibi sıkıştırıcılar (`strings` içinde `UPX!` izi), yüksek entropili bölümler veya çalışma zamanında çözülen kod blokları.
- **Anti-Debug Kontrolleri:** Linux'ta `ptrace(PTRACE_TRACEME)` veya `/proc/self/status` (`TracerPid`) kontrolü; Windows'ta `IsDebuggerPresent`.

## 4. Dinamik Analiz (GDB) Temelleri
- Sembol veya adres üzerinde durma: `b main`, `b *0x401234`
- Kayıtçıları (registers) ve yığını (stack) inceleme: `info registers`, `x/16gx $rsp`, `x/s $rdi`
- Adım adım ilerleme: `ni` (fonksiyonu atla), `si` (fonksiyonun içine gir), `c` (devam et).
