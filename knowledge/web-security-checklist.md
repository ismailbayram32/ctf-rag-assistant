# Web Güvenliği — CTF & Kod İnceleme Notları

## 1. İlk Keşif ve HTTP Analizi
- **Yanıt Başlıkları (Headers):** `Server`, `X-Powered-By`, `Set-Cookie` (`HttpOnly`, `Secure`, `SameSite`), `Content-Security-Policy`, `Access-Control-Allow-Origin`.
- **İstemci Tarafı Dosyalar:** HTML kaynak kodu yorum satırları, `robots.txt`, `sitemap.xml`, JavaScript bundle dosyalarındaki API uç noktaları ve sabit değerler.
- **Durum Kodları:** `301/302` yönlendirmelerindeki `Location` başlıkları, `403` vs `404` farkları, `405 Method Not Allowed` durumlarında desteklenen HTTP metotları (`OPTIONS`).

## 2. Kimlik Doğrulama ve Oturum Yönetimi (Auth & Session)
- **JWT (JSON Web Token) İncelemesi:**
  - Header (`alg`, `kid`), Payload (roller, `exp`, `sub`) ve Signature kısımlarını Base64URL ile çözümleyerek incele.
  - Sunucu tarafında imza doğrulamasının eksikliği, zayıf/tahmin edilebilir gizli anahtar kullanımı veya `alg` uyumsuzlukları tipik kod denetimi bulgularıdır.
- **Çerezler ve Yetkilendirme (IDOR / Access Control):**
  - Kullanıcı kimliği veya kaynak ID'si değiştiğinde sunucunun sahiplik kontrolü (authorization check) yapıp yapmadığını kaynak kodda doğrula.
  - İstemci tarafında tutulan rol/izin bayraklarına güvenilmemelidir.

## 3. Girdi Doğrulama ve Mantık Hataları (OWASP Kaynak Kod Analizi)
- **Veritabanı Sorguları:** Parametreli sorgu (prepared statement) kullanılmayan string birleştirmelerini tespit et.
- **Şablon Motorları (Template Engines):** Kullanıcı girdisinin doğrudan şablon derleyicisine (ör. Jinja2 `render_template_string`) verilip verilmediğini kontrol et.
- **Dosya Yolları (Path Handling):** `os.path.join` veya dosya okuma işlemlerinde `../` normalizasyonu ve izin verilen dizin (canonical path) kontrolü yapıp yapılmadığını incele.
- **SSRF / URL Doğrulama:** Sunucu tarafında harici URL isteyen fonksiyonlarda şema (`http`/`https`), dahili IP aralıkları (`127.0.0.1`, `169.254.169.254`) ve yönlendirme kısıtlamalarının varlığını kontrol et.

## 4. Kod İnceleme Soruları
Bir web CTF sorusunu analiz ederken şu sırayı izle:
1. Girdi noktaları (GET/POST parametreleri, header'lar, cookie'ler, dosya yükleme) neler?
2. Bu girdiler hangi doğrulama veya dönüştürme fonksiyonlarından geçiyor?
3. Hassas sink (veritabanı, dosya sistemi, şablon, deserializasyon, harici istek) nerede?
4. Güvenli düzeltme nasıl olmalı?
