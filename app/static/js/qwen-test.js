"use strict";
(() => {
 const $=id=>document.getElementById(id), form=$("qwen-form"), url=form.dataset.url,
 select=$("qwen-reference"), reference=$("qwen-reference-player"), text=$("qwen-text"), generate=$("qwen-generate"),
 status=$("qwen-status"), rows=$("qwen-rows"), history=$("qwen-history-status"), player=$("qwen-player"), result=$("qwen-result");
 const profile=$("qwen-profile");
 const headers={"Content-Type":"application/json","X-Voice-Studio":"imports"};
 const labels={queued:"En cola",running:"Generando",completed:"Completado",failed:"Error",canceled:"Cancelado"};
 let available=false,busy=false,timer=null,version=0,playing=null,watch=null;
 function enable(){generate.disabled=busy||!available||!select;}
 async function request(target,options={}){
   const res=await fetch(target,{cache:"no-store",...options}),data=await res.json().catch(()=>({}));
   if(!res.ok)throw new Error(data.error||"HTTP "+res.status);return data;
 }
 function update(){
   if(!select)return;
   const option=select.selectedOptions[0];
   reference.pause();reference.src=option.dataset.audio;
   $("qwen-transcript").textContent=option.dataset.transcript;
 }
 function count(){$("qwen-count").textContent=text.value.length+" / "+text.maxLength+" caracteres";}
 text.addEventListener("input",count);count();
 function useProfile(){
   if(profile?.value)select.value=profile.selectedOptions[0].dataset.reference;
   update();
 }
 if(select){
   select.addEventListener("change",()=>{if(profile)profile.value="";update();});
   if(profile)profile.addEventListener("change",useProfile);
   useProfile();
 }
 function close(){
   studioWaveform.clear(player);player.pause();player.removeAttribute("src");player.load();result.hidden=true;playing=null;
 }
 $("qwen-close").addEventListener("click",close);
 function listen(item){
   playing=item.id;player.src=item.audio_url;result.hidden=false;
   $("qwen-result-text").textContent=item.text;
   $("qwen-download").href=item.audio_url;$("qwen-download").download="andercode-qwen-"+item.id+"."+item.format;
   $("qwen-download").textContent="Descargar "+item.format.toUpperCase();
   studioWaveform.load(player,item.audio_url);result.scrollIntoView({block:"nearest"});
 }
 function cell(tr,value){const td=document.createElement("td");td.textContent=value||"";tr.append(td);return td;}
 function button(td,label,fn,kind="secondary"){
   const b=document.createElement("button");b.type="button";b.className="btn btn-sm btn-outline-"+kind+" me-1 mb-1";b.textContent=label;
   b.addEventListener("click",async()=>{b.disabled=true;try{await fn();}catch(e){status.textContent=e.message;}finally{b.disabled=false;}});td.append(b);
 }
 function render(item){
   const tr=document.createElement("tr"), first=cell(tr,item.text);
   const date=document.createElement("small");date.className="muted d-block";date.textContent=new Date(item.created_at).toLocaleString();first.append(date);
   cell(tr,item.profile_name?item.profile_name+" · "+item.source_name:item.source_name);cell(tr,item.device.toUpperCase());
   const state=cell(tr,labels[item.status]+(item.cancel_requested&&item.status==="running"?" · cancelando":""));
   if(item.error){const p=document.createElement("small");p.className="text-danger d-block";p.textContent=item.error;state.append(p);}
   cell(tr,item.duration==null?"—":item.duration.toFixed(1)+" s");const td=cell(tr,"");
   if(item.audio_url){
     button(td,"Escuchar",()=>listen(item),"primary");
     const a=document.createElement("a");a.className="btn btn-sm btn-outline-primary me-1 mb-1";a.href=item.audio_url;a.download="";a.textContent=item.format.toUpperCase();td.append(a);
   }
   if(["queued","running"].includes(item.status)){
     if(!item.cancel_requested)button(td,"Cancelar",async()=>{await request(item.cancel_url,{method:"POST",headers});await load();},"danger");
   }else{
     button(td,"Eliminar",async()=>{if(!await studioConfirm("¿Eliminar esta clonación y su audio?"))return;if(playing===item.id)close();await request(item.delete_url,{method:"DELETE",headers});await load();},"danger");
   }
   return tr;
 }
 async function load(){
   clearTimeout(timer);const id=++version;
   try{
     const data=await request(url);if(id!==version)return;
     available=data.available;enable();rows.replaceChildren(...data.items.map(render));
     const active=data.items.filter(j=>["queued","running"].includes(j.status));
     history.textContent=data.items.length+" trabajos visibles · "+active.length+" activos"+(available?"":" · Falta .venv-qwen");
     const item=data.items.find(j=>j.id===watch);
     if(item){
       status.textContent=labels[item.status]+(item.error?" · "+item.error:item.status==="queued"?" · Mantén el worker abierto.":item.status==="running"?(item.chunks_total?" · Fragmentos "+item.chunks_done+"/"+item.chunks_total:" · Cargando modelo o sintetizando."):"");
       if(!["queued","running"].includes(item.status)){watch=null;if(item.audio_url)listen(item);}
     }
     if(active.length)timer=setTimeout(load,1500);
   }catch(e){if(id===version){history.textContent=e.message;timer=setTimeout(load,5000);}}
 }
 form.addEventListener("submit",async e=>{
   e.preventDefault();if(busy||!available||!select)return;
   busy=true;enable();
   try{
     const job=await request(url,{method:"POST",headers,body:JSON.stringify({reference:select.value,profile:profile?.value||null,text:text.value,device:$("qwen-device").value,authorized:$("qwen-authorized").checked})});
     watch=job.id;status.textContent="Trabajo añadido a la cola.";await load();
   }catch(e){status.textContent=e.message;}finally{busy=false;enable();}
 });
 $("qwen-refresh").addEventListener("click",load);
 window.addEventListener("pagehide",()=>{clearTimeout(timer);version++;});
 window.addEventListener("pageshow",e=>{if(e.persisted)load();});
 load();
})();
