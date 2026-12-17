const $ = (id) => document.getElementById(id);
let duration = 0;

function parseTime(text) {
  const parts = String(text).trim().split(":").map(Number);
  if (parts.some(Number.isNaN)) return null;
  if (parts.length === 1) return parts[0];
  if (parts.length === 2) return parts[0] * 60 + parts[1];
  if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
  return null;
}
function fmt(seconds) {
  seconds = Math.max(0, Math.round(seconds));
  const h = Math.floor(seconds / 3600), m = Math.floor((seconds % 3600) / 60), s = seconds % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`
           : `${m}:${String(s).padStart(2, "0")}`;
}
function syncFromInputs() {
  const start = parseTime($("start").value) ?? 0;
  const end = parseTime($("end").value) ?? 0;
  if (duration) {
    $("startRange").max = duration; $("endRange").max = duration;
    $("startRange").value = Math.min(start, duration);
    $("endRange").value = Math.min(end, duration);
  }
  const clip = end - start;
  $("clipDuration").textContent = clip > 0 ? `${fmt(clip)} (${clip} detik)` : "tidak valid";
}
$("start").addEventListener("input", syncFromInputs);
$("end").addEventListener("input", syncFromInputs);
$("startRange").addEventListener("input", (e) => { $("start").value = fmt(+e.target.value); syncFromInputs(); });
$("endRange").addEventListener("input", (e) => { $("end").value = fmt(+e.target.value); syncFromInputs(); });

$("loadBtn").addEventListener("click", async () => {
  const url = $("url").value.trim();
  if (!url) return;
  $("loadBtn").disabled = true;
  $("infoStatus").textContent = "Memuat info video...";
  $("infoStatus").className = "hint";
  try {
    const res = await fetch("/api/info", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Gagal memuat video.");
    duration = data.duration || 0;
    $("player").src = `https://www.youtube-nocookie.com/embed/${data.video_id}`;
    $("videoTitle").textContent = data.title || "Video YouTube";
    $("videoMeta").textContent = `${data.channel || ""} • Durasi ${data.duration_label}`;
    $("previewBox").classList.remove("hidden");
    $("infoStatus").textContent = "Video siap. Tentukan potongan yang ingin diambil.";
    if (duration && parseTime($("end").value) > duration) $("end").value = fmt(duration);
    syncFromInputs();
  } catch (err) {
    $("infoStatus").textContent = err.message;
    $("infoStatus").className = "error";
  } finally {
    $("loadBtn").disabled = false;
  }
});

$("clipBtn").addEventListener("click", async () => {
  const url = $("url").value.trim();
  const start = parseTime($("start").value);
  const end = parseTime($("end").value);
  $("result").innerHTML = "";
  if (!url || start === null || end === null || end <= start) {
    $("result").innerHTML = '<span class="error">Periksa tautan dan waktu potongannya.</span>';
    return;
  }
  $("clipBtn").disabled = true;
  $("progressBox").classList.remove("hidden");
  $("progressBar").style.width = "3%";
  $("progressText").textContent = "Memulai...";
  try {
    const res = await fetch("/api/clip", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url, start, end,
        format: $("format").value, quality: $("quality").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Gagal memulai klip.");
    pollJob(data.job_id);
  } catch (err) {
    $("progressText").textContent = err.message;
    $("progressText").className = "error";
    $("clipBtn").disabled = false;
  }
});

async function pollJob(jobId) {
  try {
    const res = await fetch(`/api/jobs/${jobId}`);
    const job = await res.json();
    if (!res.ok) throw new Error(job.error || "Pekerjaan tidak ditemukan.");
    $("progressBar").style.width = `${job.progress || 0}%`;
    $("progressText").textContent = job.message || "Memproses...";
    $("progressText").className = job.status === "error" ? "error" : "hint";
    if (job.status === "done") {
      $("result").innerHTML =
        `<a href="${job.download_url}">⬇ Unduh Klip (${job.size_mb} MB)</a>`;
      $("clipBtn").disabled = false;
      return;
    }
    if (job.status === "error") { $("clipBtn").disabled = false; return; }
    setTimeout(() => pollJob(jobId), 1500);
  } catch (err) {
    $("progressText").textContent = err.message;
    $("progressText").className = "error";
    $("clipBtn").disabled = false;
  }
}
syncFromInputs();
