const loupe = new SplitLoupe(document.getElementById("loupeCanvas"));
let currentFile = null;
let lastResult = null;
let presetsMap = {};

async function init() {
  const res = await fetch("/api/presets");
  presetsMap = await res.json();
  const select = document.getElementById("presetSelect");

  Object.entries(presetsMap).forEach(([key, cfg]) => {
    const opt = document.createElement("option");
    opt.value = key;
    opt.textContent = cfg.name;
    select.appendChild(opt);
  });

  select.addEventListener("change", () => {
    const p = presetsMap[select.value];
    document.getElementById("maxKbInput").value = Math.round(p.max_bytes / 1024);
    document.getElementById("maxDimInput").value = p.max_dimension || 0;
    document.getElementById("sharpEdgesInput").checked = p.sharp_edges;
  });
}

async function processFile(file) {
  if (!file) return;
  currentFile = file;
  document.getElementById("recompressBtn").disabled = false;

  const form = new FormData();
  form.append("file", file);
  form.append("preset_key", document.getElementById("presetSelect").value);
  form.append("max_kb", document.getElementById("maxKbInput").value);
  form.append("max_dim", document.getElementById("maxDimInput").value);
  form.append("sharp_edges", document.getElementById("sharpEdgesInput").checked);

  const res = await fetch("/api/compress", { method: "POST", body: form });
  lastResult = await res.json();

  const fmtKb = (b) => `${(b / 1024).toFixed(1)} KB`;
  const pct = (b) => `${((1 - b / lastResult.original_bytes) * 100).toFixed(0)}% smaller`;

  document.getElementById("origStat").textContent =
    `${fmtKb(lastResult.original_bytes)} (${lastResult.dimensions[0]}×${lastResult.dimensions[1]})`;

  document.getElementById("webpStat").innerHTML =
    `${fmtKb(lastResult.webp.bytes)} <span class="badge">-${pct(lastResult.webp.bytes)}</span> ` +
    `<span style="font-size:0.8rem;color:var(--muted)">Q=${lastResult.webp.quality} · Score ${lastResult.webp.perceptual_score}</span>`;

  document.getElementById("jpegStat").innerHTML =
    `${fmtKb(lastResult.jpeg.bytes)} <span class="badge">-${pct(lastResult.jpeg.bytes)}</span> ` +
    `<span style="font-size:0.8rem;color:var(--muted)">Q=${lastResult.jpeg.quality} · Score ${lastResult.jpeg.perceptual_score}</span>`;

  document.getElementById("iccInfo").textContent = `ICC Profile: ${lastResult.icc_profile}`;

  const warnEl = document.getElementById("warningBanner");
  if (lastResult.warning) {
    warnEl.textContent = lastResult.warning;
    warnEl.style.display = "block";
  } else {
    warnEl.style.display = "none";
  }

  const dlWebp = document.getElementById("dlWebp");
  dlWebp.href = lastResult.webp.url;
  dlWebp.download = lastResult.webp.filename;

  const dlJpeg = document.getElementById("dlJpeg");
  dlJpeg.href = lastResult.jpeg.url;
  dlJpeg.download = lastResult.jpeg.filename;

  await loupe.loadPair(lastResult.reference_url, lastResult.webp.url, "WebP");
}

const dropzone = document.getElementById("dropzone");
const fileInput = document.getElementById("fileInput");

dropzone.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", (e) => processFile(e.target.files[0]));
dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("dragover"); });
dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  processFile(e.dataTransfer.files[0]);
});

document.getElementById("recompressBtn").addEventListener("click", () => processFile(currentFile));
document.getElementById("viewWebpBtn").addEventListener("click", () => {
  if (lastResult) loupe.loadPair(lastResult.reference_url, lastResult.webp.url, "WebP");
});
document.getElementById("viewJpegBtn").addEventListener("click", () => {
  if (lastResult) loupe.loadPair(lastResult.reference_url, lastResult.jpeg.url, "JPEG");
});
document.getElementById("zoom100Btn").addEventListener("click", () => loupe.setZoom(1));
document.getElementById("zoom200Btn").addEventListener("click", () => loupe.setZoom(2));

init();