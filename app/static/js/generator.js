"use strict";
const editor = document.getElementById("script");
const counter = document.getElementById("counter");
const updateCounter = () => { counter.textContent = editor.value.length + " / " + editor.maxLength; };
editor.addEventListener("input", updateCounter);
document.getElementById("clear-text").addEventListener("click", () => {
  editor.value = "";
  updateCounter();
  editor.focus();
});
updateCounter();

const speed = document.getElementById("speed");
const button = document.getElementById("generate");
const statusText = document.getElementById("generation-status");
const player = document.getElementById("player");
const download = document.getElementById("download");
const resultInfo = document.getElementById("result-info");
let audioUrl = null;
speed.addEventListener("input", () => {
  document.getElementById("speed-value").textContent = Number(speed.value).toFixed(1) + "x";
});
button.addEventListener("click", async () => {
  const text = editor.value.trim();
  if (!text || text.length > Number(button.dataset.limit)) {
    statusText.textContent = "Escribe entre 1 y " + button.dataset.limit + " caracteres para esta prueba.";
    return;
  }
  button.disabled = true;
  statusText.textContent = "Generando audio... La primera descarga del modelo puede tardar.";
  try {
    const response = await fetch(button.dataset.url, {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Voice-Studio": "preview"},
      body: JSON.stringify({text, voice: document.getElementById("voice").value,
        speed: Number(speed.value), device: document.getElementById("device").value})
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(data.error || "Error HTTP " + response.status);
    }
    const blob = await response.blob();
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    audioUrl = URL.createObjectURL(blob);
    player.src = audioUrl;
    player.hidden = false;
    download.href = audioUrl;
    download.hidden = false;
    resultInfo.textContent = "WAV generado · dispositivo: " + response.headers.get("X-Voice-Device");
    statusText.textContent = "Audio listo.";
  } catch (error) {
    statusText.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
window.addEventListener("pagehide", () => { if (audioUrl) URL.revokeObjectURL(audioUrl); });
