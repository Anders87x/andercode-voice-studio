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
const elapsedInfo=document.getElementById("generation-elapsed");
const voiceSelect = document.getElementById("voice");
const isQwen = () => /^(profile|reference):/.test(voiceSelect.value);
const installed = () => Boolean(voiceSelect.value) && (isQwen()?button.dataset.qwen:button.dataset.kokoro)==="1";
const requestHeaders = job => job?.status_url?.startsWith("/api/v1/voice-imports/qwen/jobs/") ? {...headers,"X-Voice-Studio":"imports"} : headers;
const key = "andercode-active-job";
const headers = {"Content-Type": "application/json", "X-Voice-Studio": "jobs"};
let active = null;
let timer = null;
let pollErrors = 0;
let submitting = false;
function updateVoice(){
  document.getElementById("qwen-consent").hidden=!isQwen();
  document.getElementById("qwen-consent").classList.toggle("d-flex",isQwen());
  document.getElementById("engine-info").textContent=isQwen()?"Qwen3-TTS · velocidad mediante FFmpeg":"Kokoro · velocidad nativa";
  button.disabled=Boolean(active)||submitting||!installed();
}
voiceSelect.addEventListener("change",updateVoice);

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
const volume = document.getElementById("volume");
const pause = document.getElementById("pause-ms");
volume.addEventListener("input", () => document.getElementById("volume-value").textContent = volume.value + "%");
pause.addEventListener("input", () => document.getElementById("pause-value").textContent = pause.value + " ms");
const importInput = document.getElementById("txt-import");
const importStatus = document.getElementById("import-status");
importInput.addEventListener("change", async () => {
  const file = importInput.files[0];
  if (!file) return;
  try {
    if (!/\.txt$/i.test(file.name) || file.size > 100000) throw new Error("Selecciona un TXT UTF-8 de hasta 100 KB.");
    const value = new TextDecoder("utf-8", {fatal:true}).decode(await file.arrayBuffer());
    if (value.length > editor.maxLength) throw new Error("El archivo supera el límite de caracteres. No se ha truncado.");
    if (editor.value && !await studioConfirm("¿Reemplazar el texto actual?")) return;
    editor.value = value;
    updateCounter();
    importStatus.textContent = "Archivo importado correctamente.";
  } catch (error) { importStatus.textContent = error.message; }
  finally { importInput.value = ""; }
});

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
  button.disabled = value || !installed();
  cancel.hidden = !value;
  cancel.disabled = false;
  progress.hidden = false;
}
function finish(job) {
  clearTimeout(timer);
  active = null;
  remember(null);
  setBusy(false);
  updateVoice();
  progress.value = job.progress || 0;
  elapsedInfo.hidden=job.elapsed_seconds==null;
  if(!elapsedInfo.hidden)elapsedInfo.textContent="Tiempo de procesamiento: "+Number(job.elapsed_seconds).toFixed(1)+" s";
  if (job.status === "completed" && job.audio_url) {
    studioAudioEdit.clear();
    player.src = job.audio_url;
    player.hidden = false;
    studioWaveform.load(player, job.audio_url);
    download.href = job.audio_url;
    download.hidden = false;
    download.download = "andercode-" + job.id + "." + job.format;
    download.textContent = "Descargar " + job.format.toUpperCase() + " original";
    studioAudioEdit.attach(job);
    resultInfo.textContent = job.format.toUpperCase() + " generado · dispositivo: " + (job.actual_device || job.device || "—");
    statusText.textContent = "Audio listo.";
  } else if (job.status === "completed") {
    statusText.textContent = "El audio ya no está disponible en el disco.";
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
    progress.value = job.progress || 0;
    cancel.disabled = Boolean(job.cancel_requested);
    statusText.textContent = job.cancel_requested
      ? "Cancelación solicitada. Esperando a que termine el fragmento actual..."
      : job.status === "queued" ? "En cola. Comprueba que worker.py está abierto."
      : job.chunks_total ? "Fragmentos: " + job.chunks_done + "/" + job.chunks_total + " · " + job.progress + "% (95% = exportando)" : "Preparando el primer fragmento...";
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
  if (active || submitting) return;
  const text = editor.value.trim();
  if (!text || text.length > Number(button.dataset.limit)) {
    statusText.textContent = "Escribe entre 1 y " + button.dataset.limit + " caracteres.";
    return;
  }
  const qwen=isQwen();
  if(qwen && !document.getElementById("qwen-authorized").checked){statusText.textContent="Confirma la autorización de la voz.";return;}
  if(qwen && Number(speed.value)!==1 && button.dataset.ffmpeg!=="1"){statusText.textContent="El ajuste de velocidad Qwen requiere FFmpeg.";return;}
  submitting=true;
  button.disabled = true;
  elapsedInfo.hidden=true;
  statusText.textContent = "Enviando trabajo...";
  try {
    const job = await jsonRequest(qwen?button.dataset.qwenUrl:button.dataset.url, {
      method:"POST", headers:qwen?{...headers,"X-Voice-Studio":"imports"}:headers,
      body:JSON.stringify({text, voice:voiceSelect.value,
        ...(qwen?{reference:voiceSelect.selectedOptions[0].dataset.reference,profile:voiceSelect.value.startsWith("profile:")?voiceSelect.value.slice(8):null,authorized:true}:{}),
        speed:Number(speed.value), device:document.getElementById("device").value,
        format:document.getElementById("format").value, volume:Number(volume.value), pause_ms:Number(pause.value)})
    });
    active = {id:job.id,status_url:job.status_url,cancel_url:job.cancel_url};
    remember(active);
    progress.value = 0;
    setBusy(true);
    poll();
  } catch (error) {
    statusText.textContent = error.message;
  } finally { submitting=false;updateVoice(); }
});
cancel.addEventListener("click", async () => {
  if (!active) return;
  const current = active;
  cancel.disabled = true;
  try {
    const job = await jsonRequest(current.cancel_url, {method:"POST",headers:requestHeaders(current)});
    if (active !== current) return;
    if (["completed","failed","canceled"].includes(job.status)) finish(job);
    else statusText.textContent = "Cancelación solicitada...";
  } catch (error) {
    if (active === current) { statusText.textContent = error.message; cancel.disabled = false; }
  }
});
updateVoice();
const previous = restore();
if (previous && typeof previous.id === "string" &&
    ["/api/v1/jobs/", "/api/v1/voice-imports/qwen/jobs/"].some(prefix=>previous.status_url===prefix+previous.id) &&
    previous.cancel_url === previous.status_url + "/cancel") {
  active = previous;
  setBusy(true);
  poll();
}
