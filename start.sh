#!/bin/sh
# Jalankan server PO Token lokal untuk yt-dlp, lalu aplikasi utama.
if [ -f /opt/bgutil/server/build/main.js ] && command -v node >/dev/null 2>&1; then
  # Buang log server PO Token agar nilai token tidak tertulis ke log deploy.
  node /opt/bgutil/server/build/main.js --host 127.0.0.1 --port 4416 >/dev/null 2>&1 &
fi
exec gunicorn --workers 1 --threads 8 --timeout 600 --bind "0.0.0.0:${PORT:-5000}" app:app
