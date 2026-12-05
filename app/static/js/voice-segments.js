"use strict";
(() => {
 const url=document.getElementById("segment-panel").dataset.url, analyze=document.getElementById("analyze"),
 status=document.getElementById("analysis-status"), rows=document.getElementById("segment-rows"), filter=document.getElementById("review-filter"),
 player=document.getElementById("segment-player"), panel=document.getElementById("segment-player-panel");
 const bulk=document.getElementById("transcribe-all"), cancel=document.getElementById("cancel-transcripts"),
 summary=document.getElementById("transcript-summary"), editor=document.getElementById("transcript-editor"),
 input=document.getElementById("transcript-text"), confirmed=document.getElementById("confirm-text"),
 save=document.getElementById("save-transcript"), editorStatus=document.getElementById("editor-status");
 const selectAll=document.getElementById("select-all-transcripts"), confirmSelected=document.getElementById("confirm-selected"),
 clearSelection=document.getElementById("clear-selection"), bulkStatus=document.getElementById("bulk-confirm-status");
 const selected=new Map();
 let confirmUrl="",confirming=false;
 const canConfirm=c=>c.review==="approved"&&c.transcript_status==="completed"&&!c.transcript_confirmed&&Boolean(c.transcript.trim());
 const visible=()=>clips.filter(c=>!filter.value||c.review===filter.value);
 function syncSelection(){
   const eligibleVisible=visible().filter(canConfirm);
   const valid=new Map(eligibleVisible.map(c=>[c.id,c.transcript]));
   for(const [id,text] of selected)if(valid.get(id)!==text)selected.delete(id);
   selectAll.disabled=confirming||!eligibleVisible.length;
   selectAll.checked=eligibleVisible.length>0&&selected.size===eligibleVisible.length;
   selectAll.indeterminate=selected.size>0&&selected.size<eligibleVisible.length;
   confirmSelected.disabled=confirming||!selected.size;
   confirmSelected.textContent="Confirmar seleccionados ("+selected.size+")";
   clearSelection.disabled=confirming||!selected.size;
 }
 const headers={"Content-Type":"application/json","X-Voice-Studio":"imports"};
 let clips=[],timer=null,revision=0,mutating=false,whisper=false,bulkUrl="",cancelUrl="",editing=null;
 const labels={pending:"Pendiente",approved:"Aprobado",rejected:"Rechazado"};
 const transcriptLabels={not_started:"Sin texto",queued:"En cola",running:"Transcribiendo",completed:"Por revisar",failed:"Error"};
 const active=c=>["queued","running"].includes(c.transcript_status);
 const eligible=c=>c.review==="approved"&&["not_started","failed"].includes(c.transcript_status);
 async function request(url,options={}){
   const res=await fetch(url,{cache:"no-store",...options}),data=await res.json().catch(()=>({}));
   if(!res.ok)throw new Error(data.error||"HTTP "+res.status);return data;
 }
 function time(sec){return Math.floor(sec/60)+":"+String(Math.floor(sec%60)).padStart(2,"0")+"."+Math.floor(sec%1*10);}
 function cell(row,value){const td=document.createElement("td");td.textContent=value;row.append(td);return td;}
 function action(parent,label,fn,kind="secondary"){
   const b=document.createElement("button");b.type="button";b.className="btn btn-sm btn-outline-"+kind+" me-1 mb-1";b.textContent=label;
   b.addEventListener("click",async()=>{b.disabled=true;try{await fn();}catch(e){summary.textContent=e.message;}finally{b.disabled=false;}});parent.append(b);
 }
 function listen(c){player.src=c.audio_url;panel.hidden=false;document.getElementById("segment-player-title").textContent="Inicio "+time(c.start);studioWaveform.load(player,c.audio_url);player.play().catch(()=>{});}
 function edit(c){
   if(editing&&!editor.hidden&&(input.value!==editing.transcript||confirmed.checked!==Boolean(editing.transcript_confirmed))){
     editorStatus.textContent="Guarda o cierra la edición actual antes de abrir otra.";return;
   }
   editing=c;input.value=c.transcript||"";confirmed.checked=Boolean(c.transcript_confirmed);
   document.getElementById("transcript-title").textContent="Fragmento "+time(c.start)+" · "+c.duration.toFixed(1)+" s";
   editor.hidden=false;editorStatus.textContent="Escucha el fragmento antes de confirmar.";
   listen(c);editor.scrollIntoView({block:"nearest"});input.focus();
 }
 function render(){
   const approved=clips.filter(c=>c.review==="approved"), ready=approved.filter(c=>c.transcript_confirmed),
   queued=approved.filter(c=>c.transcript_status==="queued").length,running=approved.filter(c=>c.transcript_status==="running").length;
   document.getElementById("segment-count").textContent=clips.length+" candidatos · "+approved.length+" aprobados · "+approved.reduce((s,c)=>s+c.duration,0).toFixed(1)+" segundos aprobados";
   summary.textContent=(whisper?"Whisper Small disponible":"Instala requirements-whisper.txt para transcribir automáticamente")+
     " · "+ready.length+"/"+approved.length+" textos confirmados · "+queued+" en cola · "+running+" procesando";
   bulk.disabled=!whisper||!approved.some(eligible)||mutating;
   cancel.disabled=!queued||mutating;
   syncSelection();
   rows.replaceChildren();
   for(const c of visible()){
     const tr=document.createElement("tr");
     const pick=cell(tr,"");
     if(canConfirm(c)){
       const check=document.createElement("input");check.type="checkbox";check.checked=selected.has(c.id);check.disabled=confirming;
       check.setAttribute("aria-label","Seleccionar texto del fragmento "+time(c.start));
       check.addEventListener("change",()=>{if(check.checked)selected.set(c.id,c.transcript);else selected.delete(c.id);syncSelection();});
       pick.append(check);
     }else pick.textContent="—";
     cell(tr,time(c.start));cell(tr,c.duration.toFixed(1)+" s");cell(tr,Math.round(c.active_ratio*100)+"%");cell(tr,c.rms_db+" dBFS");cell(tr,labels[c.review]);
     const textCell=cell(tr,c.transcript_confirmed?"Confirmado":transcriptLabels[c.transcript_status]);
     if(c.transcript){const p=document.createElement("small");p.className="d-block muted segment-transcript";p.textContent=c.transcript;textCell.append(p);}
     if(c.transcript_error){const p=document.createElement("small");p.className="d-block text-danger";p.textContent=c.transcript_error;textCell.append(p);}
     const td=cell(tr,"");
     action(td,"Escuchar",()=>listen(c));
     const a=document.createElement("a");a.className="btn btn-sm btn-outline-secondary me-1 mb-1";a.href=c.audio_url;a.download="";a.textContent="WAV";td.append(a);
     if(c.review==="approved"&&!active(c)){
       if(whisper&&eligible(c))action(td,"Transcribir",async()=>{await request(c.transcript_url,{method:"POST",headers});await load();},"primary");
       action(td,c.transcript?"Editar texto":"Texto manual",()=>edit(c),"primary");
     }
     if(!active(c))for(const [value,label,kind] of [["approved","Aprobar","success"],["rejected","Rechazar","danger"],["pending","Pendiente","secondary"]]){
       if(c.review!==value)action(td,label,async()=>{
         if(mutating)return;mutating=true;
         try{await request(c.review_url,{method:"PUT",headers,body:JSON.stringify({review:value})});}
         finally{mutating=false;await load();}
       },kind);
     }
     rows.append(tr);
   }
 }
 async function load(){
   clearTimeout(timer);const id=++revision;
   try{
     const data=await request(url);if(id!==revision)return;
     clips=data.clips;whisper=data.whisper_available;bulkUrl=data.transcribe_url;cancelUrl=data.cancel_transcripts_url;confirmUrl=data.confirm_many_url;
     render();const state=data.state.status;
     analyze.disabled=["queued","running","completed"].includes(state);
     status.textContent=({not_started:"Listo para analizar.",queued:"En cola. Mantén worker activo.",running:"Analizando actividad acústica...",completed:clips.length?"Análisis terminado. Escucha y revisa los candidatos.":"Sin candidatos que cumplan los umbrales. Prueba otra grabación.",failed:data.state.error})[state]||state;
     if(["queued","running"].includes(state)||clips.some(active))timer=setTimeout(load,1500);
   }catch(e){if(id===revision){status.textContent=e.message;timer=setTimeout(load,5000);}}
 }
 analyze.addEventListener("click",async()=>{analyze.disabled=true;try{await request(url,{method:"POST",headers});await load();}catch(e){status.textContent=e.message;analyze.disabled=false;}});
 bulk.addEventListener("click",async()=>{if(mutating)return;mutating=true;bulk.disabled=true;try{await request(bulkUrl,{method:"POST",headers});}catch(e){summary.textContent=e.message;}finally{mutating=false;await load();}});
 cancel.addEventListener("click",async()=>{if(mutating)return;mutating=true;cancel.disabled=true;try{await request(cancelUrl,{method:"POST",headers});}catch(e){summary.textContent=e.message;}finally{mutating=false;await load();}});
 input.addEventListener("input",()=>{confirmed.checked=false;});
 save.addEventListener("click",async()=>{
   if(!editing)return;save.disabled=true;
   try{await request(editing.transcript_url,{method:"PUT",headers,body:JSON.stringify({text:input.value,confirmed:confirmed.checked})});
     editing=null;editor.hidden=true;await load();
   }catch(e){editorStatus.textContent=e.message;}finally{save.disabled=false;}
 });
 document.getElementById("close-transcript").addEventListener("click",async()=>{
   if(editing&&(input.value!==editing.transcript||confirmed.checked!==Boolean(editing.transcript_confirmed))&&!await studioConfirm("¿Cerrar sin guardar los cambios?"))return;
   editing=null;editor.hidden=true;
 });
 selectAll.addEventListener("change",()=>{
   selected.clear();
   if(selectAll.checked)for(const c of visible().filter(canConfirm))selected.set(c.id,c.transcript);
   render();
 });
 clearSelection.addEventListener("click",()=>{selected.clear();render();});
 confirmSelected.addEventListener("click",async()=>{
   if(confirming||!selected.size)return;
   if(editing&&!editor.hidden){bulkStatus.textContent="Guarda o cierra la edición individual antes de confirmar el lote.";return;}
   const items=[...selected].map(([id,text])=>({id,text}));
   confirming=true;render();
   try{
     if(!await studioConfirm("¿Confirmas que revisaste los "+items.length+" fragmentos seleccionados y que sus textos coinciden con lo que se escucha?"))return;
     const result=await request(confirmUrl,{method:"POST",headers,body:JSON.stringify({items,acknowledged:true})});
     selected.clear();await load();
     bulkStatus.textContent=result.confirmed+" transcripciones confirmadas correctamente.";
   }catch(e){await load();bulkStatus.textContent=e.message;}
   finally{confirming=false;render();}
 });
 filter.addEventListener("change",render);
 window.addEventListener("pagehide",()=>{clearTimeout(timer);revision++;});
 window.addEventListener("pageshow",e=>{if(e.persisted)load();});
 load();
})();
