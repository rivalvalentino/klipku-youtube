"""KlipKu - aplikasi web Python untuk mengambil klip video YouTube.

Pengguna menempel tautan YouTube, memilih waktu mulai dan selesai, lalu
server mengunduh hanya potongan tersebut (yt-dlp + FFmpeg) dan
menyediakannya sebagai file MP4, WebM, atau MP3.

Gunakan hanya untuk video milik sendiri atau yang kamu punya izin untuk
mengunduh dan memotongnya.
"""
from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from flask import Flask, jsonify, render_template, request, send_file
from yt_dlp import YoutubeDL
from yt_dlp.utils import download_range_func

import editor

BASE_DIR = Path(__file__).resolve().parent
CLIP_DIR = BASE_DIR / "clips"
CLIP_DIR.mkdir(exist_ok=True)

MAX_CLIP_SECONDS = 10 * 60          # klip maksimal 10 menit
CLIP_TTL_SECONDS = 60 * 60          # file hasil dihapus setelah 1 jam

app = Flask(__name__)
jobs: dict[str, dict] = {}
jobs_lock = threading.Lock()

YOUTUBE_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
    "youtu.be", "www.youtu.be", "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}


def video_id_from_url(url: str) -> str | None:
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return None
    host = (parsed.hostname or "").lower()
    if host not in YOUTUBE_HOSTS:
        return None
    candidate = None
    if host.endswith("youtu.be"):
        candidate = parsed.path.strip("/").split("/")[0]
    elif parsed.path == "/watch":
        candidate = (parse_qs(parsed.query).get("v") or [None])[0]
    else:
        match = re.match(r"^/(?:shorts|live|embed|v)/([^/?#]+)", parsed.path)
        if match:
            candidate = match.group(1)
    if candidate and re.fullmatch(r"[A-Za-z0-9_-]{6,20}", candidate):
        return candidate
    return None


def parse_time(value) -> float | None:
    """Terima detik (90), mm:ss (1:30), atau hh:mm:ss (1:02:03)."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    parts = text.split(":")
    try:
        numbers = [float(p) for p in parts]
    except ValueError:
        return None
    if len(numbers) == 1:
        return numbers[0]
    if len(numbers) == 2:
        return numbers[0] * 60 + numbers[1]
    if len(numbers) == 3:
        return numbers[0] * 3600 + numbers[1] * 60 + numbers[2]
    return None


def format_duration(seconds: float | int | None) -> str:
    if not seconds:
        return "-"
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


COOKIE_FILE = BASE_DIR / "youtube-cookies.txt"


def prepare_cookie_file() -> Path | None:
    """Tulis cookies YouTube dari variabel lingkungan, bila disediakan.

    Isi YOUTUBE_COOKIES dengan teks cookies format Netscape, atau
    YOUTUBE_COOKIES_B64 dengan versi base64-nya. Cookies hanya dibaca dari
    lingkungan server dan tidak pernah ditampilkan aplikasi.
    """
    raw = os.environ.get("YOUTUBE_COOKIES", "").strip()
    encoded = os.environ.get("YOUTUBE_COOKIES_B64", "").strip()
    if encoded:
        try:
            raw = base64.b64decode(encoded).decode("utf-8", "replace").strip()
        except Exception:
            raw = ""
    if not raw:
        return None
    COOKIE_FILE.write_text(raw + "\n", encoding="utf-8")
    try:
        COOKIE_FILE.chmod(0o600)
    except OSError:
        pass
    return COOKIE_FILE


def base_ydl_options() -> dict:
    """Opsi bersama; klien alternatif membantu saat IP server ditandai bot."""
    options = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "extractor_args": {
            "youtube": {
                "player_client": ["visionos"],
            }
        },
    }
    cookie_file = prepare_cookie_file()
    if cookie_file:
        options["cookiefile"] = str(cookie_file)
    return options


def fetch_info(url: str) -> dict:
    options = {**base_ydl_options(), "skip_download": True}
    with YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=False)
    if info.get("_type") == "playlist":
        entries = [e for e in info.get("entries") or [] if e]
        if not entries:
            raise ValueError("Playlist kosong atau tidak bisa dibaca.")
        info = entries[0]
    return info


def cleanup_old_clips() -> None:
    now = time.time()
    for path in CLIP_DIR.iterdir():
        try:
            if path.is_file() and now - path.stat().st_mtime > CLIP_TTL_SECONDS:
                path.unlink()
        except OSError:
            pass


def set_job(job_id: str, **updates) -> None:
    with jobs_lock:
        if job_id in jobs:
            jobs[job_id].update(updates)


def run_clip_job(job_id: str, url: str, start: float, end: float,
                 fmt: str, quality: str, edit: dict | None = None) -> None:
    edit = edit or {}
    try:
        set_job(job_id, status="processing", progress=5,
                message="Menghubungi YouTube...")
        cleanup_old_clips()

        height = {"360": 360, "480": 480, "720": 720, "1080": 1080}.get(quality)
        # Hindari stream audio IAMF yang tidak dikenali FFmpeg di server;
        # utamakan AAC (mp4a) yang selalu bisa digabung ke MP4.
        audio = "bestaudio[ext=m4a][acodec^=mp4a]/bestaudio[acodec^=mp4a]/bestaudio[acodec=opus]"
        if fmt == "mp3":
            format_selector = f"{audio}/best"
        elif height:
            format_selector = (
                f"bestvideo[height<={height}][ext=mp4][vcodec^=avc1]+{audio}/"
                f"bestvideo[height<={height}][ext=mp4]+{audio}/"
                f"best[height<={height}][ext=mp4]/best[height<={height}]/best"
            )
        else:
            format_selector = (
                f"bestvideo[ext=mp4][vcodec^=avc1]+{audio}/"
                f"bestvideo[ext=mp4]+{audio}/best[ext=mp4]/best"
            )

        output_template = str(CLIP_DIR / f"{job_id}.%(ext)s")

        def progress_hook(data):
            if data.get("status") == "downloading":
                total = data.get("total_bytes") or data.get("total_bytes_estimate")
                done = data.get("downloaded_bytes") or 0
                if total:
                    pct = 10 + int(75 * done / total)
                    set_job(job_id, progress=min(pct, 85),
                            message="Mengunduh potongan video...")
            elif data.get("status") == "finished":
                set_job(job_id, progress=90, message="Memproses hasil klip...")

        # Ambil URL format terpilih, lalu potong sendiri dengan FFmpeg.
        # Jalur download_ranges yt-dlp gagal di Windows pengguna, sedangkan
        # FFmpeg langsung dengan header browser terbukti jalan.
        last_error = ""
        for attempt in range(5):
            with YoutubeDL({**base_ydl_options(),
                            "format": format_selector}) as ydl:
                info = ydl.extract_info(url, download=False)
            title = info.get("title") or "klip-youtube"
            formats = info.get("requested_formats") or [info]
            urls = [f["url"] for f in formats if f.get("url")]
            if not urls:
                raise RuntimeError("URL video tidak ditemukan.")
            if fmt != "mp3" and edit.get("subtitle_on"):
                try:
                    sub_options = {
                        **base_ydl_options(),
                        "skip_download": True,
                        "outtmpl": output_template,
                        "writesubtitles": True,
                        "writeautomaticsub": True,
                        "subtitleslangs": ["id", "id-orig", "en", "en-orig"],
                        "subtitlesformat": "vtt/best",
                    }
                    with YoutubeDL(sub_options) as sub_ydl:
                        sub_ydl.extract_info(url, download=True)
                except Exception:
                    pass
            set_job(job_id, progress=30, message="Mengunduh potongan video...")
            ua = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/131.0.0.0 Safari/537.36")
            out_path = CLIP_DIR / f"{job_id}.{'mp3' if fmt == 'mp3' else 'mp4'}"
            cmd = [shutil.which("ffmpeg") or "ffmpeg", "-hide_banner",
                   "-loglevel", "error", "-y"]
            for u in urls:
                cmd += ["-user_agent", ua,
                        "-headers", "Referer: https://www.youtube.com/\r\n",
                        "-ss", str(start), "-i", u]
            cmd += ["-t", str(end - start)]
            if fmt == "mp3":
                cmd += ["-vn", "-codec:a", "libmp3lame", "-b:a", "192k"]
            else:
                for i in range(len(urls)):
                    cmd += ["-map", f"{i}:v:0" if i == 0 and len(urls) > 1
                            else f"{i}:a:0" if len(urls) > 1 else "0:v:0"]
                if len(urls) == 1:
                    cmd += ["-map", "0:a:0?"]
                cmd += ["-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "20", "-c:a", "aac", "-b:a", "160k",
                        "-movflags", "+faststart"]
            cmd.append(str(out_path))
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=1800)
            if proc.returncode != 0 or not out_path.exists():
                last_error = (proc.stderr or "")[-400:]
                continue
            break
        else:
            raise RuntimeError("FFmpeg gagal memotong video: " + last_error)
        if fmt == "webm":
            webm_path = CLIP_DIR / f"{job_id}.webm"
            proc = subprocess.run(
                [shutil.which("ffmpeg") or "ffmpeg", "-hide_banner",
                 "-loglevel", "error", "-y", "-i", str(out_path),
                 "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "32",
                 "-c:a", "libopus", str(webm_path)],
                capture_output=True, text=True, timeout=1800)
            if proc.returncode != 0:
                raise RuntimeError("FFmpeg gagal membuat WebM: "
                                   + (proc.stderr or "")[-400:])
            out_path.unlink(missing_ok=True)
        set_job(job_id, progress=90, message="Memproses hasil klip...")

        produced = sorted(
            (p for p in CLIP_DIR.glob(f"{job_id}.*")
             if p.suffix not in {".part", ".vtt", ".srt", ".ass", ".txt"}),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if not produced:
            raise RuntimeError("File hasil klip tidak ditemukan setelah proses.")
        result = produced[0]
        if fmt != "mp3" and any(edit.get(k) for k in (
                "vertical", "headline_on", "watermark_on", "source_on",
                "subtitle_on")):
            set_job(job_id, progress=92,
                    message="Merender tampilan vertikal dan teks...")
            subtitle_ass = None
            if edit.get("subtitle_on"):
                for vtt in sorted(CLIP_DIR.glob(f"{job_id}.*.vtt")):
                    cues = editor.parse_vtt(vtt)
                    ass_path = CLIP_DIR / f"{job_id}.ass"
                    if editor.make_ass(cues, start, end, edit, ass_path):
                        subtitle_ass = ass_path
                        break
                if subtitle_ass is None:
                    set_job(job_id, message=(
                        "Subtitel tidak tersedia untuk video ini, "
                        "melanjutkan tanpa subtitel..."))
            rendered = CLIP_DIR / f"{job_id}-hasil{result.suffix}"
            editor.render_clip(
                result, rendered, edit,
                info.get("channel") or info.get("uploader") or "",
                subtitle_ass, CLIP_DIR)
            result.unlink(missing_ok=True)
            result = rendered
        safe_title = re.sub(r"[^\w\- ]+", "", title, flags=re.UNICODE).strip()[:60] or "klip"
        download_name = f"{safe_title} [{format_duration(start)}-{format_duration(end)}]{result.suffix}"
        set_job(
            job_id,
            status="done",
            progress=100,
            message="Klip selesai dibuat.",
            file=str(result),
            download_name=download_name,
            size_mb=round(result.stat().st_size / 1024 / 1024, 2),
        )
    except Exception as exc:  # tampilkan pesan ramah, detail di log server
        app.logger.exception("Clip job %s failed", job_id)
        message = str(exc)
        if "Sign in to confirm" in message or "not a bot" in message:
            message = ("YouTube meminta verifikasi untuk video ini dari server. "
                       "Coba video lain, atau jalankan aplikasi ini di komputer "
                       "sendiri / server dengan IP residensial.")
        elif "Private video" in message:
            message = "Video ini privat dan tidak bisa diakses."
        elif "Video unavailable" in message:
            message = "Video tidak tersedia atau tautannya salah."
        set_job(job_id, status="error", progress=100, message=message[:300])


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/health")
def health():
    return jsonify(
        ok=True,
        ffmpeg=bool(shutil.which("ffmpeg")),
        version=6,
        youtube_cookies=bool(
            os.environ.get("YOUTUBE_COOKIES") or os.environ.get("YOUTUBE_COOKIES_B64")
        ),
    )


@app.post("/api/info")
def api_info():
    data = request.get_json(silent=True) or {}
    url = str(data.get("url") or "").strip()
    video_id = video_id_from_url(url)
    if not video_id:
        return jsonify(error="Tautan YouTube tidak valid."), 400
    try:
        info = fetch_info(url)
    except Exception as exc:
        app.logger.exception("Info lookup failed")
        return jsonify(error=f"Tidak bisa membaca video: {str(exc)[:200]}"), 502
    duration = info.get("duration")
    return jsonify(
        video_id=video_id,
        title=info.get("title"),
        channel=info.get("channel") or info.get("uploader"),
        duration=duration,
        duration_label=format_duration(duration),
        thumbnail=info.get("thumbnail"),
        is_live=bool(info.get("is_live")),
    )


@app.post("/api/clip")
def api_clip():
    data = request.get_json(silent=True) or {}
    url = str(data.get("url") or "").strip()
    if not video_id_from_url(url):
        return jsonify(error="Tautan YouTube tidak valid."), 400
    start = parse_time(data.get("start"))
    end = parse_time(data.get("end"))
    if start is None or end is None or start < 0 or end <= start:
        return jsonify(error="Waktu selesai harus lebih besar dari waktu mulai."), 400
    if end - start > MAX_CLIP_SECONDS:
        return jsonify(error="Klip maksimal 10 menit per potongan."), 400
    fmt = str(data.get("format") or "mp4").lower()
    if fmt not in {"mp4", "webm", "mp3"}:
        return jsonify(error="Format harus MP4, WebM, atau MP3."), 400
    quality = str(data.get("quality") or "720")
    edit = data.get("edit") if isinstance(data.get("edit"), dict) else {}

    job_id = uuid.uuid4().hex[:16]
    with jobs_lock:
        jobs[job_id] = {
            "status": "queued", "progress": 0,
            "message": "Antre...", "created_at": time.time(),
        }
    thread = threading.Thread(
        target=run_clip_job, args=(job_id, url, start, end, fmt, quality, edit),
        daemon=True,
    )
    thread.start()
    return jsonify(job_id=job_id), 202


@app.get("/api/jobs/<job_id>")
def api_job(job_id: str):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            return jsonify(error="Pekerjaan tidak ditemukan."), 404
        result = {k: v for k, v in job.items() if k != "file"}
    if result.get("status") == "done":
        result["download_url"] = f"/api/jobs/{job_id}/download"
    return jsonify(result)


@app.get("/api/jobs/<job_id>/download")
def api_download(job_id: str):
    with jobs_lock:
        job = jobs.get(job_id)
    if not job or job.get("status") != "done":
        return jsonify(error="Klip belum siap."), 404
    path = Path(job["file"])
    if not path.exists():
        return jsonify(error="File klip sudah kedaluwarsa, buat ulang klipnya."), 410
    return send_file(path, as_attachment=True,
                     download_name=job.get("download_name") or path.name)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
