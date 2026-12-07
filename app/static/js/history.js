"use strict";
const form = document.getElementById("history-filters");
const rows = document.getElementById("history-rows");
const status = document.getElementById("history-status");
const prev = document.getElementById("prev-page");
const next = document.getElementById("next-page");
const player = document.getElementById("history-player");
const panel = document.getElementById("history-player-panel");
const headers = {"X-Voice-Studio":"jobs"};
const names = {ef_dora:"Dora",em_alex:"Alex",em_santa:"Santa"};
const states = {queued:"En cola",running:"Procesando",completed:"Completado",failed:"Error",canceled:"Cancelado"};
let page = 1, pages = 1, version = 0, activeId = null, timer = null;
let filters = new URLSearchParams(new FormData(form));

function bytes(value) {
  if (value == null) return "—";
  if (value < 1024) return value + " B";
  if (value < 1048576) return (value/1024).toFixed(1) + " KB";
  return (value/1048576).toFixed(2) + " MB";
}
function closePlayer() {
  studioAudioEdit.clear();
  studioWaveform.clear(player);
  player.pause();
  player.removeAttribute("src");
  player.load();
  activeId = null;
  panel.hidden = true;
}
document.getElementById("close-player").addEventListener("click", closePlayer);

async function request(url, options={}) {
  const res = await fetch(url,{cache:"no-store",...options});
  const data = await res.json().catch(()=>({}));
  if (!res.ok) throw new Error(data.error || "HTTP " + res.status);
  return data;
}
function cell(tr, value) {
  const td = document.createElement("td");
  if (value !== undefined) td.textContent = value;
  tr.append(td);
  return td;
}
function action(parent, label, callback, danger=false) {
  const b = document.createElement("button");
  b.type = "button"; b.className = "btn btn-sm " + (danger?"btn-outline-danger":"btn-outline-secondary");
  b.textContent = label;
  b.addEventListener("click", async () => {
    b.disabled = true;
    try { await callback(); } catch (error) { status.textContent = error.message; }
    finally { b.disabled = false; }
  });
  parent.append(b);
}
function link(parent,label,url,download=false) {
  const a = document.createElement("a");
  a.className = "btn btn-sm btn-outline-primary";
  a.textContent = label; a.href = url;
  if (download) a.download = "";
  parent.append(a);
}
function render(item) {
  const tr = document.createElement("tr");
  const td = cell(tr);
  const date = document.createElement("small");
  date.className = "muted d-block";
  date.textContent = new Date(item.created_at).toLocaleString();
  const text = document.createElement("div");
  text.textContent = item.text_preview + (item.text_length > 160 ? "…" : "");
  td.append(date,text);
  const voiceCell=cell(tr,names[item.voice] || item.voice);
  const motor=document.createElement("small");motor.className="muted d-block";motor.textContent=item.engine==="qwen"?"Qwen3-TTS":"Kokoro";voiceCell.append(motor);
  const jobHeaders=item.engine==="qwen"?{"X-Voice-Studio":"imports","Content-Type":"application/json"}:headers;
  cell(tr,item.format.toUpperCase());
  const stateCell=cell(tr,states[item.status] + (item.status==="running" ? " · "+item.progress+"%" : "") +
    (item.status==="completed" && !item.audio_url ? " · archivo ausente" : "") +
    (item.cancel_requested && item.status==="running" ? " · cancelando" : ""));
  stateCell.className="";
  const stateBadge=document.createElement("span");stateBadge.className="job-state state-"+item.status;stateBadge.textContent=stateCell.textContent;stateCell.replaceChildren(stateBadge);
  cell(tr,item.elapsed_seconds==null?"—":Number(item.elapsed_seconds).toFixed(1)+" s");
  cell(tr,bytes(item.size_bytes));
  const buttons = document.createElement("div");
  buttons.className = "history-actions";
  cell(tr).append(buttons);
  if (item.audio_url) {
    function openAudio(play){studioAudioEdit.clear();activeId=item.id;player.src=item.audio_url;panel.hidden=false;studioWaveform.load(player,item.audio_url);studioAudioEdit.attach(item);
      document.getElementById("history-player-title").textContent=item.text_preview;panel.scrollIntoView({block:"nearest"});
      if(play)player.play().catch(()=>{});}
    action(buttons,"Escuchar",()=>openAudio(true));
    action(buttons,"Editar audio",()=>openAudio(false));
    link(buttons,"Descargar",item.audio_url,true);
  }
  link(buttons,"Editar texto",item.edit_url);
  if (["queued","running"].includes(item.status)) {
    if (!item.cancel_requested) action(buttons,"Cancelar",async()=>{
      await request(item.cancel_url,{method:"POST",headers:jobHeaders}); await load();
    },true);
  } else {
    action(buttons,"Regenerar",async()=>{
      if (!await studioConfirm(item.engine==="qwen"?"¿Confirmas que tienes autorización para regenerar esta voz con las mismas opciones?":"¿Crear una nueva narración con las mismas opciones?")) return;
      await request(item.retry_url,{method:"POST",headers:jobHeaders,...(item.engine==="qwen"?{body:JSON.stringify({authorized:true})}:{})}); await load();
    });
    action(buttons,"Eliminar",async()=>{
      if (!await studioConfirm("¿Eliminar definitivamente el texto, el registro y el audio de este trabajo?")) return;
      if (activeId===item.id) closePlayer();
      await request(item.delete_url,{method:"DELETE",headers:jobHeaders});await load();
    },true);
  }
  if (item.error) {
    const error = document.createElement("small");error.className="text-danger d-block";error.textContent=item.error;td.append(error);
  }
  return tr;
}

async function load() {
  clearTimeout(timer);
  const id=++version;
  const params=new URLSearchParams(filters);
  params.set("page",page);
  status.textContent="Cargando historial...";
  try {
    const data=await request(form.dataset.url+"?"+params);
    if (id!==version) return;
    page=data.page;pages=data.pages;
    rows.replaceChildren(...data.items.map(render));
    document.getElementById("stat-total").textContent=data.stats.total;
    document.getElementById("stat-completed").textContent=data.stats.completed;
    document.getElementById("stat-active").textContent=data.stats.active;
    document.getElementById("stat-bytes").textContent=bytes(data.stats.audio_bytes);
    document.getElementById("page-label").textContent="Página "+page+" de "+pages;
    prev.disabled=page<=1;next.disabled=page>=pages;
    status.textContent=data.total+" resultados"+(data.stats.missing_files?" · "+data.stats.missing_files+" archivos ausentes":"");
    if (data.stats.active) timer=setTimeout(load,4000);
  } catch(error) {
    if(id===version){status.textContent=error.message;timer=setTimeout(load,5000);}
  }
}
const engineFilter=document.getElementById("engine"),voiceFilter=document.getElementById("voice");
engineFilter.addEventListener("change",()=>{if(engineFilter.value==="qwen")voiceFilter.value="";voiceFilter.disabled=engineFilter.value==="qwen";});
form.addEventListener("submit",event=>{event.preventDefault();filters=new URLSearchParams(new FormData(form));page=1;load();});
document.getElementById("reset-filters").addEventListener("click",()=>{form.reset();voiceFilter.disabled=false;filters=new URLSearchParams(new FormData(form));page=1;load();});
document.getElementById("refresh-history").addEventListener("click",load);
prev.addEventListener("click",()=>{if(page>1){page--;load();}});
next.addEventListener("click",()=>{if(page<pages){page++;load();}});
window.addEventListener("pagehide",()=>{clearTimeout(timer);version++;});
window.addEventListener("pageshow",event=>{if(event.persisted)load();});
load();
