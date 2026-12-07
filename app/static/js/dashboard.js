"use strict";
(() => {
 const $=id=>document.getElementById(id), root=$("dashboard"), status=$("dashboard-status"), refresh=$("dashboard-refresh");
 const names={ef_dora:"Dora",em_alex:"Alex",em_santa:"Santa"}, states={queued:"En cola",running:"Procesando",completed:"Completado",failed:"Error",canceled:"Cancelado"};
 let timer=null,version=0;
 function node(tag,text,cls){const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el;}
 function bytes(n){return n<1048576?(n/1024).toFixed(1)+" KB":(n/1048576).toFixed(2)+" MB";}
 function seconds(n){return n<60?n.toFixed(1)+" s":Math.floor(n/60)+" min "+Math.round(n%60)+" s";}
 function line(parent,label,value){const row=node("div");row.append(node("span",label),node("strong",value));parent.append(row);}
 function render(data){
   for(const key of ["total","completed","active"])$("metric-"+key).textContent=data.stats[key];
   $("metric-storage").textContent=bytes(data.stats.audio_bytes);
   $("metric-recordings").textContent=data.recordings;$("metric-confirmed").textContent=data.confirmed;
   $("metric-profiles").textContent=data.available_profiles+" / "+data.profiles;$("metric-default").textContent=data.default_profile||"Sin definir";
   const activity=$("motor-activity"),perf=$("motor-performance"),env=$("environment-list"),recent=$("recent-activity");
   activity.replaceChildren();perf.replaceChildren();env.replaceChildren();recent.replaceChildren();
   for(const motor of data.engines){
     const row=node("div",undefined,"motor-row"),header=node("div",undefined,"motor-line");
     header.append(node("strong",motor.name),node("span",motor.total+" trabajos"));
     const bar=node("progress");bar.max=Math.max(1,data.stats.total);bar.value=motor.total;bar.setAttribute("aria-label",motor.name+" trabajos");
     row.append(header,bar,node("small",motor.completed+" completados","muted"));activity.append(row);
     const p=node("div",undefined,"motor-row");p.append(node("strong",motor.name),node("div",motor.measured?seconds(motor.average_seconds):"Sin mediciones aún"),node("small",motor.measured+" trabajos medidos","muted"));perf.append(p);
   }
   for(const [key,label] of [["kokoro","Kokoro"],["qwen","Entorno Qwen"],["whisper","Faster Whisper"],["ffmpeg","FFmpeg"]])line(env,label,data.availability[key]?"Detectado":"No detectado");
   if(!data.recent.length)recent.append(node("p","Aún no tienes narraciones registradas.","muted"));
   for(const item of data.recent){
     const row=node("div",undefined,"recent-row"),info=node("div");
     info.append(node("strong",item.text),node("small",(names[item.voice]||item.voice)+" · "+item.format.toUpperCase()+" · "+new Date(item.created_at).toLocaleString()));
     row.append(info,node("span",states[item.status],"job-state state-"+item.status));recent.append(row);
   }
   status.textContent="Actualizado "+new Date().toLocaleTimeString()+(data.stats.missing_files?" · "+data.stats.missing_files+" archivos ausentes":"");
 }
 async function load(){
   clearTimeout(timer);const id=++version;refresh.disabled=true;
   try{const res=await fetch(root.dataset.url,{cache:"no-store"});if(!res.ok)throw new Error("HTTP "+res.status);const data=await res.json();if(id!==version)return;render(data);}
   catch(e){if(id===version)status.textContent="No se pudo cargar el dashboard: "+e.message;}
   finally{if(id===version){refresh.disabled=false;timer=setTimeout(load,10000);}}
 }
 refresh.addEventListener("click",load);window.addEventListener("pagehide",()=>{clearTimeout(timer);version++;});window.addEventListener("pageshow",e=>{if(e.persisted)load();});load();
})();
