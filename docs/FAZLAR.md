# Pink World Turkey — Günlük Otomatik Reels Sistemi

**Amaç:** Her gün saat **12:00 (Türkiye, UTC+3)** otomatik olarak:
1. Mevcut 5 prompt'un tarzında **yeni ve tekrar etmeyen** bir prompt üretmek,
2. Bu prompt ile **Google Veo 3 Lite** üzerinden dikey (9:16) bir video üretmek,
3. Açıklama (caption) + hashtag yazmak,
4. Videoyu **@pinkworldturkey** hesabında Reels olarak paylaşmak.

**Toplam: 7 faz** (Faz 0–6) + 1 opsiyonel faz (Faz 7).

---

## Genel Mimari

```
[Zamanlayıcı 12:00]
      │
      ▼
[1. Prompt Motoru] ──► Claude API (stil şablonu + geçmiş prompt'lar)
      │
      ▼
[2. Video Üretimi] ──► Gemini API / Vertex AI → Veo 3 Lite (9:16, sesli)
      │
      ▼
[3. Depolama]      ──► Bulut depolama (public / imzalı URL)
      │
      ▼
[4. Caption]       ──► Claude API (TR/EN açıklama + hashtag)
      │
      ▼
[5. Yayınlama]     ──► Instagram Graph API (REELS container → publish)
      │
      ▼
[6. Kayıt + Bildirim] ──► history.json + Telegram/e-posta bildirimi
```

**Önerilen dil:** Python 3.11+

**Önerilen klasör yapısı:**
```
pinkworldturkey/
├── pinkworldturkey.md        # mevcut 5 referans prompt (stil kaynağı)
├── FAZLAR.md                 # bu doküman
├── .env                      # API anahtarları (ASLA paylaşılmaz / commit edilmez)
├── config.yaml               # saat, dil, hashtag havuzu, ayarlar
├── data/
│   ├── history.json          # üretilen tüm prompt/video/post kayıtları
│   └── topics.yaml           # konu havuzu (obje + eylem + özne listeleri)
├── output/                   # üretilen videolar (yerel kopya)
├── src/
│   ├── prompt_engine.py      # Faz 1
│   ├── video_gen.py          # Faz 2
│   ├── storage.py            # Faz 3
│   ├── caption.py            # Faz 4 (Faz 1 ile birlikte de olabilir)
│   ├── instagram.py          # Faz 4
│   ├── notify.py             # Faz 6
│   └── main.py               # tüm akışı sırayla çalıştırır
└── logs/
```

---

## Faz 0 — Hesaplar, Erişimler ve Hazırlık

**Hedef:** Kod yazmadan önce tüm API erişimlerinin hazır olması.

| # | Görev | Not |
|---|-------|-----|
| 0.1 | Instagram hesabını **Business** veya **Creator** hesaba çevir | Kişisel hesap API ile paylaşım yapamaz |
| 0.2 | (Facebook Login yolu seçilirse) Instagram'ı bir **Facebook Sayfası**na bağla | "Instagram API with Instagram Login" yolunda Sayfa gerekmez |
| 0.3 | **Meta for Developers**'da uygulama oluştur | `developers.facebook.com` |
| 0.4 | İzinler: `instagram_business_basic`, `instagram_business_content_publish` (veya FB yolu için `instagram_basic`, `instagram_content_publish`, `pages_show_list`) | Kendi hesabın için App Review gerekmez (geliştirici modu yeterli) |
| 0.5 | **Long-lived access token** al (60 gün geçerli) + Instagram User ID'yi not et | Faz 4'te otomatik yenileme eklenecek |
| 0.6 | **Google AI Studio** (Gemini API) veya **Google Cloud Vertex AI** üzerinden Veo erişimi + API anahtarı | Faturalandırma (billing) açık olmalı |
| 0.7 | Veo 3 Lite'ın **tam model ID**'sini ve **saniye başı fiyatını** dokümantasyondan doğrula | Model adları sık değişiyor (ör. `veo-3.x-lite-...`) |
| 0.8 | **Anthropic (Claude) API** anahtarı al | Prompt + caption üretimi için |
| 0.9 | Bulut depolama seç: **Cloudflare R2**, **AWS S3** veya **Google Cloud Storage** | Instagram videoyu bir **public URL**'den çeker |
| 0.10 | Bildirim kanalı: **Telegram bot** (önerilen) veya e-posta | Hata/başarı mesajları için |

**Çıktı:** `.env` dosyası (anahtarlar), tüm hesapların test edilmiş olması.

**Maliyet notu:** Günde 1 video × 30 gün = ayda ~30 Veo üretimi. Başarısız/yeniden denenen üretimler de ücretlendirilir; bütçe limiti koy.

---

## Faz 1 — Prompt Motoru (Stil Kopyalayan Prompt Üretici)

**Hedef:** Her gün, mevcut 5 prompt'un "imza tarzına" sadık ama **içeriği farklı** yeni bir prompt üretmek.

### 1.1 Stil DNA'sının çıkarılması
Mevcut 5 prompt'un ortak kalıbı:
- **Açılış:** "A vertically oriented, ultra-high-resolution, award-winning fine-art ... magazine cover ... Pinterest-worthy luxury editorial aesthetic"
- **Çekirdek:** Ekstrem makro yakın çekim + **pembe bir objenin kırılma / ısırılma / kopma anı** (ASMR hissi)
- **Özne:** El, dudak/ağız (yüz görünmeden), hayvan, bebek eli
- **Fizik:** Havada asılı kalan parçacıklar (toz, kırıntı, glitter, damla)
- **Palet:** Kilitli pembe tonlar (rose-pink, blush, bubblegum, ruby) + sıcak doğal tonlar
- **Kamera:** 85mm macro, shallow depth of field, bokeh, doğal yumuşak gün ışığı
- **Arka plan:** Bulanık pastel pembe stüdyo / atölye
- **Kapanış:** "Against a dark charcoal top header in the 3:4 vertical frame"

### 1.2 Konu havuzu (`data/topics.yaml`)
Rastgele kombinasyon için listeler:
- **Pembe objeler:** makaron, pamuk şeker, sabun, mum, kristal, buz, jöle, tebeşir, ruj, macaron kulesi, cam süs, karpuz, ejder meyvesi...
- **Eylemler:** ısırma, kırma, kesme, koparma, ezme, eritme, sıkma, dökülme
- **Özneler:** manikürlü el, dudaklar, kedi, köpek yavrusu, bebek eli, tavşan
- **Mevsim/özel gün etiketi:** Yılbaşı, Sevgililer Günü, bahar vb. (tarihe göre otomatik)

### 1.3 Claude API ile üretim
- Sistem prompt'u = Stil DNA + 5 örnek prompt (few-shot)
- Girdi = seçilen konu kombinasyonu + son 30 günün prompt özetleri (tekrar etmesin diye)
- Çıktı = **JSON**: `{ "prompt": "...", "title": "...", "subject": "...", "object": "..." }`

### 1.4 Kurallar / filtreler
- **"3:4 vertical frame" → "9:16 vertical frame"** olarak değiştirilmeli (Reels formatı 9:16; Veo da 9:16 üretir).
- Video modeli için prompt'a **hareket ve ses** tarifi eklenmeli (mevcut prompt'lar fotoğraf dili ile yazılmış): ör. *"slow-motion, the camera slowly pushes in; crisp ASMR crunch sound"*.
- **Tekrar kontrolü:** aynı obje+eylem kombinasyonu son 30 günde kullanıldıysa yeniden seç.
- **Güvenlik filtresi:** Veo, **bebek/çocuk** ve tanınabilir kişi içeren prompt'ları reddedebilir (Post 5 bebek eli içeriyor). Reddedilen kategoriler için yedek (fallback) prompt stratejisi.

**Çıktı:** `prompt_engine.py` → her çağrıda geçerli, özgün, Veo'ya hazır prompt.

---

## Faz 2 — Video Üretimi (Veo 3 Lite)

**Hedef:** Prompt'tan Reels'e uygun video dosyası elde etmek.

| # | Görev |
|---|-------|
| 2.1 | `google-genai` Python SDK kurulumu |
| 2.2 | `generate_videos` çağrısı: `aspect_ratio="9:16"`, çözünürlük 720p/1080p (Lite'ın desteklediğine göre), süre (~8 sn) |
| 2.3 | Üretim **asenkron**: işlem (operation) ID'si alınır, tamamlanana kadar **polling** (ör. 10 sn arayla, maks. 10 dk) |
| 2.4 | Videoyu `output/YYYY-MM-DD.mp4` olarak indir |
| 2.5 | **Doğrulama:** `ffprobe` ile süre, çözünürlük, codec (H.264 + AAC), ses kanalı kontrolü |
| 2.6 | Gerekirse **ffmpeg** ile dönüştürme (Instagram uyumlu: MP4, H.264, AAC, 30fps, 9:16) |
| 2.7 | **Hata yönetimi:** güvenlik reddi → Faz 1'den yeni prompt iste; zaman aşımı → 2 kez yeniden dene |
| 2.8 | (Opsiyonel) Logo/watermark veya kapak karesi (thumbnail) çıkarımı — ffmpeg ile |

**Not:** Veo 3 ailesi videoyla birlikte **ses** de üretir; ASMR kırılma sesi bu içerik tarzı için büyük avantaj — prompt'ta ses tarifini mutlaka ver.

**Çıktı:** `video_gen.py` → `output/2026-12-07.mp4` (doğrulanmış).

---

## Faz 3 — Depolama ve Public URL

**Hedef:** Instagram Graph API dosya yüklemeyi URL üzerinden ister; videonun internetten erişilebilir olması gerekir.

| # | Görev |
|---|-------|
| 3.1 | Videoyu bulut depolamaya yükle (R2 / S3 / GCS) |
| 3.2 | **Süreli imzalı URL** (ör. 1 saat) üret — kalıcı public klasöre gerek yok |
| 3.3 | URL'nin dışarıdan erişilebilir olduğunu `HEAD` isteği ile test et |
| 3.4 | Paylaşım tamamlandıktan sonra (opsiyonel) buluttaki dosyayı sil, yerel arşivi tut |

**Alternatif:** Instagram'ın **resumable upload** (`upload_type=resumable`) yöntemi ile dosyayı doğrudan yüklemek — depolama ihtiyacını kaldırır. Faz 4'te denenip hangisi daha stabilse o seçilebilir.

**Çıktı:** `storage.py` → `https://...signed-url.../2026-12-07.mp4`

---

## Faz 4 — Caption Üretimi ve Instagram'da Yayınlama

### 4.1 Caption + hashtag (Claude API)
- Prompt + konu bilgisinden kısa, estetik bir açıklama — **Türkçe** (karar)
- Emoji (🩷🎀✨) + soru/CTA ("Sence hangisi daha tatmin edici?")
- Hashtag: sabit havuz (`#pinkworldturkey #pinkaesthetic #asmr #satisfying ...`) + konuya özel 5–10 dinamik hashtag (toplam ≤ 30)

### 4.2 Instagram Graph API akışı (3 adım)
1. **Container oluştur:**
   `POST /{ig-user-id}/media` → `media_type=REELS`, `video_url=<signed-url>`, `caption=...`, `share_to_feed=true`
2. **Durum kontrolü (polling):**
   `GET /{container-id}?fields=status_code` → `FINISHED` olana kadar bekle (`ERROR` ise logla ve yeniden dene)
3. **Yayınla:**
   `POST /{ig-user-id}/media_publish` → `creation_id=<container-id>`
4. Dönen **media ID** ile permalink'i al ve kaydet.

### 4.3 Token yönetimi
- Long-lived token **60 günde** biter → her çalıştırmada kalan süreyi kontrol et, 15 günden az kaldıysa **otomatik yenile** ve `.env`/secret'ı güncelle.

### 4.4 Limit kontrolü
- `GET /{ig-user-id}/content_publishing_limit` ile 24 saatlik paylaşım kotasını kontrol et (günde 1 post için sorun olmaz, ama yeniden denemelerde önemli).

**Çıktı:** `caption.py`, `instagram.py` → canlı Reels + permalink.

---

## Faz 5 — Zamanlama ve Orkestrasyon (Her Gün 12:00)

**Hedef:** `main.py`'yi her gün otomatik çalıştırmak.

> **KARAR:** Google Cloud (Cloud Run Job + Cloud Scheduler), seçenek **A** — 12:00'de başlar, paylaşım birkaç dakika sonra. Aşağıdaki tablo referans için duruyor.

### Önemli zamanlama kararı
Video üretimi + Instagram işleme **5–15 dakika** sürebilir. "Tam 12:00'de paylaşım" isteniyorsa iki seçenek:
- **A) Basit:** 12:00'de başlat → paylaşım ~12:05–12:15 arası olur.
- **B) Tam saat (önerilen):** **11:30'da üretimi başlat**, videoyu hazırla, **tam 12:00'de** `media_publish` çağır.

### Çalışma ortamı seçenekleri

| Seçenek | Artı | Eksi |
|---------|------|------|
| **Windows Görev Zamanlayıcı** (bu bilgisayar) | Kurulumu en kolay, ücretsiz | Bilgisayar kapalı/uykuda ise **çalışmaz** |
| **GitHub Actions (cron)** — önerilen | Ücretsiz, bilgisayardan bağımsız, loglar hazır | Cron **UTC** çalışır (12:00 TR = `0 9 * * *` UTC), birkaç dk gecikme olabilir, `history.json` repo'ya commit edilmeli |
| **Google Cloud Run Jobs + Cloud Scheduler** | Veo ile aynı ekosistem, saat dilimi desteği (`Europe/Istanbul`), dakik | Kurulumu daha teknik, cüzi maliyet |

### Görevler
| # | Görev |
|---|-------|
| 5.1 | `main.py`: Faz 1 → 2 → 3 → 4 sırasıyla, her adım sonucu `history.json`'a yazılır |
| 5.2 | **İdempotency:** Aynı gün iki kez paylaşım olmasın (history'de bugünün kaydı varsa çık) |
| 5.3 | **Kaldığı yerden devam:** Video üretildi ama paylaşım başarısızsa, tekrar çalıştığında yeniden üretmeden paylaşımı dene |
| 5.4 | Seçilen ortamda zamanlayıcıyı kur, secret'ları (API anahtarları) güvenli şekilde tanımla |
| 5.5 | `--dry-run` modu: her şeyi yap ama paylaşma (test için) |

**Çıktı:** Her gün kendiliğinden çalışan sistem.

---

## Faz 6 — İzleme, Hata Yönetimi ve Bildirim

| # | Görev |
|---|-------|
| 6.1 | Her çalıştırma sonunda **Telegram bildirimi**: ✅ başarı (permalink + prompt) veya ❌ hata (hangi fazda, mesaj) |
| 6.2 | Dosya log'ları (`logs/YYYY-MM-DD.log`) |
| 6.3 | Yeniden deneme politikası: her faz için maks. deneme + üstel bekleme (exponential backoff) |
| 6.4 | **Yedek içerik (buffer):** Her zaman 1–2 adet önceden üretilmiş video hazırda tutulur; Veo o gün başarısız olursa yedek paylaşılır |
| 6.5 | Token süresi, Veo bütçesi ve depolama için **uyarı eşikleri** |
| 6.6 | 7 gün boyunca `--dry-run`, ardından 7 gün canlı izleme ile stabilite testi |

**Çıktı:** Sessizce bozulmayan, sorun olduğunda haber veren sistem.

---

## Faz 7 (Opsiyonel) — Onay Akışı ve Performans Geri Beslemesi

- ~~**İnsan onayı**~~ — kaldırıldı (karar: tam otomatik paylaşım).
- **Analitik:** Instagram Insights API ile her Reels'in izlenme / beğeni / kaydetme / paylaşım verilerini topla.
- **Öğrenen prompt motoru:** En iyi performans gösteren obje/eylem/özne kombinasyonlarının seçilme ağırlığını artır.
- **Çoklu platform:** Aynı videoyu TikTok / YouTube Shorts'a da gönderme.

---

## Faz Özeti ve Tahmini Süre

| Faz | Konu | Tahmini süre | Bağımlılık |
|-----|------|--------------|------------|
| 0 | Hesaplar & erişimler | 1–2 gün | — |
| 1 | Prompt motoru | 1 gün | 0 |
| 2 | Veo video üretimi | 1 gün | 0, 1 |
| 3 | Depolama & URL | 0.5 gün | 0 |
| 4 | Caption & Instagram yayınlama | 1–2 gün | 0, 2, 3 |
| 5 | Zamanlama & orkestrasyon | 1 gün | 1–4 |
| 6 | İzleme & bildirim | 1 gün + 2 hafta gözlem | 5 |
| 7 | (Opsiyonel) Onay & analitik | 2–3 gün | 6 |

---

## Riskler ve Dikkat Edilecekler

1. **Veo içerik politikası:** Bebek/çocuk, gerçek kişi veya marka içeren prompt'lar reddedilebilir → Faz 1'de filtre + fallback.
2. **Format farkı:** Mevcut prompt'lar 3:4 fotoğraf dili ile yazılmış; Reels için 9:16 ve hareket/ses tarifi şart.
3. **Token süresi:** Instagram token'ı 60 günde biter → otomatik yenileme olmazsa sistem sessizce durur.
4. **Instagram hesap güvenliği:** Resmi Graph API dışında (şifreyle giriş yapan botlar, ör. instagrapi) **kullanılmamalı** — hesap kısıtlanma/kapatılma riski.
5. **Maliyet kontrolü:** Google Cloud'da bütçe uyarısı ve günlük maksimum üretim sayısı koy.
6. **Gizlilik:** `.env` dosyası asla paylaşılmamalı veya GitHub'a yüklenmemeli (`.gitignore`).
7. **AI içerik etiketi:** Instagram, yapay zekâ ile üretilmiş içerikleri etiketleyebilir/etiketlenmesini isteyebilir — caption'da şeffaflık önerilir.

---

## ✅ Alınan Kararlar (2026-12-06)

| Konu | Karar | Sonuç |
|------|-------|-------|
| Çalışma ortamı | **Google Cloud** | Cloud Run Job + Cloud Scheduler (`Europe/Istanbul`) |
| Zamanlama | **12:00'de üretim başlar**, paylaşım birkaç dk sonra | Cron: `0 12 * * *` (İstanbul saati), paylaşım ~12:05–12:15 |
| Onay | **Tam otomatik** | Faz 7'deki onay akışı **kaldırıldı**; yalnızca analitik kısmı opsiyonel |
| Caption dili | **Türkçe** | Açıklama Türkçe; hashtag'ler Türkçe + uluslararası erişim için İngilizce karışık |
| Veo erişimi | **Vertex AI** (Google Cloud ile aynı proje) | Tek faturalandırma, servis hesabı ile kimlik doğrulama, API anahtarı gerekmez |
| Veo modeli | `veo-3.1-lite-generate-001` (preview) | Yalnızca `us-central1` → tüm altyapı bu bölgede |

### Kurulum durumu (2026-12-06)
- [x] Proje `project-e4b3659e-08f4-4634-953`, faturalandırma açık, API'ler etkin
- [x] Servis hesabı `pinkworld-runner`, bucket `pinkworldturkey-reels-e4b3659e` (30 günde otomatik silme), Firestore, Artifact Registry `pinkworld`
- [x] Kod: `src/` (Faz 1–6), `Dockerfile`, `scripts/setup_secrets.py`, `scripts/deploy.ps1`
- [ ] `.env` doldurulacak → `python scripts/setup_secrets.py` → `.\scripts\deploy.ps1` → dry-run testi

### Google Cloud'a göre netleşen mimari

| Bileşen | Google Cloud servisi |
|---------|----------------------|
| Kodun çalıştığı yer | **Cloud Run Jobs** (Docker konteyner, maks. 1 saat çalışma) |
| Zamanlayıcı | **Cloud Scheduler** → her gün 12:00 `Europe/Istanbul` |
| Video üretimi | **Vertex AI – Veo 3 Lite** |
| Video depolama + URL (Faz 3) | **Cloud Storage (GCS)** bucket + süreli imzalı URL |
| API anahtarları / token | **Secret Manager** (Claude anahtarı, Instagram token, Telegram token) |
| Geçmiş kayıtları (`history.json` yerine) | **Firestore** veya GCS'te `history.json` (Cloud Run diski kalıcı değil) |
| Loglar | **Cloud Logging** (otomatik) |
| Hata uyarısı | Telegram bildirimi + Cloud Monitoring alarmı (Job başarısız olursa) |
| Maliyet kontrolü | **Billing → Budget alert** (ör. aylık limit + %50/%90 uyarı) |

### Güncellenen Faz 0 yapılacakları (senin tarafında)
- [ ] Google Cloud projesi oluştur, **faturalandırmayı** aç, bütçe uyarısı koy
- [ ] API'leri etkinleştir: Vertex AI, Cloud Run, Cloud Scheduler, Cloud Storage, Secret Manager, Firestore
- [ ] Bilgisayara **Google Cloud CLI** (`gcloud`) kur ve `gcloud auth login` yap
- [ ] Instagram'ı **Business/Creator** hesaba çevir, Meta Developer uygulaması oluştur, long-lived token + IG User ID al
- [ ] **Anthropic (Claude) API** anahtarı al
- [ ] **Telegram bot** oluştur (@BotFather) ve kendi chat ID'ni al
