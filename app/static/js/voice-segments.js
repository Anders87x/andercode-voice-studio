"use strict";
(() => {
 const url=document.getElementById("segment-panel").dataset.url, analyze=document.getElementById("analyze"),
 status=document.getElementById("analysis-status"), rows=document.getElementById("segment-rows"), filter=document.getElementById("review-filter"),
 player=document.getElementById("segment-player"), panel=document.getElementById("segment-player-panel");
 const headers={"Content-Type":"application/json","X-Voice-Studio":"imports"};
 let clips=[],timer=null,revision=0,mutating=false;
 const labels={pending:"Pendiente",approved:"Aprobado",rejected:"Rechazado"};
 async function request(url,options={}){
   const res=await fetch(url,{cache:"no-store",...options}),data=await res.json().catch(()=>({}));
   if(!res.ok)throw new Error(data.error||"HTTP "+res.status);return data;
 }
 function time(sec){return Math.floor(sec/60)+":"+String(Math.floor(sec%60)).padStart(2,"0")+"."+Math.floor(sec%1*10);}
 function cell(row,value){const td=document.createElement("td");td.textContent=value;row.append(td);return td;}
 function action(parent,label,fn,kind="secondary"){
   const b=document.createElement("button");b.type="button";b.className="btn btn-sm btn-outline-"+kind+" me-1 mb-1";b.textContent=label;
   b.addEventListener("click",async()=>{b.disabled=true;try{await fn();}catch(e){status.textContent=e.message;}finally{b.disabled=false;}});parent.append(b);
 }
 function render(){
   const approved=clips.filter(c=>c.review==="approved");
   document.getElementById("segment-count").textContent=clips.length+" candidatos · "+approved.length+" aprobados · "+approved.reduce((s,c)=>s+c.duration,0).toFixed(1)+" segundos aprobados";
   rows.replaceChildren();
   for(const c of clips.filter(c=>!filter.value||c.review===filter.value)){
     const tr=document.createElement("tr");
     cell(tr,time(c.start));cell(tr,c.duration.toFixed(1)+" s");cell(tr,Math.round(c.active_ratio*100)+"%");cell(tr,c.rms_db+" dBFS");cell(tr,labels[c.review]);
     const td=cell(tr,"");
     action(td,"Escuchar",()=>{player.src=c.audio_url;panel.hidden=false;document.getElementById("segment-player-title").textContent="Inicio "+time(c.start);studioWaveform.load(player,c.audio_url);player.play().catch(()=>{});});
     const a=document.createElement("a");a.className="btn btn-sm btn-outline-secondary me-1 mb-1";a.href=c.audio_url;a.download="";a.textContent="WAV";td.append(a);
     for(const [value,label,kind] of [["approved","Aprobar","success"],["rejected","Rechazar","danger"],["pending","Pendiente","secondary"]]){
       if(c.review!==value)action(td,label,async()=>{
         if(mutating)return;mutating=true;
         try{await request(c.review_url,{method:"PUT",headers,body:JSON.stringify({review:value})});await load();}
         finally{mutating=false;}
       },kind);
     }
     rows.append(tr);
   }
 }
 async function load(){
   clearTimeout(timer);const id=++revision;
   try{
     const data=await request(url);if(id!==revision)return;
     clips=data.clips;render();const state=data.state.status;
     analyze.disabled=["queued","running","completed"].includes(state);
     status.textContent=({not_started:"Listo para analizar.",queued:"En cola. Mantén worker activo.",running:"Analizando actividad acústica...",completed:clips.length?"Análisis terminado. Escucha y revisa los candidatos.":"Sin candidatos que cumplan los umbrales. Prueba otra grabación.",failed:data.state.error})[state]||state;
     if(["queued","running"].includes(state))timer=setTimeout(load,1500);
   }catch(e){if(id===revision){status.textContent=e.message;timer=setTimeout(load,5000);}}
 }
 analyze.addEventListener("click",async()=>{analyze.disabled=true;try{await request(url,{method:"POST",headers});await load();}catch(e){status.textContent=e.message;analyze.disabled=false;}});
 filter.addEventListener("change",render);
 window.addEventListener("pagehide",()=>{clearTimeout(timer);revision++;});
 window.addEventListener("pageshow",e=>{if(e.persisted)load();});
 load();
})();
