"use strict";
const button = document.getElementById("diagnose");
const statusText = document.getElementById("diagnostic-status");
const results = document.getElementById("diagnostic-results");
const labels = {python:"Python", platform:"Sistema operativo", flask:"Flask", ffmpeg:"FFmpeg", ffprobe:"ffprobe", espeak:"eSpeak NG", gpu:"NVIDIA GPU", torch:"PyTorch", kokoro:"Kokoro", cuda:"CUDA"};
button.addEventListener("click", async () => {
  button.disabled = true;
  statusText.textContent = "Comprobando entorno...";
  results.replaceChildren();
  try {
    const response = await fetch(button.dataset.url, {cache:"no-store"});
    if (!response.ok) throw new Error("HTTP " + response.status);
    const data = await response.json();
    for (const [key, label] of Object.entries(labels)) {
      const dt = document.createElement("dt");
      const dd = document.createElement("dd");
      dt.textContent = label;
      const value = data[key];
      dd.textContent = value && typeof value === "object" ? value.status + " — " + value.detail : (value ?? "No instalado");
      results.append(dt, dd);
    }
    statusText.textContent = "Diagnóstico completado.";
  } catch (error) {
    statusText.textContent = "No se pudo obtener el diagnóstico. Inténtalo nuevamente.";
  } finally {
    button.disabled = false;
  }
});
