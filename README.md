# trend2video

Mesin pembuatan konten affiliate berbasis tren.

```text
Trend → produk affiliate → script → approval Telegram → video → Telegram
```

CLI adalah interface utama. Upload ke TikTok, Shopee Video, dan YouTube tetap dilakukan manual oleh user. Telegram, web GUI, dan Hermes bersifat opsional/rencana.

## Status project

Sudah tersedia:

- OpenRouter client;
- model LLM berbeda per task;
- mode `affiliate_review`, `product_review`, `edukasi`, dan `storytelling`;
- script generator JSON;
- claim validator awal;
- Telegram test message;
- Telegram script approval;
- penyimpanan job dan status approval.
- pre-video readiness gate;
- mock video renderer berbasis FFmpeg;
- pengiriman mock MP4 ke Telegram.
- local trend/product discovery dan scoring;

Belum tersedia:

- trend discovery dari sumber platform/API;
- pencarian produk affiliate otomatis;
- video provider asli;
- workflow video lengkap.

## 1. Instalasi

```bash
cd /Drive/D/trend2video
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
cp .env.example .env
```

Setiap membuka terminal baru, cukup jalankan:

```bash
cd /Drive/D/trend2video
source .venv/bin/activate
```

`pip install -e .` cukup dijalankan sekali, atau ketika dependency berubah.

## 2. Konfigurasi `.env`

```env
OPENROUTER_API_KEY=...
OPENROUTER_DISCOVERY_MODEL=openrouter/free
OPENROUTER_SCRIPT_MODEL=openrouter/free
OPENROUTER_VISION_MODEL=nvidia/nemotron-3.5-super-vl:free

# Optional; leave empty while using local/manual trend files.
YOUTUBE_API_KEY=
TIKTOK_API_KEY=
SHOPEE_API_KEY=
SHOPEE_AFFILIATE_ID=
TIKTOK_AFFILIATE_ID=

TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...
```

Jangan commit `.env`. API key trend dan video bersifat opsional; workflow lokal/manual tetap dapat berjalan tanpa key tersebut.

## 3. Pemeriksaan awal

```bash
trend2video status
trend2video states
trend2video test-llm
trend2video test-telegram
```

Output `test-llm` yang diharapkan:

```text
OPENROUTER_OK
```

`test-telegram` mengirim pesan uji ke Telegram.

## 4. Generate script

```bash
trend2video generate-script \
  --mode affiliate_review \
  --trend "meja kerja rapi" \
  --product "organizer kabel meja" \
  --price "Rp29.000" \
  --commission "12%" \
  --product-facts "Organizer kabel untuk menjaga kabel tetap rapi di meja." \
  --duration 20
```

Durasi menerima nilai 10–60 detik dan default-nya 20 detik. Durasi 20 detik dipilih agar hook, manfaat utama, visual, dan CTA tetap padat tanpa terlalu panjang.

Mode yang tersedia:

- `affiliate_review`: fokus konversi dan disclosure affiliate;
- `product_review`: review informatif dan seimbang;
- `edukasi`: fokus pengetahuan;
- `storytelling`: produk dimasukkan ke dalam cerita.

Output berisi hook, angle, narasi, scenes, caption, CTA, disclosure, dan `validation`. Jika `validation.valid` bernilai `false`, script harus diperiksa atau dibuat ulang.

## 5. Trend collection, analysis, dan ranking

Ketiga tahap ini dipisahkan agar setiap tahap dapat diulang sendiri. Untuk versi sekarang, source aktif hanya `manual` dan `google-trends`. Keduanya tidak membutuhkan API key.

Collect raw trends:

```bash
trend2video collect-trends \
  --source local \
  --input data/trends/sources/local.example.json
```

Untuk trend yang Anda kumpulkan sendiri, salin atau edit `data/trends/sources/manual.json`, lalu jalankan:

```bash
trend2video collect-trends \
  --source manual \
  --input data/trends/sources/manual.json
```

Atau ambil Trending Now Google Trends berdasarkan negara (default `ID`):

```bash
trend2video collect-trends --source google-trends
```

Pengaturan opsional di `.env`: `GOOGLE_TRENDS_GEO`, `GOOGLE_TRENDS_MAX_RESULTS`, dan `GOOGLE_TRENDS_FEED_URL`. Setelah collection, lanjutkan dengan `analyze-trends` dan `rank-trends` seperti biasa.

Filter trend dengan AI terlebih dahulu:

```bash
trend2video filter-trends \
  --input data/trends/raw/google-trends.json
```

Hasilnya disimpan di `data/trends/filtered/`. Trend yang tidak punya peluang produk affiliate akan dibuang.

Analisis trend yang sudah lolos filter:

```bash
trend2video analyze-trends \
  --input data/trends/filtered/google-trends.json
```

Saat analisis, sistem memberi setiap trend kategori dari daftar `TREND_CATEGORIES` di `.env`. User tidak perlu menentukan niche di awal; gunakan `auto`/`all` untuk melihat semua kategori, atau filter saat ranking:

```bash
trend2video rank-trends \
  --input data/trends/analyzed/google-trends.json \
  --category elektronik \
  --top 5
```

Daftar kategori dapat diubah melalui `TREND_CATEGORIES`. Nilai default mencakup rumah tangga, dapur, elektronik, gadget, komputer, fashion, kecantikan, kesehatan, fitness, ibu dan anak, otomotif, hobi, hewan peliharaan, makanan dan minuman, perjalanan, dan perlengkapan kantor.

Rank hasil analisis dan tampilkan top 5:

```bash
trend2video rank-trends \
  --input data/trends/analyzed/local.json \
  --top 5
```

Hasil disimpan bertahap di `data/trends/raw/`, `data/trends/analyzed/`, dan `data/trends/ranked/`.

Pilih satu trend dari hasil ranking:

```bash
trend2video select-trend \
  --input data/trends/ranked/local.json \
  --rank 1
```

Trend pilihan disimpan di `data/trends/selected.json` dan memiliki status `TREND_SELECTED`. File ini menjadi input untuk product discovery berikutnya.

Cari produk yang cocok dengan trend pilihan:

```bash
trend2video discover \
  --trend-file data/trends/selected.json \
  --products-file data/products/products.example.json
```

Hasil opportunity disimpan di `data/opportunities/`. Pilih atau approve opportunity tersebut sebelum membuat script.

Validasi data produk sebelum discovery:

```bash
trend2video validate-products \
  --products-file data/products/products.example.json
```

Produk wajib memiliki `name`, `facts`, `affiliate_url`, rating 0–5, dan `commission_rate` numerik. Field `sold_count` dan `visual_potential` bersifat opsional, tetapi meningkatkan kualitas ranking.

Schema normalisasi produk tersedia di `src/trend2video/discovery/schema.py`:

```json
{
  "name": "Organizer Kabel Meja",
  "category": "workspace desk organizer",
  "keywords": ["meja", "kabel", "rapi"],
  "facts": "Organizer kabel untuk menjaga kabel tetap rapi di meja.",
  "price": "Rp29.000",
  "commission_rate": 12,
  "rating": 4.8,
  "sold_count": 1250,
  "visual_potential": 85,
  "images": [],
  "affiliate_url": "https://example.com/affiliate",
  "source": "manual"
}
```

Scoring produk sekarang memakai:

```text
35% relevansi trend
20% rating
20% komisi
15% jumlah terjual
10% potensi visual
```

Untuk testing satu trend secara manual, command berikut tetap tersedia:

```bash
trend2video analyze-trend \
  --trend "meja kerja rapi" \
  --context "Banyak video before-after workspace muncul di feed minggu ini."
```

Output disimpan di `data/trends/` dan berisi audience, pain points, keywords, kategori produk, trend score, confidence, serta recommended angles.

## 6. Discovery produk

Tahap discovery mencocokkan trend dengan kandidat produk affiliate, lalu memberi skor relevansi, rating, dan komisi. Untuk testing awal, gunakan file contoh:

```bash
trend2video discover \
  --trend-file data/trends/meja_kerja_rapi.json \
  --products-file data/products/products.example.json
```

Command ini menggunakan topic, keywords, pain points, product categories, dan recommended angles dari hasil `analyze-trend`. Hasil disimpan di `data/opportunities/` dan menampilkan `opportunity_id`, product data, score, serta recommended angle. Untuk testing sederhana, `--trend "..."` tetap dapat digunakan. Produk affiliate asli dapat menggantikan `data/products/products.example.json` setelah adapter platform tersedia.

Kirim opportunity terbaik ke Telegram:

```bash
trend2video send-opportunity \
  --file data/opportunities/workspace_organization.json \
  --index 0
```

Tunggu approval produk:

```bash
trend2video wait-opportunity \
  --opportunity-id OPP_ID_ASLI \
  --timeout 300
```

Status akan berubah menjadi `OPPORTUNITY_APPROVED` atau `OPPORTUNITY_REJECTED`. Hanya opportunity yang disetujui yang boleh diteruskan ke script job.

Buat script job dari opportunity yang sudah disetujui:

```bash
trend2video create-script-from-opportunity \
  --opportunity-id opp_0b7c0a41a5 \
  --duration 20
```

Command ini mengambil data trend dan produk dari opportunity, membuat script dengan mode `affiliate_review`, menyimpan job baru, dan mengirimkannya ke Telegram untuk approval script.

## 7. Buat job dan minta approval

```bash
trend2video create-script-job \
  --mode affiliate_review \
  --trend "meja kerja rapi" \
  --product "organizer kabel meja" \
  --price "Rp29.000" \
  --commission "12%" \
  --product-facts "Organizer kabel untuk menjaga kabel tetap rapi di meja." \
  --duration 20
```

Command ini melakukan generate, validasi, dan menyimpan job. Secara default tidak membutuhkan Telegram. Output memberikan `job_id`, misalnya:

```text
job_id=job_abc123
state=SCRIPT_PENDING_APPROVAL
```

Tekan tombol Telegram:

```text
✅ Approve Script
❌ Reject
🔄 Regenerate
```

Kemudian jalankan:

```bash
trend2video wait-approval --job-id job_abc123 --timeout 300
```

Status job diperbarui otomatis:

```text
approve    → SCRIPT_APPROVED
reject     → REJECTED
regenerate → SCRIPT_PENDING_APPROVAL
```

File job disimpan di `data/jobs/` dan tidak dimasukkan Git.

Approve atau reject dari terminal:

```bash
trend2video approve-opportunity --id opp_abc123
trend2video reject-opportunity --id opp_abc123
trend2video approve-script --job-id job_abc123
trend2video reject-script --job-id job_abc123
```

Jika ingin mengirim script ke Telegram, tambahkan option eksplisit:

```bash
trend2video create-script-job ... --send-telegram
```

## 8. Gate sebelum video

Setelah script di-approve, periksa kesiapan job:

```bash
trend2video validate-job --job-id job_abc123
```

Job harus menghasilkan:

```json
{
  "ready": true,
  "issues": []
}
```

Periksa tool rendering lokal:

```bash
trend2video check-video-tools
```

Output ideal:

```text
ffmpeg=/usr/bin/ffmpeg
```

## 9. Uji video tanpa API berbayar

Jika readiness check berhasil, buat video mock dengan FFmpeg:

```bash
trend2video generate-mock-video --job-id job_abc123
```

Video disimpan di `outputs/<job_id>/mock.mp4` dan job berubah menjadi `VIDEO_PENDING_APPROVAL`. Kirim video ke Telegram:

```bash
trend2video send-video --job-id job_abc123
```

Mock video hanya untuk menguji pipeline. Video API asli akan menggantikan tahap ini setelah provider dipilih.

## Workflow saat ini

```text
Generate script → Claim validation → Telegram approval → SCRIPT_APPROVED
```

Tahap berikutnya:

```text
SCRIPT_APPROVED → Video provider → FFmpeg/Remotion
→ Video approval Telegram → Kirim video final
```

## Provider

OpenRouter digunakan untuk discovery, product matching, script, storyboard, dan analisis gambar. Provider dan model dapat dipilih per task melalui `config/pipeline.yaml`.

Provider video yang direncanakan:

- Google Veo API;
- Runway;
- HeyGen;
- Pika.

Video API asli belum diaktifkan pada tahap sekarang. Untuk testing, gunakan `mock_ffmpeg`.

Integrasi TikTok, YouTube, dan Shopee sengaja ditunda sampai kebutuhan API/key-nya jelas. Jangan gunakan ketiganya dalam workflow sekarang. Source aktif:

```bash
trend2video collect-trends --source manual --input data/trends/sources/manual.json
trend2video collect-trends --source google-trends
```

## Test otomatis

Jalankan test core tanpa API:

```bash
python -m unittest discover -s tests -v
```

Test mencakup collection lokal, parser JSON, ranking trend, product discovery, product validation, claim validator, video readiness, dan state transition.

## Workflow interaktif CLI

Untuk menjalankan seluruh pipeline tanpa Telegram:

```bash
trend2video run \
  --source local \
  --input data/trends/sources/local.example.json \
  --products-file data/products/products.example.json \
  --top 5 \
  --duration 20
```

CLI akan menampilkan top trend, meminta pilihan trend, menampilkan produk yang cocok, meminta pilihan produk, membuat script, lalu meminta approval script. Jika disetujui dan valid, mock video FFmpeg dibuat otomatis.

Command `run` juga menyimpan checkpoint:

```text
data/trends/raw/<source>.json
data/trends/analyzed/<source>.json
data/trends/ranked/<source>.json
data/trends/selected.json
```

Jika proses berhenti setelah salah satu tahap, file checkpoint dapat dipakai untuk menjalankan ulang tahap tersebut secara manual tanpa mengulang collection atau analysis.

Lanjutkan workflow dari trend yang sudah dipilih:

```bash
trend2video resume \
  --products-file data/products/products.example.json \
  --duration 20
```

`resume` membaca `data/trends/selected.json`, sehingga tidak mengulang collection, analysis, atau ranking. CLI akan melanjutkan dari product discovery sampai mock video.

## Struktur penting

```text
src/trend2video/llm/       LLM provider, mode, script, validator
src/trend2video/telegram/  Telegram message dan approval
src/trend2video/workflow/  Job state dan transition
config/               Pipeline dan mode
data/jobs/            Job JSON lokal
```

Docker tidak diperlukan untuk development lokal. Hermes dapat ditambahkan kemudian sebagai orchestrator, tetapi CLI tetap menjadi cara utama menjalankan project.

## Rencana interface

Saat ini tidak ada GUI. Core workflow dirancang agar dapat digunakan oleh beberapa channel:

```text
Core workflow
├── CLI      (aktif)
├── Web GUI  (rencana, kemungkinan Streamlit untuk MVP)
├── Telegram (opsional)
└── Hermes   (opsional sebagai orchestrator)
```

Channel hanya menangani input/output dan approval. Trend analysis, product matching, script generation, validation, job state, dan rendering tetap berada di core package. Dengan pemisahan ini, GUI web atau Telegram nantinya tidak perlu mengganti logic utama.

Kontrak interface awal tersedia di `src/trend2video/channels/base.py`. Implementasi CLI disiapkan di `src/trend2video/channels/cli.py`; implementasi web belum dibuat.
