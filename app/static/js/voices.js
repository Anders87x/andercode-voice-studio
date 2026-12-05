"use strict";
(() => {
  const catalog=document.getElementById("voice-catalog"), buttons=[...catalog.querySelectorAll(".voice-preview")];
  const status=document.getElementById("voice-preview-status"), player=document.getElementById("voice-player"), cancel=document.getElementById("voice-cancel");
  const headers={"Content-Type":"application/json","X-Voice-Studio":"jobs"};
  const installed=buttons.some(button=>!button.disabled);
  let active=null,timer=null,submitting=false;
  async function request(url,options={}) {
    const response=await fetch(url,{cache:"no-store",...options});
    const data=await response.json().catch(()=>({}));
    if(!response.ok){const error=new Error(data.error||"HTTP "+response.status);error.status=response.status;throw error;}
    return data;
  }
  function busy(value){buttons.forEach(button=>button.disabled=value||!installed);cancel.hidden=!active;cancel.disabled=false;}
  function end(job){
    clearTimeout(timer);active=null;busy(false);
    if(job.status==="completed"&&job.audio_url){
      player.src=job.audio_url;player.hidden=false;studioWaveform.load(player,job.audio_url);
      status.textContent="Muestra lista. Pulsa reproducir para escucharla.";
    }else status.textContent=job.status==="canceled"?"Muestra cancelada.":(job.error||"No se pudo generar la muestra.");
  }
  async function poll(){
    const current=active;if(!current)return;
    try{
      const job=await request(current.status_url);if(active!==current)return;
      if(["completed","failed","canceled"].includes(job.status)){end(job);return;}
      cancel.disabled=Boolean(job.cancel_requested);
      status.textContent=job.cancel_requested?"Cancelando muestra...":job.status==="queued"?"En cola. Comprueba que worker.py está activo.":"Generando muestra...";
    }catch(error){if(active!==current)return;if(error.status===404){end({status:"failed",error:"Trabajo no encontrado."});return;}status.textContent="Sin conexión con el servidor. Reintentando...";}
    if(active===current)timer=setTimeout(poll,1200);
  }
  buttons.forEach(button=>button.addEventListener("click",async()=>{
    if(active||submitting)return;submitting=true;busy(true);
    player.pause();studioWaveform.clear(player);player.hidden=true;player.removeAttribute("src");player.load();
    status.textContent="Solicitando muestra de "+button.dataset.name+"...";
    try{
      active=await request(catalog.dataset.url,{method:"POST",headers,body:JSON.stringify({
        text:"Hola, bienvenidos a AnderCode Voice Studio. Esta es una muestra de voz generada con inteligencia artificial local.",
        voice:button.dataset.voice,device:catalog.dataset.device,speed:1,format:"wav",volume:100,pause_ms:400})});
      busy(true);poll();
    }catch(error){status.textContent=error.message;busy(false);}
    finally{submitting=false;}
  }));
  cancel.addEventListener("click",async()=>{
    if(!active)return;const current=active;cancel.disabled=true;
    try{const job=await request(current.cancel_url,{method:"POST",headers});if(active===current&&["completed","failed","canceled"].includes(job.status))end(job);}
    catch(error){if(active===current){status.textContent=error.message;cancel.disabled=false;}}
  });
  window.addEventListener("pagehide",()=>clearTimeout(timer));
  window.addEventListener("pageshow",event=>{if(event.persisted&&active)poll();});
})();
