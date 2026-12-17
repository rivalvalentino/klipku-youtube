"""Editor klip vertikal: kanvas 9:16, headline, watermark, sumber, subtitel."""
from __future__ import annotations

import re
import subprocess
import textwrap
from pathlib import Path

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def font_file() -> str | None:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            return candidate.replace("\\", "/").replace(":", "\\:")
    return None


def clean_color(value, default="#111111") -> str:
    text = str(value or "").strip()
    return text if re.fullmatch(r"#[0-9a-fA-F]{6}", text) else default


def ffmpeg_color(value, default="#111111") -> str:
    return "0x" + clean_color(value, default)[1:]


def ass_color(value, default="#FFFFFF") -> str:
    hex_color = clean_color(value, default)[1:]
    r, g, b = hex_color[0:2], hex_color[2:4], hex_color[4:6]
    return f"&H00{b}{g}{r}".upper()


def parse_vtt(path: Path) -> list[tuple[float, float, str]]:
    cues = []
    blocks = re.split(r"\n\s*\n", path.read_text(encoding="utf-8", errors="ignore"))
    time_re = re.compile(
        r"(\d+):(\d+):(\d+)[.,](\d+)\s*-->\s*(\d+):(\d+):(\d+)[.,](\d+)"
    )
    for block in blocks:
        match = time_re.search(block)
        if not match:
            continue
        g = [int(x) for x in match.groups()]
        start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        lines = block[match.end():].strip().splitlines()
        text = " ".join(lines)
        text = re.sub(r"<[^>]+>", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        if text and end > start:
            cues.append((start, end, text))
    return cues


def ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    h = int(seconds // 3600)
    m = int(seconds % 3600 // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def make_ass(cues, clip_start, clip_end, options, out_path: Path) -> bool:
    """Buat subtitel ASS gaya karaoke 2-3 kata dari cue VTT YouTube."""
    template = options.get("subtitle_template", "hormozi")
    words_per_chunk = 2 if template == "karaoke" else 3
    uppercase = options.get("subtitle_uppercase", True)
    size = int(options.get("subtitle_size") or 44)
    size = max(28, min(72, size))
    pos_y = int(options.get("subtitle_y") or 60)
    pos_y = max(10, min(90, pos_y))
    margin_v = int(1280 * (100 - pos_y) / 100)
    primary = ass_color(options.get("subtitle_color"), "#FFFFFF")
    highlight = ass_color(options.get("subtitle_highlight"), "#FFD400")
    if template == "karaoke":
        highlight = ass_color("#22C55E")
    back = "&H64000000"
    events = []
    for start, end, text in cues:
        if end <= clip_start or start >= clip_end:
            continue
        words = text.split()
        if not words:
            continue
        cue_start = max(start, clip_start) - clip_start
        cue_end = min(end, clip_end) - clip_start
        duration = max(cue_end - cue_start, 0.3)
        chunks = [words[i:i + words_per_chunk]
                  for i in range(0, len(words), words_per_chunk)]
        chunk_dur = duration / len(chunks)
        for index, chunk in enumerate(chunks):
            chunk_start = cue_start + index * chunk_dur
            chunk_end = chunk_start + chunk_dur
            word_dur_cs = max(10, int(chunk_dur * 100 / len(chunk)))
            parts = []
            for word in chunk:
                shown = word.upper() if uppercase else word
                shown = shown.replace("{", "").replace("}", "")
                parts.append(rf"{{\k{word_dur_cs}}}{shown}")
            events.append(
                f"Dialogue: 0,{ass_time(chunk_start)},{ass_time(chunk_end)},"
                f"Default,,0,0,0,,{' '.join(parts)}"
            )
    if not events:
        return False
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{size},{highlight},{primary},&H00000000,{back},-1,0,0,0,100,100,0,0,1,4,2,2,30,30,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    out_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return True


def _textfile(path: Path, text: str) -> str:
    path.write_text(text, encoding="utf-8")
    return str(path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def render_clip(source: Path, output: Path, options: dict, channel: str,
                subtitle_ass: Path | None, work_dir: Path) -> None:
    """Render ulang klip dengan mode vertikal dan/atau overlay teks."""
    vertical = bool(options.get("vertical"))
    headline_on = bool(options.get("headline_on")) and bool(
        str(options.get("headline_text") or "").strip())
    watermark_on = bool(options.get("watermark_on")) and bool(
        str(options.get("watermark_text") or "").strip())
    source_on = bool(options.get("source_on"))
    if not (vertical or headline_on or watermark_on or source_on or subtitle_ass):
        source.replace(output)
        return

    font = font_file()
    font_arg = f"fontfile='{font}':" if font else ""
    filters: list[str] = []

    if vertical:
        aspect = {"1:1": 1.0, "4:3": 4 / 3, "16:9": 16 / 9}.get(
            options.get("center_aspect"), 16 / 9)
        video_h = int(round(720 / aspect))
        video_h -= video_h % 2
        pos_y = max(0, min(100, int(options.get("video_y") or 43)))
        video_y = int((1280 - video_h) * pos_y / 100)
        radius = {"sharp": 0, "small": 16, "medium": 32, "large": 56}.get(
            options.get("corner"), 32)
        bg = ffmpeg_color(options.get("bg_color"), "#111111")
        chain = (f"[0:v]scale=720:{video_h}:force_original_aspect_ratio=increase,"
                 f"crop=720:{video_h},setsar=1")
        if radius:
            chain += (
                ",format=yuva420p,geq="
                "lum='p(X,Y)':cb='p(X,Y)':cr='p(X,Y)':"
                f"a='if(gt(abs(X-W/2),W/2-{radius})*gt(abs(Y-H/2),H/2-{radius}),"
                f"if(lte(hypot(abs(X-W/2)-(W/2-{radius}),"
                f"abs(Y-H/2)-(H/2-{radius})),{radius}),255,0),255)'"
            )
        chain += "[vid]"
        filters.append(chain)
        filters.append(f"color=c={bg}:s=720x1280:r=30[bg]")
        filters.append(f"[bg][vid]overlay=0:{video_y}:shortest=1[canvas]")
        current = "canvas"
        if options.get("border_on"):
            border = ffmpeg_color(options.get("border_color"), "#FFFFFF")
            filters.append(
                f"[{current}]drawbox=x=2:y={video_y + 2}:w=716:h={video_h - 4}:"
                f"color={border}:t=4[bordered]"
            )
            current = "bordered"
        headline_y = max(24, video_y - 150)
    else:
        current = "0:v"
        headline_y = 36

    counter = 0

    def draw_text(text, y, size, color, box_color, enable=None, x="(w-text_w)/2"):
        nonlocal current, counter
        counter += 1
        text_path = work_dir / f"overlay-{counter}.txt"
        text_arg = _textfile(text_path, text)
        label = f"t{counter}"
        enable_arg = f":enable='{enable}'" if enable else ""
        filters.append(
            f"[{current}]drawtext={font_arg}textfile='{text_arg}':"
            f"fontsize={size}:fontcolor={ffmpeg_color(color, '#FFFFFF')}:"
            f"box=1:boxcolor={ffmpeg_color(box_color, '#000000')}@0.85:"
            f"boxborderw=14:x={x}:y={y}{enable_arg}[{label}]"
        )
        current = label

    headline_duration = options.get("headline_duration", "full")
    headline_enable = None
    if headline_duration not in ("full", None, ""):
        try:
            seconds = float(headline_duration)
            headline_enable = f"between(t,0,{seconds})"
        except (TypeError, ValueError):
            headline_enable = None

    if watermark_on:
        watermark = str(options.get("watermark_text")).strip()[:60]
        if not watermark.startswith("@"):
            watermark = "@" + watermark
        position = options.get("watermark_position", "left")
        x = {"left": "24", "center": "(w-text_w)/2",
             "right": "w-text_w-24"}.get(position, "24")
        enable = headline_enable if options.get("watermark_follow_headline") else None
        draw_text(watermark, max(16, headline_y - 58), 30,
                  options.get("watermark_color", "#FFFFFF"),
                  options.get("watermark_bg", "#DC2626"), enable=enable, x=x)

    if headline_on:
        headline = str(options.get("headline_text")).strip()[:140]
        if options.get("headline_uppercase", True):
            headline = headline.upper()
        wrapped = "\n".join(textwrap.wrap(headline, width=24)) or headline
        draw_text(wrapped, headline_y, 42,
                  options.get("headline_color", "#111111"),
                  options.get("headline_bg", "#FFFFFF"),
                  enable=headline_enable)

    if source_on:
        prefix = {"credit": "Credit", "sumber": "Sumber", "yt": "YT"}.get(
            options.get("source_style"), "Credit")
        source_text = f"{prefix}: {channel or 'YouTube'}"
        position = options.get("source_position", "bottom")
        if position == "top-left":
            x, y = "24", "24"
        elif position == "top-center":
            x, y = "(w-text_w)/2", "24"
        elif position == "top-right":
            x, y = "w-text_w-24", "24"
        elif position == "bottom-left":
            x, y = "24", "h-text_h-24"
        else:
            x, y = "(w-text_w)/2", "h-text_h-24"
        draw_text(source_text, y, 26,
                  options.get("source_color", "#FFFFFF"), "#000000", x=x)

    if subtitle_ass:
        sub_arg = str(subtitle_ass).replace("\\", "/").replace(":", "\\:")
        counter += 1
        label = f"t{counter}"
        filters.append(f"[{current}]subtitles='{sub_arg}'[{label}]")
        current = label

    is_webm = output.suffix.lower() == ".webm"
    command = [
        "ffmpeg", "-y", "-i", str(source),
        "-filter_complex", ";".join(filters),
        "-map", f"[{current}]", "-map", "0:a?",
        "-c:v", "libvpx-vp9" if is_webm else "libx264",
        "-pix_fmt", "yuv420p",
    ]
    if is_webm:
        command += ["-b:v", "1M", "-c:a", "libopus"]
    else:
        command += ["-preset", "veryfast", "-crf", "20",
                    "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"]
    command.append(str(output))
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0 or not output.exists():
        tail = (result.stderr or "")[-800:]
        raise RuntimeError(f"Gagal merender tampilan klip: {tail}")
