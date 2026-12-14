const root=document.documentElement,btn=document.getElementById("theme");
const isDark=()=>root.dataset.theme?root.dataset.theme==="dark":matchMedia("(prefers-color-scheme: dark)").matches;
const label=()=>btn.textContent=isDark()?"Kunduzgi rejim":"Tungi rejim";
try{const t=localStorage.getItem("ko-theme");if(t)root.dataset.theme=t}catch(e){}
label();
btn.onclick=()=>{root.dataset.theme=isDark()?"light":"dark";try{localStorage.setItem("ko-theme",root.dataset.theme)}catch(e){}label()};
document.querySelectorAll("form[data-confirm]").forEach(f=>f.addEventListener("submit",e=>{if(!confirm(f.dataset.confirm))e.preventDefault()}));
