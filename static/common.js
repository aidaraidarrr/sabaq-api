const S=(()=>{
const DAYS=["Дүйсенбі","Сейсенбі","Сәрсенбі","Бейсенбі","Жұма","Сенбі","Жексенбі"];
let cache=[];
const tok=()=>{try{return localStorage.getItem("tok")||""}catch(e){return""}};
const api=async(p,o={})=>{const h={"Content-Type":"application/json"};if(tok())h.Authorization="Bearer "+tok();const r=await fetch("/api"+p,{...o,headers:h});if(!r.ok){let d="";try{d=(await r.json()).detail}catch(e){}const er=new Error(typeof d==="string"&&d?d:"Қате "+r.status);er.status=r.status;throw er}return r.status===204?null:r.json()};
const reload=()=>api("/lessons").then(d=>{cache=d}).catch(()=>{cache=[]});
const ready=reload();
const logout=()=>{try{localStorage.removeItem("tok")}catch(e){}location.href="login.html"};
const toMin=t=>{const[h,m]=t.split(":").map(Number);return h*60+m};
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const hours=l=>l.reduce((s,i)=>s+(toMin(i.end)-toMin(i.start))/60,0);
const P=[["index.html","Басты бет"],["kestesi.html","Сабақ кестесі"],["bugin.html","Бүгін"],["toptar.html","Топтар"],["oqytushylar.html","Оқытушылар"],["biz.html","Біз туралы"]];
const shell=(t,s)=>{const cur=location.pathname.split("/").pop()||"index.html";const a=!!tok();const L=a?P:[...P,["login.html","Кіру"]];
document.body.insertAdjacentHTML("afterbegin",`<header><h1>${t}</h1><p>${s}</p></header><nav>${L.map(([h,n])=>`<a href="${h}"${h===cur?' aria-current="page"':""}>${n}</a>`).join("")}${a?'<a href="#" id="out">Шығу</a>':""}</nav>`);
const o=document.getElementById("out");if(o)o.onclick=e=>{e.preventDefault();try{localStorage.removeItem("tok")}catch(x){}location.href="index.html"}};
const group=(l,k)=>{const m={};l.forEach(i=>{const v=i[k]||"—";(m[v]=m[v]||[]).push(i)});return Object.entries(m).sort((a,b)=>a[0].localeCompare(b[0]))};
return{DAYS,get:()=>cache,toMin,esc,hours,shell,group,api,reload,ready,logout,isAdmin:()=>!!tok()};
})();
