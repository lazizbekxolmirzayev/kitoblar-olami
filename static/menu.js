// Telefonda menyuni ochib-yopish
(()=>{
const nav=document.querySelector("nav.main"),top=document.querySelector("header .top");
const b=document.createElement("button");
b.type="button";b.className="burger";b.textContent="☰";b.setAttribute("aria-label","Menyu");b.setAttribute("aria-expanded","false");
top.insertBefore(b,top.children[1]);
const set=o=>{nav.classList.toggle("open",o);b.setAttribute("aria-expanded",o);b.textContent=o?"✕":"☰"};
b.onclick=()=>set(!nav.classList.contains("open"));
nav.addEventListener("click",e=>{if(e.target.closest("a"))set(false)});
})();
