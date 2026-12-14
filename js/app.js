const $=s=>document.querySelector(s),C=["#7b2334","#1f2d52","#7a4e2d","#2f5247","#5a3560"];
const M=["yanvar","fevral","mart","aprel","may","iyun","iyul","avgust","sentyabr","oktyabr","noyabr","dekabr"];
const date=d=>{const[y,m,k]=d.split("-");return `${+k}-${M[m-1]}, ${y}`};
let saved=[];try{saved=JSON.parse(localStorage.getItem("ko-fav"))||[]}catch(e){}
const fav=new Set(saved);
const book=b=>`<article class="card book"><div class="cover" style="background:${C[B.indexOf(b)%5]}">${b[2]}</div><span class="tag">${b[1]}</span><h3>${b[2]}</h3><span class="by">${b[3]}</span><p>${b[4]}</p><div class="actions"><button type="button" class="btn alt" data-more="${B.indexOf(b)}">Batafsil</button><button type="button" class="btn" data-fav="${B.indexOf(b)}" aria-pressed="${fav.has(b[2])}">${fav.has(b[2])?"Saqlandi ✓":"Saqlash"}</button></div></article>`;
const post=n=>`<article class="post" id="p${N.indexOf(n)}"><span class="tag">${n[1]}</span> <span class="by">· ${date(n[0])}</span><h3>${n[2]}</h3><p>${n[3]}</p><details><summary>To‘liq o‘qish</summary><p>${n[4]}</p></details></article>`;
$("#shelf").innerHTML=B.concat(B).filter(b=>b[2].length<=17).map((b,i)=>`<span class="spine" style="background:${C[(i+2)%5]};height:${100+(i*37)%45}px">${b[2]}</span>`).join("");
$("#featured").innerHTML=[B[0],B[5],B[12]].map(book).join("");
$("#latest").innerHTML=N.slice(0,2).map(n=>`<div class="post"><span class="by">${date(n[0])}</span><h3><a href="#yangiliklar" data-post="${N.indexOf(n)}">${n[2]}</a></h3><p>${n[3]}</p></div>`).join("");
$("#news").innerHTML=N.map(post).join("");
$("#recent").innerHTML=N.slice(0,3).map(n=>`<li><a href="#yangiliklar" data-post="${N.indexOf(n)}">${n[2]}</a><br><span class="by">${date(n[0])}</span></li>`).join("");
document.querySelectorAll(".chips").forEach(box=>{
  const k=box.dataset.for,list=$("#list-"+k),items=B.filter(b=>b[0]===k);
  const show=t=>{list.innerHTML=items.filter(b=>t==="Barchasi"||b[1]===t).map(book).join("");[...box.children].forEach(x=>x.setAttribute("aria-pressed",x.textContent===t))};
  ["Barchasi",...new Set(items.map(b=>b[1]))].forEach(t=>{const x=document.createElement("button");x.type="button";x.className="btn alt";x.textContent=t;x.onclick=()=>show(t);box.append(x)});
  show("Barchasi");
});
function page(name){
  document.querySelectorAll("[data-page]").forEach(s=>s.hidden=s.dataset.page!==name);
  const top=["badiiy","ilmiy"].includes(name)?"kitoblar":name;
  document.querySelectorAll("nav.main>a,.drop>a").forEach(a=>a.classList.toggle("on",a.hash==="#"+top));
}
function route(){const h=location.hash.slice(1);page(["asosiy","kitoblar","badiiy","ilmiy","yangiliklar","aloqa","saqlangan"].includes(h)?h:"asosiy")}
addEventListener("hashchange",()=>{route();document.activeElement.blur();scrollTo(0,0)});route();
const norm=s=>s.toLowerCase().replace(/[‘’ʻʼ'`]/g,"");
document.querySelectorAll("form[role=search]").forEach(f=>f.onsubmit=e=>{
  e.preventDefault();const v=f.querySelector("input").value.trim();if(!v)return;
  const has=a=>norm(a.join(" ")).includes(norm(v)),b=B.filter(has),n=N.filter(has);
  $("#res-title").textContent=b.length+n.length?`“${v}” bo‘yicha natijalar: ${b.length+n.length} ta`:`“${v}” bo‘yicha hech narsa topilmadi. Boshqa so‘z yozib ko‘ring.`;
  $("#res-books").innerHTML=b.map(book).join("");$("#res-news").innerHTML=n.map(post).join("").replace(/ id="p\d+"/g,"");
  page("qidiruv");$("main").scrollIntoView();
});
$("#contact").onsubmit=e=>{e.preventDefault();const s=$("#sent");s.hidden=false;s.textContent=`Rahmat, ${$("#f-name").value}! Shakl to‘g‘ri to‘ldirildi. Bu demo versiya, shuning uchun xabar hali hech qayerga yuborilmadi.`;e.target.reset()};
const d=new Date(),y=d.getFullYear(),m=d.getMonth(),off=(new Date(y,m,1).getDay()+6)%7,len=new Date(y,m+1,0).getDate();
$("#cal-title").textContent=M[m][0].toUpperCase()+M[m].slice(1)+" "+y;$("#year").textContent=y;
let cells=Array(off).fill("").concat(Array.from({length:len},(_,i)=>i+1)),rows="<tr>"+["Du","Se","Ch","Pa","Ju","Sh","Ya"].map(x=>`<th>${x}</th>`).join("")+"</tr>";
for(let i=0;i<cells.length;i+=7)rows+="<tr>"+Array.from({length:7},(_,j)=>`<td class="${cells[i+j]===d.getDate()?"today":""}">${cells[i+j]||""}</td>`).join("")+"</tr>";
$("#cal").innerHTML=rows;

// Saqlanganlar
function renderFav(){
  const items=B.filter(b=>fav.has(b[2]));
  $("#list-fav").innerHTML=items.map(book).join("");
  $("#fav-empty").hidden=items.length>0;
  $("#fav-count").textContent=items.length;
}
function toggleFav(i){
  const t=B[i][2];
  fav.has(t)?fav.delete(t):fav.add(t);
  try{localStorage.setItem("ko-fav",JSON.stringify([...fav]))}catch(e){}
  document.querySelectorAll(`[data-fav="${i}"]`).forEach(x=>{x.setAttribute("aria-pressed",fav.has(t));x.textContent=fav.has(t)?"Saqlandi ✓":"Saqlash"});
  renderFav();
}
renderFav();

addEventListener("click",e=>{
  const more=e.target.closest("[data-more]"),f=e.target.closest("[data-fav]"),p=e.target.closest("[data-post]");
  if(f)toggleFav(+f.dataset.fav);
  if(more){const b=B[+more.dataset.more];$("#d-tag").textContent=b[1];$("#d-title").textContent=b[2];$("#d-by").textContent=b[3];$("#d-text").textContent=b[4];$("#book-dialog").showModal()}
  if(p)setTimeout(()=>{const a=$("#p"+p.dataset.post);a.querySelector("details").open=true;a.scrollIntoView({block:"center"})},50);
});

// Tungi / kunduzgi rejim
const root=document.documentElement;
const isDark=()=>root.dataset.theme?root.dataset.theme==="dark":matchMedia("(prefers-color-scheme: dark)").matches;
const label=()=>$("#theme").textContent=isDark()?"Kunduzgi rejim":"Tungi rejim";
try{const t=localStorage.getItem("ko-theme");if(t)root.dataset.theme=t}catch(e){}
label();
$("#theme").onclick=()=>{root.dataset.theme=isDark()?"light":"dark";try{localStorage.setItem("ko-theme",root.dataset.theme)}catch(e){}label()};

// Yuqoriga qaytish
addEventListener("scroll",()=>$("#up").hidden=scrollY<500,{passive:true});
$("#up").onclick=()=>scrollTo({top:0,behavior:"smooth"});

