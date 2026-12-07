"use strict";
(() => {
 const $=id=>document.getElementById(id),root=$("audio-edit");
 if(!root)return;
 const player=$(root.dataset.player), speed=$("edit-speed"), fmt=$("edit-format"), output=$("edit-speed-value"),
 duration=$("edit-duration"), status=$("edit-status"), preview=$("edit-preview"), reset=$("edit-reset"),
 exportButton=$("edit-export"), edited=$("edit-player"), result=$("edit-result"), link=$("edit-download");
 let source=null,controller=null,objectUrl=null,token=0;
 const defaultStatus="La vista previa es aproximada; la exportación aplica el cambio al archivo conservando el tono.";
 function dropOutput(){
   edited.pause();edited.removeAttribute("src");edited.load();link.removeAttribute("href");result.hidden=true;
   if(objectUrl){URL.revokeObjectURL(objectUrl);objectUrl=null;}
 }
 function controls(busy){
   for(const el of [speed,fmt,preview,reset,exportButton])el.disabled=busy;
 }
 function apply(){
   const rate=Number(speed.value);
   output.textContent=rate.toFixed(2)+"x";
   player.preservesPitch=true;
   if("webkitPreservesPitch" in player)player.webkitPreservesPitch=true;
   player.playbackRate=rate;
   const sec=player.duration;
   duration.textContent=Number.isFinite(sec)&&sec>0?"Duración original: "+sec.toFixed(1)+" s · editada aprox.: "+(sec/rate).toFixed(1)+" s":"";
 }
 function clear(){
   token++;if(controller)controller.abort();controller=null;source=null;
   player.playbackRate=1;dropOutput();root.hidden=true;controls(false);
 }
 function attach(job){
   clear();
   if(!job?.edit_audio_url)return;
   source=job;speed.value="1";fmt.value=job.format==="mp3"?"mp3":"wav";status.textContent=defaultStatus;
   root.hidden=false;apply();
 }
 speed.addEventListener("input",()=>{dropOutput();apply();status.textContent=defaultStatus;});
 fmt.addEventListener("change",()=>{dropOutput();status.textContent=defaultStatus;});
 player.addEventListener("loadedmetadata",()=>{if(source)apply();});
 player.addEventListener("play",()=>edited.pause());
 edited.addEventListener("play",()=>player.pause());
 preview.addEventListener("click",()=>{apply();player.play().catch(()=>status.textContent="Pulsa reproducir en el audio original.");});
 reset.addEventListener("click",()=>{if(!source)return;speed.value="1";fmt.value=source.format;dropOutput();apply();status.textContent=defaultStatus;});
 exportButton.addEventListener("click",async()=>{
   if(!source||controller)return;
   const current=++token,job=source,rate=Number(speed.value),format=fmt.value;
   dropOutput();player.pause();controls(true);status.textContent="Exportando audio editado con FFmpeg...";
   controller=new AbortController();
   try{
     const response=await fetch(job.edit_audio_url,{method:"POST",cache:"no-store",signal:controller.signal,
        headers:{"Content-Type":"application/json","X-Voice-Studio":"jobs"},body:JSON.stringify({speed:rate,format})});
     if(!response.ok){const data=await response.json().catch(()=>({}));throw new Error(data.error||"HTTP "+response.status);}
     const blob=await response.blob();
     if(current!==token)return;
     if(!blob.size)throw new Error("El archivo exportado está vacío.");
     objectUrl=URL.createObjectURL(blob);edited.src=objectUrl;link.href=objectUrl;
     link.download="andercode-"+job.id+"-editado-"+rate.toFixed(2)+"x."+format;
     link.textContent="Descargar "+format.toUpperCase()+" editado";result.hidden=false;
     status.textContent="Audio editado listo. Puedes escucharlo y descargarlo otra vez.";
     link.click();
   }catch(e){if(current===token&&e.name!=="AbortError")status.textContent=e.message;}
   finally{if(current===token){controller=null;controls(false);}}
 });
 window.studioAudioEdit={attach,clear};
})();
