"use strict";
(() => {
 const select=document.getElementById("qwen-reference");
 if(!select)return;
 const player=document.getElementById("qwen-reference-player"), transcript=document.getElementById("qwen-transcript"),
 command=document.getElementById("qwen-command"),status=document.getElementById("qwen-copy-status");
 function update(){
   const option=select.selectedOptions[0];
   player.pause();player.src=option.dataset.audio;
   transcript.textContent=option.dataset.transcript;
   command.value=".\\.venv-qwen\\Scripts\\python.exe -m scripts.test_qwen --device cuda --reference "+option.value+" --confirm-own-voice";
   status.textContent="";
 }
 select.addEventListener("change",update);
 document.getElementById("copy-qwen").addEventListener("click",async()=>{
   try{await navigator.clipboard.writeText(command.value);status.textContent="Comando copiado.";}
   catch(e){command.select();status.textContent="Pulsa Ctrl+C para copiar.";}
 });
 update();
})();
