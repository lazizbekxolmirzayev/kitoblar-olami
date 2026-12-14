(()=>{
const box=document.getElementById("cal-box");if(!box)return;
const M="yanvar fevral mart aprel may iyun iyul avgust sentyabr oktyabr noyabr dekabr".split(" ");
const D="Yakshanba Dushanba Seshanba Chorshanba Payshanba Juma Shanba".split(" ");
const cap=s=>s[0].toUpperCase()+s.slice(1),two=n=>String(n).padStart(2,"0");
let shift=0;
box.innerHTML='<div class="today-box"><span class="big-day"></span><div><strong class="wd"></strong><br><span class="full"></span><br><span class="clock"></span></div></div><div class="cal-head"><button type="button" data-s="-1" aria-label="Oldingi oy">‹</button><button type="button" data-s="0" class="cal-title" title="Joriy oyga qaytish"></button><button type="button" data-s="1" aria-label="Keyingi oy">›</button></div><table></table>';
const q=s=>box.querySelector(s);
function draw(){
  const now=new Date(),first=new Date(now.getFullYear(),now.getMonth()+shift,1),y=first.getFullYear(),m=first.getMonth();
  const off=(first.getDay()+6)%7,len=new Date(y,m+1,0).getDate();
  q(".cal-title").textContent=cap(M[m])+" "+y;
  let h="<tr>"+["Du","Se","Ch","Pa","Ju","Sh","Ya"].map(x=>`<th>${x}</th>`).join("")+"</tr><tr>";
  for(let i=0;i<Math.ceil((off+len)/7)*7;i++){
    const d=i-off+1,ok=d>0&&d<=len;
    h+=`<td class="${ok&&!shift&&d===now.getDate()?"today":i%7===6?"sun":""}">${ok?d:""}</td>`+(i%7===6?"</tr><tr>":"");
  }
  q("table").innerHTML=h+"</tr>";
}
let last;
function tick(){
  const n=new Date();
  q(".big-day").textContent=n.getDate();q(".wd").textContent=D[n.getDay()];
  q(".full").textContent=`${n.getDate()}-${M[n.getMonth()]}, ${n.getFullYear()}`;
  q(".clock").textContent=two(n.getHours())+":"+two(n.getMinutes())+":"+two(n.getSeconds());
  if(last!==n.toDateString()){last=n.toDateString();draw()}
}
box.addEventListener("click",e=>{const b=e.target.closest("[data-s]");if(b){shift=+b.dataset.s?shift+ +b.dataset.s:0;draw()}});
tick();setInterval(tick,1000);
})();
