---
title: KlipKu YouTube
emoji: ✂️
colorFrom: red
colorTo: gray
sdk: docker
app_port: 5000
pinned: false
---

# KlipKu — Aplikasi Web Python Pengambil Klip YouTube

Aplikasi web berbasis **Python (Flask)** untuk mengambil potongan video
YouTube: tempel tautan, pratinjau video, tentukan waktu mulai dan selesai,
pilih format (MP4/WebM/MP3) dan kualitas, lalu unduh klipnya. Server hanya
mengunduh potongan yang diminta memakai `yt-dlp` dan FFmpeg.

Gunakan hanya untuk video milikmu sendiri atau yang kamu punya izin untuk
mengunduh dan memotongnya.

## Fitur

- Pratinjau video YouTube langsung di halaman
- Info judul, kanal, dan durasi video
- Waktu potong format `mm:ss` atau `hh:mm:ss`, lengkap dengan slider
- Format hasil MP4, WebM, atau MP3 (audio saja)
- Kualitas maksimal 360p sampai terbaik
- Klip maksimal 10 menit, progres proses tampil di halaman
- File hasil di server dihapus otomatis setelah 1 jam

## Menjalankan di komputer sendiri

Syarat: Python 3.10+ dan FFmpeg terpasang.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Buka http://localhost:5000 di browser.

## Deploy online

### Render (paling mudah, ada paket gratis)

1. Unggah folder ini ke repository GitHub.
2. Di Render, pilih **New > Blueprint**, hubungkan repository tersebut.
   File `render.yaml` dan `Dockerfile` sudah disiapkan, termasuk FFmpeg.
3. Setelah deploy selesai, aplikasi bisa dibuka dari URL Render kamu.

### Railway / Fly.io / VPS dengan Docker

```bash
docker build -t klipku .
docker run -p 5000:5000 klipku
```

Di platform yang membaca `Procfile`, perintah web sudah disiapkan, tetapi
pastikan FFmpeg tersedia di lingkungan tersebut (Dockerfile adalah cara
paling pasti).

## Catatan penting

- Sebagian video tidak bisa diunduh dari server: video privat, dibatasi
  wilayah/usia, atau YouTube meminta verifikasi bot pada IP datacenter.
  Bila itu terjadi, aplikasi menampilkan pesan yang jelas. Menjalankan
  aplikasi di komputer sendiri atau server IP residensial biasanya lancar.
- `yt-dlp` perlu diperbarui berkala mengikuti perubahan YouTube:
  `pip install -U yt-dlp`.
- Untuk pemakaian publik yang ramai, tambahkan batas laju (rate limit),
  antrean pekerjaan, dan penyimpanan objek; versi ini dibuat sederhana
  untuk pemakaian pribadi/kelompok kecil.
