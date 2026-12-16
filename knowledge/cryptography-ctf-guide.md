# Kriptografi (Crypto) — CTF Analiz ve Çalışma Rehberi

## 1. İlk Adım: Kodlama (Encoding) vs Şifreleme (Encryption)
Bir CTF metnini gördüğünde önce şifreleme mi yoksa kodlama mı olduğunu ayır:
- **Base64:** `A-Z a-z 0-9 + /` ve sonunda `=` dolgu karakteri.
- **Base32:** Büyük harfler + `2-7` ve `=` dolgusu.
- **Hex:** Yalnızca `0-9 a-f`, çift uzunluk.
- **URL / Morse / Binary / ASCII decimal:** Hızlı tanımlama için **CyberChef (Magic)** veya Python `bytes.fromhex`, `base64.b64decode`.

## 2. Klasik Şifreler ve XOR Analizi
- **Caesar / ROT13 / Affine / Vigenère:** Harf frekans analizi, indeks-of-coincidence (IoC) ve anahtar uzunluğu tahmini.
- **Tek Bayt / Tekrarlayan Anahtarlı XOR:**
  - `A XOR B = C` ise `C XOR B = A` (kendisinin tersidir).
  - Bilinen düz metin (Known-Plaintext — ör. `flag{`, `CTF{`, `HTB{`, PNG magic bytes `89504E47`) varsa anahtarı doğrudan çıkarabilirsin.

## 3. Modern Blok ve Akış Şifreleri (AES / DES / ChaCha20)
- **ECB Modu:** Aynı düz metin bloğu her zaman aynı şifreli bloğu üretir (16 baytlık tekrar eden blokları kontrol et; byte-at-a-time oracle analizleri).
- **CBC Modu:** Sabit/tahmin edilebilir IV, IV=Key hatası, bit-flipping ve **Padding Oracle** (PKCS#7 hata farkı) incelemesi.
- **CTR / Stream Cipher (Nonce Reuse):** Aynı anahtar ve nonce ile iki farklı mesaj şifrelendiyse `C1 XOR C2 = P1 XOR P2` (crib-dragging ile düz metin analizi).

## 4. Açık Anahtarlı Kriptografi (RSA & Diffie-Hellman)
RSA parametreleri (`n`, `e`, `c`) verildiğinde sırayla şu zayıflıkları kontrol et:
1. **Küçük `e` (ör. `e = 3`) ve dolgusuz kısa mesaj:** `m^e < n` ise doğrudan `e`. dereceden tam kök (`gmpy2.iroot(c, e)`).
2. **Küçük veya yakın asal çarpanlar (`p`, `q`):** Fermat çarpanlara ayırma (`|p - q|` küçükse), Pollard's `p-1` veya Factordb/yafu kontrolü.
3. **Ortak Modül / Ortak Asal (GCD):** İki farklı `n1, n2` için `math.gcd(n1, n2) > 1` ise ortak `p` anında bulunur.
4. **Küçük özel üs `d`:** Wiener veya Boneh-Durfee analizi (`e` çok büyükse).
5. **Håstad Broadcast Attack:** Aynı mesaj aynı küçük `e` ile farklı `n`'lere şifrelendiyse Çin Kalan Teoremi (CRT).

## 5. Hash ve Rastgelelik (PRNG)
- **Hash Uzunluk Uzatma (Length Extension):** `SHA1(secret || msg)` veya `MD5(secret || msg)` gibi HMAC yerine ham birleştirme yapılan imzalar.
- **Zayıf PRNG:** Python `random` (Mersenne Twister MT19937) veya LCG çıktılarından durum tahmini (güvenlik için her zaman `secrets` / `os.urandom` kullanılmalıdır).
