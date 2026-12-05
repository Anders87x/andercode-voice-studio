undefined
const preferences = document.getElementById("preferences");
const prefsStatus = document.getElementById("preferences-status");
const saveDefaults = document.getElementById("save-defaults");
const resetDefaults = document.getElementById("reset-defaults");
let defaults = null;
function applyPrefs(values) {
  for (const [key,value] of Object.entries(values)) preferences.elements.namedItem(key).value = value;
}
async function loadPrefs() {
  try {
    const res = await fetch(preferences.dataset.url,{cache:"no-store"});
    if(!res.ok) throw new Error("No se pudo cargar la configuración.");
    const data=await res.json();
    defaults=data.defaults;applyPrefs(data.values);
    saveDefaults.disabled=false;resetDefaults.disabled=false;
  }catch(error){prefsStatus.textContent=error.message;}
}
async function savePrefs(values) {
  saveDefaults.disabled=true;resetDefaults.disabled=true;
  try {
    const res=await fetch(preferences.dataset.url,{method:"PUT",headers:{"Content-Type":"application/json","X-Voice-Studio":"jobs"},body:JSON.stringify(values)});
    const data=await res.json();
    if(!res.ok)throw new Error(data.error || "No se pudo guardar.");
    applyPrefs(data.values);prefsStatus.textContent="Preferencias guardadas correctamente.";
  }catch(error){prefsStatus.textContent=error.message;}
  finally{saveDefaults.disabled=false;resetDefaults.disabled=false;}
}
preferences.addEventListener("submit",event=>{
  event.preventDefault();
  const values=Object.fromEntries(new FormData(preferences));
  for(const key of ["speed","volume","pause_ms"])values[key]=Number(values[key]);
  savePrefs(values);
});
resetDefaults.addEventListener("click",()=>{if(defaults && window.confirm("¿Restablecer las preferencias del generador?"))savePrefs(defaults);});
loadPrefs();
