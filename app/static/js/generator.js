"use strict";
const editor = document.getElementById("script");
const counter = document.getElementById("counter");
const speed = document.getElementById("speed");
const button = document.getElementById("generate");
const cancel = document.getElementById("cancel-job");
const progress = document.getElementById("job-progress");
const statusText = document.getElementById("generation-status");
const player = document.getElementById("player");
const download = document.getElementById("download");
const resultInfo = document.getElementById("result-info");
const installed = !button.disabled;
const key = "andercode-active-job";
const headers = {"Content-Type": "application/json", "X-Voice-Studio": "jobs"};
let active = null;
let timer = null;
let pollErrors = 0;

function remember(job) {
  try { if (job) sessionStorage.setItem(key, JSON.stringify(job)); else sessionStorage.removeItem(key); } catch (_) {}
}
function restore() {
  try { return JSON.parse(sessionStorage.getItem(key)); } catch (_) { return null; }
}
function updateCounter() { counter.textContent = editor.value.length + " / " + editor.maxLength; }
editor.addEventListener("input", updateCounter);
document.getElementById("clear-text").addEventListener("click", () => {
  editor.value = "";
  updateCounter();
  editor.focus();
});
speed.addEventListener("input", () => {
  document.getElementById("speed-value").textContent = Number(speed.value).toFixed(1) + "x";
});
updateCounter();

async function jsonRequest(url, options) {
  const response = await fetch(url, {cache: "no-store", ...options});
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.error || "Error HTTP " + response.status);
    error.status = response.status;
    throw error;
  }
  return data;
}
function setBusy(value) {
  button.disabled = value || !installed;
  cancel.hidden = !value;
  cancel.disabled = false;
  progress.hidden = false;
}
function finish(job) {
  clearTimeout(timer);
  active = null;
  remember(null);
  setBusy(false);
  progress.value = job.progress || 0;
  if (job.status === "completed") {
    player.src = job.audio_url;
    player.hidden = false;
    download.href = job.audio_url;
    download.hidden = false;
    resultInfo.textContent = "WAV generado · dispositivo: " + job.actual_device;
    statusText.textContent = "Audio listo.";
  } else if (job.status === "canceled") {
    statusText.textContent = "Generación cancelada.";
  } else {
    statusText.textContent = job.error || "No se pudo completar la generación.";
  }
}
async function poll() {
  if (!active) return;
  const current = active;
  try {
    const job = await jsonRequest(current.status_url);
    if (active !== current) return;
    pollErrors = 0;
    if (["completed", "failed", "canceled"].includes(job.status)) {
      finish(job);
      return;
    }
    // Indeterminate while synthesis runs; no invented percentage.
    if (job.status === "running") progress.removeAttribute("value");
    else progress.value = 0;
    cancel.disabled = Boolean(job.cancel_requested);
    statusText.textContent = job.cancel_requested
      ? "Cancelación solicitada. Esperando a que termine el fragmento actual..."
      : job.status === "queued" ? "En cola. Comprueba que worker.py está abierto."
      : "Generando audio en segundo plano...";
  } catch (error) {
    if (active !== current) return;
    if (error.status === 404) {
      finish({status:"failed",error:"El trabajo ya no existe."});
      return;
    }
    pollErrors++;
    statusText.textContent = "Conexión interrumpida. Reintentando consultar el trabajo...";
  }
  if (active === current) timer = setTimeout(poll, pollErrors ? 3000 : 1000);
}
button.addEventListener("click", async () => {
  if (active) return;
  const text = editor.value.trim();
  if (!text || text.length > Number(button.dataset.limit)) {
    statusText.textContent = "Escribe entre 1 y " + button.dataset.limit + " caracteres.";
    return;
  }
  button.disabled = true;
  statusText.textContent = "Enviando trabajo...";
  try {
    const job = await jsonRequest(button.dataset.url, {
      method:"POST", headers,
      body:JSON.stringify({text, voice:document.getElementById("voice").value,
        speed:Number(speed.value), device:document.getElementById("device").value})
    });
    active = {id:job.id,status_url:job.status_url,cancel_url:job.cancel_url};
    remember(active);
    progress.value = 0;
    setBusy(true);
    poll();
  } catch (error) {
    statusText.textContent = error.message;
    button.disabled = !installed;
  }
});
cancel.addEventListener("click", async () => {
  if (!active) return;
  const current = active;
  cancel.disabled = true;
  try {
    const job = await jsonRequest(current.cancel_url, {method:"POST",headers});
    if (active !== current) return;
    if (["completed","failed","canceled"].includes(job.status)) finish(job);
    else statusText.textContent = "Cancelación solicitada...";
  } catch (error) {
    if (active === current) { statusText.textContent = error.message; cancel.disabled = false; }
  }
});
const previous = restore();
if (previous && typeof previous.id === "string" &&
    previous.status_url === "/api/v1/jobs/" + previous.id &&
    previous.cancel_url === previous.status_url + "/cancel") {
  active = previous;
  setBusy(true);
  poll();
}
