# Mobil Güvenlik Değerlendirmesi (OWASP MASVS / MASTG) — Kişisel Test Cihazı & Emülatör Rehberi

Bu notlar, kendi sahip olduğunuz test cihazı veya izole bir Android emülatör üzerinde eğitim ve güvenlik denetimi (OWASP MASTG) yapmak için standart adımları özetler.

## 1. Güvenli Test Ortamı Hazırlama
- **Gerçek Günlük Cihaz Yerine Test Ortamı:** Mümkünse kişisel verilerin bulunduğu ana telefon yerine sıfırlanmış bir test telefonu veya Android Studio AVD / Genymotion gibi izole bir emülatör kullan.
- **Temel Araçlar:**
  - `adb` (Android Debug Bridge): Cihazla iletişim, log okuma (`adb logcat`), paket listeleme (`adb shell pm list packages`).
  - **MobSF (Mobile Security Framework):** APK/IPA dosyalarını otomatik statik ve dinamik güvenlik taramasından geçirme.
  - **JADX / apktool:** APK dosyasını ayrıştırma, `AndroidManifest.xml` ve Java/Kotlin kaynak kodunu inceleme.
  - **Burp Suite / mitmproxy:** Yalnızca kendi test cihazındaki uygulamaların HTTP/HTTPS trafiğini incelemek için yerel proxy kurulumu.

## 2. Cihaz ve Yapılandırma Denetimi (Hardening)
1. **İşletim Sistemi ve Güvenlik Yamaları:** Android/iOS sürümünü ve son güvenlik yama tarihini kontrol et.
2. **Geliştirici Seçenekleri ve USB Hata Ayıklama (ADB):** Test bittiğinde USB hata ayıklamayı ve bilinmeyen kaynaklardan kurulumu kapat.
3. **Uygulama İzin Denetimi:** Gereksiz kamera, mikrofon, konum, erişilebilirlik (Accessibility) ve cihaz yöneticisi izinlerine sahip uygulamaları listele (`adb shell dumpsys package <paket_adi>`).
4. **Açık Ağ Servisleri:** Aynı yerel Wi-Fi ağında cihazın açık port bırakıp bırakmadığını kontrol et (`nmap -sV <cihaz_yerel_ip>`).

## 3. Uygulama Bazlı Statik Analiz (OWASP MASVS)
Test etmek istediğin bir uygulamanın (ör. eğitim amaçlı DIVA, InsecureBankv2 veya kendi geliştirdiğin APK) analiz adımları:
1. **APK Çıkarma:** `adb shell pm path <paket>` ve `adb pull <yol> app.apk`
2. **Manifest İnceleme (`AndroidManifest.xml`):**
   - `android:debuggable="true"` veya `android:allowBackup="true"` ayarları var mı?
   - `android:exported="true"` olarak dışa açılmış Activity, Service, BroadcastReceiver ve ContentProvider bileşenleri neler?
   - `usesCleartextTraffic="true"` (şifresiz HTTP izni) açık mı?
3. **Kod ve Sabit Sır İncelemesi (JADX / MobSF):**
   - Gömülü API anahtarları, sabit parolalar, zayıf kriptografi kullanımı, güvensiz WebView ayarları (`setJavaScriptEnabled`, `addJavascriptInterface`).

## 4. Dinamik Analiz ve Ağ Trafiği İncelemesi
- **Log Sızıntısı:** `adb logcat` ile uygulamanın çalışma sırasında parola, token veya hassas veri yazdırıp yazdırmadığını incele.
- **Yerel Veri Depolama:** Uygulamanın `SharedPreferences`, SQLite veritabanları ve harici depolamada hassas veriyi şifresiz saklayıp saklamadığını kontrol et.
- **Ağ Trafiği (MITM Proxy):** Test cihazında kendi proxy sertifikanı tanımlayarak TLS yapılandırmasını, sertifika sabitlemeyi (certificate pinning) ve API uç noktalarının yetkilendirme kontrollerini doğrula.

## 5. Öğrenme İçin Önerilen Yasal Mobil CTF / Lab Uygulamaları
- **OWASP MSTG Hacking Playground / UnCrackable Apps**
- **DIVA (Damn Insecure and Vulnerable App)**
- **InsecureShop / InjuredAndroid**
- **TryHackMe & Hack The Box Mobile Challenges**
