"use strict";
(() => {
  const form=document.getElementById("import-form"), submit=document.getElementById("import-submit");
  const paths=document.getElementById("source-paths"), authorized=document.getElementById("authorized");
  const feedback=document.getElementById("import-feedback"), library=document.getElementById("library-status");
  const rows=document.getElementById("import-rows"), prev=document.getElementById("import-prev"), next=document.getElementById("import-next");
  const player=document.getElementById("import-player"), panel=document.getElementById("import-player-panel");
  const headers={"Content-Type":"application/json","X-Voice-Studio":"imports"};
  const states={queued:"En cola",running:"Extrayendo audio",completed:"Extraído",failed:"Error",canceled:"Cancelado"};
  let page=1,pages=1,timer=null,version=0,available=false,busy=false,playing=null;
  const url=form.dataset.url;
  function enable(){submit.disabled=busy||!available;}
  async function request(target,options={}){
    const response=await fetch(target,{cache:"no-store",...options});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.error||"HTTP "+response.status);
    return data;
  }
  function closePlayer(){player.pause();player.removeAttribute("src");player.load();playing=null;panel.hidden=true;}
  document.getElementById("close-import-player").addEventListener("click",closePlayer);
  function cell(row,value){const td=document.createElement("td");if(value!==undefined)td.textContent=value;row.append(td);return td;}
  function action(parent,label,fn,danger=false){
    const button=document.createElement("button");
    button.className="btn btn-sm "+(danger?"btn-outline-danger":"btn-outline-secondary");
    button.type="button";button.textContent=label;
    button.addEventListener("click",async()=>{button.disabled=true;try{await fn();}catch(error){feedback.textContent=error.message;}finally{button.disabled=false;}});
    parent.append(button);
  }
  function duration(value){
    if(value==null)return "—";
    const s=Math.floor(value);
    return [Math.floor(s/3600),Math.floor(s/60)%60,s%60].map(n=>String(n).padStart(2,"0")).join(":");
  }
  function render(item){
    const row=document.createElement("tr"), name=cell(row,item.source_name);
    const meta=document.createElement("small");meta.className="muted d-block";
    meta.textContent=new Date(item.created_at).toLocaleString();name.append(meta);
    const state=cell(row,states[item.status]+(item.status==="completed"&&!item.audio_url?" · archivo ausente":""));
    if(item.error){const error=document.createElement("small");error.className="text-danger d-block";error.textContent=item.error;state.append(error);}
    cell(row,duration(item.duration));cell(row,item.audio_bytes==null?"—":(item.audio_bytes/1048576).toFixed(2)+" MB");
    const actions=document.createElement("div");actions.className="import-actions";cell(row).append(actions);
    if(item.audio_url){
      action(actions,"Escuchar",()=>{playing=item.id;player.src=item.audio_url;panel.hidden=false;
        document.getElementById("import-player-title").textContent=item.source_name;panel.scrollIntoView({block:"nearest"});player.play().catch(()=>{});});
      const link=document.createElement("a");link.className="btn btn-sm btn-outline-primary";link.href=item.audio_url;link.download="";link.textContent="WAV";actions.append(link);
      const segments=document.createElement("a");segments.className="btn btn-sm btn-primary";segments.href=item.segments_url;segments.textContent="Fragmentos";actions.append(segments);
    }
    if(item.status==="queued")action(actions,"Cancelar",async()=>{await request(item.cancel_url,{method:"POST",headers});await load();},true);
    if(["completed","failed","canceled"].includes(item.status))action(actions,"Eliminar copia",async()=>{
      if(!await studioConfirm("¿Eliminar el registro, la copia WAV y sus fragmentos revisados? Tu archivo original no se modificará."))return;
      if(playing===item.id)closePlayer();
      await request(item.delete_url,{method:"DELETE",headers});await load();
    },true);
    return row;
  }
  async function load(){
    clearTimeout(timer);const id=++version;
    try{
      const data=await request(url+"?page="+page);
      if(id!==version)return;
      available=data.tools_available;enable();
      page=data.page;pages=data.pages;rows.replaceChildren(...data.items.map(render));
      library.textContent=data.total+" grabaciones · "+data.active+" activas"+(available?"":" · FFmpeg/ffprobe no disponibles");
      document.getElementById("import-page").textContent="Página "+page+" de "+pages;
      prev.disabled=page<=1;next.disabled=page>=pages;
      if(data.active)timer=setTimeout(load,2000);
    }catch(error){if(id===version){library.textContent=error.message;timer=setTimeout(load,5000);}}
  }
  form.addEventListener("submit",async event=>{
    event.preventDefault();if(busy||!available)return;
    const values=paths.value.split(/\r?\n/).map(line=>line.trim()).filter(Boolean);
    if(!values.length||values.length>10){feedback.textContent="Indica entre 1 y 10 rutas.";return;}
    busy=true;enable();feedback.textContent="Añadiendo grabaciones a la cola...";
    try{
      const data=await request(url,{method:"POST",headers,body:JSON.stringify({paths:values,authorized:authorized.checked})});
      feedback.textContent=data.items.length+" grabaciones añadidas. Mantén el trabajador activo.";
      paths.value="";authorized.checked=false;page=1;await load();
    }catch(error){feedback.textContent=error.message;}
    finally{busy=false;enable();}
  });
  prev.addEventListener("click",()=>{if(page>1){page--;load();}});
  next.addEventListener("click",()=>{if(page<pages){page++;load();}});
  document.getElementById("refresh-imports").addEventListener("click",load);
  window.addEventListener("pagehide",()=>{clearTimeout(timer);version++;});
  window.addEventListener("pageshow",event=>{if(event.persisted)load();});
  load();
})();
