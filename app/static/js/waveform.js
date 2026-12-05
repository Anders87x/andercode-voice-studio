"use strict";
(() => {
  // Draw peak envelopes from decoded audio, never generated decorative waveforms.
  const states = new WeakMap();
  function mount(player) {
    const section = document.querySelector('[data-wave-for="' + player.id + '"]');
    if (!section) return null;
    const canvas = section.querySelector("canvas");
    const message = section.querySelector("p");
    let peaks = null, token = 0, aborter = null;
    function draw() {
      const width = canvas.clientWidth;
      if (!width) return;
      const height = canvas.clientHeight, dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(width*dpr); canvas.height = Math.round(height*dpr);
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.scale(dpr,dpr);
      const colors = getComputedStyle(document.documentElement);
      const ratio = Number.isFinite(player.duration) && player.duration > 0 ? player.currentTime/player.duration : 0;
      if (!peaks) return;
      const bars = Math.max(1,Math.floor(width/4));
      for(let i=0;i<bars;i++) {
        const start=Math.floor(i*peaks.length/bars),end=Math.max(start+1,Math.floor((i+1)*peaks.length/bars));
        let peak=0;
        for(let j=start;j<Math.min(end,peaks.length);j++) peak=Math.max(peak,peaks[j]);
        const h=Math.max(2,peak*(height-4));
        ctx.fillStyle=colors.getPropertyValue(i/bars < ratio ? "--wave-played" : "--wave").trim();
        ctx.fillRect(i*width/bars,(height-h)/2,Math.max(1,width/bars-1.5),h);
      }
    }
    function reset() {
      token++; if(aborter)aborter.abort();
      peaks=null;section.hidden=true;draw();
    }
    async function load(url) {
      reset();const current=token;
      section.hidden=false;message.textContent="Analizando el audio...";
      aborter=new AbortController();
      let context;
      try {
        const AudioContextClass=window.AudioContext || window.webkitAudioContext;
        if(!AudioContextClass)throw new Error("Web Audio no disponible");
        const response=await fetch(url,{signal:aborter.signal,cache:"no-store"});
        if(!response.ok)throw new Error("No se pudo leer el audio");
        const data=await response.arrayBuffer();
        if(data.byteLength>64*1024*1024)throw new Error("Audio demasiado grande");
        if(current!==token)return;
        context=new AudioContextClass();
        const decoded=await context.decodeAudioData(data);
        if(current!==token)return;
        const samples=decoded.getChannelData(0);
        const bins=Math.min(1200,samples.length);
        if(!bins)throw new Error("Audio vacío");
        peaks=new Float32Array(bins);
        for(let i=0;i<bins;i++){
          const start=Math.floor(i*samples.length/bins),end=Math.floor((i+1)*samples.length/bins);
          let max=0;for(let j=start;j<end;j++)max=Math.max(max,Math.abs(samples[j]));peaks[i]=max;
        }
        message.textContent="Forma de onda real · pulsa sobre ella para avanzar.";
        draw();
      }catch(error){if(current===token){message.textContent="Forma de onda no disponible. Usa los controles del reproductor.";draw();}}
      finally{if(context)context.close().catch(()=>{});}
    }
    canvas.addEventListener("click",event=>{
      if(!peaks || !Number.isFinite(player.duration))return;
      const rect=canvas.getBoundingClientRect();
      player.currentTime=Math.max(0,Math.min(1,(event.clientX-rect.left)/rect.width))*player.duration;
    });
    player.addEventListener("timeupdate",draw);
    player.addEventListener("loadedmetadata",draw);
    document.addEventListener("studio-theme",draw);
    window.addEventListener("resize",draw);
    return {load,reset};
  }
  function state(player) {if(!states.has(player))states.set(player,mount(player));return states.get(player);}
  window.studioWaveform={load:(player,url)=>state(player)?.load(url),clear:player=>state(player)?.reset()};
})();
