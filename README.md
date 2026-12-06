# 🩷 Pink World — AI Reels Autopilot

**A fully autonomous, serverless content studio that writes, films and publishes one Instagram Reel every day — with zero human input.**

Every day at 12:00 (Istanbul), a Cloud Run Job wakes up, invents a brand-new creative concept, turns it into a cinematic 9:16 video with native ASMR sound using **Google Veo 3.1 Lite**, writes a Turkish caption with **Claude**, and publishes it to [**@pinkworldturkey**](https://www.instagram.com/pinkworldturkey) through the official **Instagram Graph API**. You get a Telegram message when it starts, what it is making, and the link when it goes live.

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="Google Cloud" src="https://img.shields.io/badge/Google%20Cloud-Run%20Jobs%20%7C%20Scheduler%20%7C%20Firestore-4285F4?logo=googlecloud&logoColor=white">
  <img alt="Veo" src="https://img.shields.io/badge/Video-Veo%203.1%20Lite-EA4335?logo=google&logoColor=white">
  <img alt="Claude" src="https://img.shields.io/badge/LLM-Claude-D97757?logo=anthropic&logoColor=white">
  <img alt="Instagram" src="https://img.shields.io/badge/Instagram-Graph%20API-E4405F?logo=instagram&logoColor=white">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-container-2496ED?logo=docker&logoColor=white">
</p>

> 🇹🇷 **Kısaca:** Her gün saat 12:00'de kendi kendine yeni bir fikir bulan, yapay zekâ ile sesli dikey video üreten, Türkçe açıklamasını yazan ve Instagram'da Reels olarak paylaşan, tamamen sunucusuz (serverless) bir içerik otomasyonu. İnsan müdahalesi gerektirmez; her adımı kaydeder, hata olursa kaldığı yerden devam eder ve Telegram'dan haber verir.

---

## ✨ What it does

| | |
|---|---|
| 🧠 **Invents** | Picks a never-before-used *object × action × subject* combination (e.g. *pink rose-quartz crystal × cracking × manicured hand*), adds a seasonal mood, and avoids anything used in the last 30 days. |
| ✍️ **Writes** | Claude turns it into a Veo prompt that matches the account's signature look — extreme macro, the exact moment a pink object breaks, particles frozen mid-air, 85 mm bokeh — plus motion and ASMR sound direction. It also writes a warm Turkish caption and a TR/EN hashtag mix. |
| 🎬 **Films** | Veo 3.1 Lite on Vertex AI renders an 8-second 1080p vertical video **with generated audio**, written straight to Cloud Storage. |
| 📤 **Publishes** | A short-lived signed URL is handed to the Instagram Graph API → `REELS` container → wait for processing → publish → permalink. |
| 🔔 **Reports** | Telegram: 🎬 started → 📝 today's topic → ✅ live link (or ❌ which step failed and why). |

## 🏗️ Architecture

```mermaid
flowchart LR
    S[⏰ Cloud Scheduler<br/>12:00 Europe/Istanbul] --> J[🐳 Cloud Run Job]
    J --> P[🧠 Prompt engine<br/>topics.yaml + history]
    P --> C[✍️ Claude API<br/>prompt + TR caption]
    C --> V[🎬 Vertex AI<br/>Veo 3.1 Lite · 9:16 · audio]
    V --> G[(☁️ Cloud Storage<br/>30-day lifecycle)]
    G --> U[🔗 V4 signed URL<br/>signed via IAM]
    U --> I[📤 Instagram Graph API<br/>REELS → publish]
    J <--> F[(🔥 Firestore<br/>daily run state)]
    J <--> K[🔐 Secret Manager]
    J --> T[🔔 Telegram bot]
```

## 🛠️ Engineering highlights

- **Idempotent by design** — one Firestore document per day. If today's Reel is already published, a re-run is a no-op, so a retry can never double-post.
- **Resumable pipeline** — every step (prompt → video → container → publish) is checkpointed. If Instagram fails after a video was rendered, the retry reuses the video instead of paying for a new one.
- **Self-healing on content filters** — if Veo's safety filter rejects a prompt, the combination is blacklisted for the day and a fresh concept is generated (up to 3 attempts).
- **Creative memory** — recently used combinations and titles are fed back to the model so the feed never repeats itself.
- **Zero secrets in code** — API keys and the Instagram token live in Secret Manager and are injected at runtime. A setup script validates every credential against its real API *before* storing it, and never prints a value.
- **Token that never silently dies** — Instagram-Login tokens are auto-refreshed and written back as a new secret version; Facebook-Login tokens are converted into a non-expiring Page / System-User token during setup.
- **Least-privilege service account** — the job runs as a dedicated identity with only the roles it needs; signed URLs are produced through the IAM `signBlob` API, so no key files exist anywhere.
- **Cost guard-rails** — videos auto-delete from the bucket after 30 days, generation retries are capped, and a dry-run mode exercises everything except publishing.
- **Official APIs only** — no password-based bots or scraping, so the account is never put at risk.

## 📁 Project structure

```
├── src/
│   ├── main.py            # orchestrator: idempotent, resumable daily pipeline (+ --dry-run, --prompt-only)
│   ├── prompt_engine.py   # topic picker + Claude prompt/caption generation
│   ├── video_gen.py       # Veo 3.1 Lite on Vertex AI (async operation polling, safety-filter handling)
│   ├── storage.py         # V4 signed URLs signed through IAM (no key files)
│   ├── instagram.py       # Graph API: container → status polling → publish, token refresh
│   ├── state.py           # Firestore run history
│   ├── notify.py          # Telegram notifications (never breaks the pipeline)
│   └── config.py
├── data/
│   ├── reference_prompts.md   # the account's signature style (few-shot examples)
│   └── topics.yaml            # objects × actions × subjects × seasonal moods
├── scripts/
│   ├── setup_secrets.py   # validate every credential, then push to Secret Manager
│   └── deploy.ps1         # build → push → Cloud Run Job → Cloud Scheduler
├── docs/FAZLAR.md         # phased project plan (Turkish)
├── Dockerfile
└── .env.example
```

## 🚀 Run it yourself

**Prerequisites:** a Google Cloud project with billing, `gcloud` + Docker, an Instagram Business/Creator account with a Meta app (`instagram_business_content_publish` or `instagram_content_publish`), an Anthropic API key, and a Telegram bot.

```bash
# 1. Enable APIs
gcloud services enable aiplatform.googleapis.com run.googleapis.com cloudscheduler.googleapis.com \
  storage.googleapis.com secretmanager.googleapis.com firestore.googleapis.com artifactregistry.googleapis.com

# 2. Create the runtime identity, bucket, Firestore DB and image registry (region: us-central1, where Veo Lite runs)
gcloud iam service-accounts create pinkworld-runner
#    roles: aiplatform.user, secretmanager.secretAccessor, secretmanager.secretVersionAdder,
#           datastore.user, run.invoker, logging.logWriter, storage.objectAdmin (bucket),
#           iam.serviceAccountTokenCreator (on itself, for signed URLs)
gcloud storage buckets create gs://YOUR_BUCKET --location=us-central1
gcloud firestore databases create --location=us-central1
gcloud artifacts repositories create pinkworld --repository-format=docker --location=us-central1

# 3. Credentials: fill .env, then validate + upload to Secret Manager
cp .env.example .env
python scripts/setup_secrets.py

# 4. Deploy the job and the daily 12:00 trigger
./scripts/deploy.ps1

# 5. Try it without posting
gcloud run jobs execute pinkworld-daily --region us-central1 --args="python,-m,src.main,--dry-run"
```

Change the vibe by editing `data/reference_prompts.md` (style) and `data/topics.yaml` (what gets filmed).

## 🗺️ Roadmap

- [ ] Instagram Insights feedback loop — weight topic choices by real engagement
- [ ] Cross-post to YouTube Shorts and TikTok
- [ ] A small buffer of pre-rendered backup videos for days when generation fails

## 🔐 Privacy

The app only publishes to its owner's account and stores no data about other users. Privacy policy: <https://producing.global/privacy-policy>

---

<p align="center">Built with ☁️ Google Cloud · 🎬 Veo · ✍️ Claude — and a lot of pink.</p>
