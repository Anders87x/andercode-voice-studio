"use strict";
(() => {
 const $=id=>document.getElementById(id), form=$("profile-form"), url=form.dataset.url, select=$("profile-reference"),
 player=$("profile-player"), status=$("profile-status"), save=$("profile-save"), list=$("profile-list");
 const headers={"Content-Type":"application/json","X-Voice-Studio":"imports"};
 let editing=null,busy=false;
 async function request(target,options={}){
   const res=await fetch(target,{cache:"no-store",...options}),data=await res.json().catch(()=>({}));
   if(!res.ok)throw new Error(data.error||"HTTP "+res.status);return data;
 }
 function preview(){
   const option=select.selectedOptions[0];
   player.pause();player.removeAttribute("src");player.load();player.hidden=!option?.value;
   $("profile-transcript").textContent=option?.dataset.transcript||"";
   if(option?.value)player.src=option.dataset.audio;
 }
 function reset(){
   editing=null;form.reset();$("profile-title").textContent="Crear perfil";preview();
 }
 function edit(item){
   editing=item.id;$("profile-title").textContent="Editar perfil";$("profile-name").value=item.name;
   $("profile-description").value=item.description;select.value=item.available?item.clip_id:"";
   $("profile-default").checked=Boolean(item.is_default);$("profile-authorized").checked=false;
   preview();$("profile-name").focus();
 }
 function button(parent,label,fn,kind="secondary"){
   const b=document.createElement("button");b.type="button";b.className="btn btn-sm btn-outline-"+kind;b.textContent=label;
   b.addEventListener("click",async()=>{if(busy)return;b.disabled=true;try{await fn();}catch(e){status.textContent=e.message;}finally{b.disabled=false;}});
   parent.append(b);
 }
 async function load(){
   const data=await request(url);list.replaceChildren();$("profile-count").textContent=data.items.length+" perfiles";
   for(const item of data.items){
     const card=document.createElement("div");card.className="panel voice-card";
     const title=document.createElement("h2");title.textContent=item.name+(item.is_default?" · Predeterminado":"");
     const desc=document.createElement("p");desc.textContent=item.description||"Sin descripción";
     const info=document.createElement("p");info.className="muted small";info.textContent=item.available?item.source_name+" · "+item.duration.toFixed(1)+" s":"Referencia no disponible. Edita el perfil.";
     card.append(title,desc,info);
     const actions=document.createElement("div");actions.className="d-flex flex-wrap gap-2";
     if(item.available){const a=document.createElement("a");a.className="btn btn-sm btn-primary";a.textContent="Usar voz";a.href=form.dataset.generator+"?profile="+encodeURIComponent(item.id);actions.append(a);}
     button(actions,"Editar",()=>edit(item));
     button(actions,"Eliminar",async()=>{
       if(!await studioConfirm("¿Eliminar el perfil? Sus grabaciones y audios generados se conservarán."))return;
       await request(url+"/"+item.id,{method:"DELETE",headers});if(editing===item.id)reset();await load();status.textContent="Perfil eliminado.";
     },"danger");
     card.append(actions);list.append(card);
   }
 }
 select.addEventListener("change",preview);
 $("profile-reset").addEventListener("click",reset);
 form.addEventListener("submit",async e=>{
   e.preventDefault();if(busy)return;busy=true;save.disabled=true;
   try{
     const data={name:$("profile-name").value,description:$("profile-description").value,reference:select.value,is_default:$("profile-default").checked,authorized:$("profile-authorized").checked};
     await request(editing?url+"/"+editing:url,{method:editing?"PUT":"POST",headers,body:JSON.stringify(data)});
     reset();await load();status.textContent="Perfil guardado correctamente.";
   }catch(e){status.textContent=e.message;}finally{busy=false;save.disabled=select.options.length<2;}
 });
 load().catch(e=>status.textContent=e.message);
})();
