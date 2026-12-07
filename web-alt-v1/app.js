const CATS = {restaurant:"Restaurant", baeckerei:"Bäckerei", konditorei:"Konditorei", metzgerei:"Metzgerei", cafe:"Café", takeaway:"Take-away"};
const ICON = {restaurant:"🍴", baeckerei:"🥖", konditorei:"🍰", metzgerei:"🥩", cafe:"☕", takeaway:"🥡"};
const TAGS = ["vegetarisch","vegan","glutenfrei","fleisch","fisch","suppe","salat"];
const DEFAULT_POS = {lat:47.3779, lng:8.5403}; // Zürich HB
const state = {pos:DEFAULT_POS, radius:2, day:null, cats:new Set(), tags:new Set(), view:"map"};
const data = window.LUNCH_DATA || [];
const dayLabel = d => new Date(d+"T12:00").toLocaleDateString("de-CH",{weekday:"long", day:"numeric", month:"numeric"});
const chf = p => p==null ? "" : "CHF " + p.toFixed(2);

function km(a,b){const R=6371,r=x=>x*Math.PI/180,dLa=r(b.lat-a.lat),dLo=r(b.lng-a.lng);
  const h=Math.sin(dLa/2)**2+Math.cos(r(a.lat))*Math.cos(r(b.lat))*Math.sin(dLo/2)**2;return 2*R*Math.asin(Math.sqrt(h));}

// Tag-Auswahl aus den vorhandenen Menüdaten
const days=[...new Set(data.flatMap(b=>b.menus.map(m=>m.date)))].sort();
const todayIso=new Date().toISOString().slice(0,10);
state.day = days.includes(todayIso) ? todayIso : days[0];
const daySel=document.getElementById("day");
daySel.innerHTML=days.map(d=>`<option value="${d}" ${d===state.day?"selected":""}>${d===todayIso?"Heute, ":""}${dayLabel(d)}</option>`).join("");
daySel.onchange=e=>{state.day=e.target.value;render();};
document.getElementById("radius").onchange=e=>{state.radius=+e.target.value;render(true);};

function chipRow(el,items,set,label){
  el.innerHTML=items.map(k=>`<button class="chip" data-k="${k}">${label(k)}</button>`).join("");
  el.onclick=e=>{const k=e.target.dataset.k;if(!k)return;set.has(k)?set.delete(k):set.add(k);e.target.classList.toggle("on");render();};
}
chipRow(document.getElementById("cats"),Object.keys(CATS).filter(c=>data.some(b=>b.category===c)),state.cats,k=>ICON[k]+" "+CATS[k]);
chipRow(document.getElementById("tags"),TAGS,state.tags,k=>k[0].toUpperCase()+k.slice(1));

document.querySelectorAll(".tab").forEach(t=>t.onclick=()=>{
  document.querySelectorAll(".tab").forEach(x=>x.classList.toggle("active",x===t));
  state.view=t.dataset.view;document.getElementById("main").className="view-"+state.view;
  if(state.view==="map")setTimeout(()=>map.invalidateSize(),0);
});

// Karte
const map=L.map("map").setView([state.pos.lat,state.pos.lng],14);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:19,attribution:"© OpenStreetMap"}).addTo(map);
const markers=L.layerGroup().addTo(map);
let meMarker=null,ring=null;

function visible(){
  return data.map(b=>{
    const dist=km(state.pos,b.location);
    const menu=b.menus.find(m=>m.date===state.day);
    let items=menu?menu.items:[];
    if(state.tags.size)items=items.filter(i=>[...state.tags].every(t=>i.tags.includes(t)||(t==="vegetarisch"&&i.tags.includes("vegan"))));
    return {...b,dist,items};
  }).filter(b=>b.dist<=state.radius && (!state.cats.size||state.cats.has(b.category)) && b.items.length)
    .sort((a,b)=>a.dist-b.dist);
}

const dishHtml=i=>`<div class="dish"><div><div>${i.title}</div>${i.description?`<div class="muted">${i.description}</div>`:""}
  <div>${i.tags.map(t=>`<span class="tag ${t}">${t}</span>`).join("")}</div></div><div class="price">${chf(i.priceChf)}</div></div>`;
const distTxt=d=>d<1?Math.round(d*1000)+" m":d.toFixed(1)+" km";

function render(fit){
  const list=visible();
  markers.clearLayers();
  list.forEach(b=>{
    const icon=L.divIcon({className:"",html:`<div style="font-size:26px;filter:drop-shadow(0 1px 2px #0006)">${ICON[b.category]}</div>`,iconSize:[30,30],iconAnchor:[15,15]});
    L.marker([b.location.lat,b.location.lng],{icon}).addTo(markers)
      .bindPopup(`<b>${b.name}</b><br><span class="muted">${CATS[b.category]} · ${distTxt(b.dist)} · ${b.location.address}</span>${b.items.map(dishHtml).join("")}`);
  });
  if(ring)ring.remove();
  ring=L.circle([state.pos.lat,state.pos.lng],{radius:state.radius*1000,color:"#d9480f",weight:1,fillOpacity:.04}).addTo(map);
  if(fit&&state.radius<50)map.fitBounds(ring.getBounds());
  document.getElementById("list").innerHTML=list.length?list.map(b=>`
    <article class="card"><h3><span>${ICON[b.category]} ${b.name}</span><span class="muted">${distTxt(b.dist)}</span></h3>
    <div class="meta"><span class="badge">${CATS[b.category]}</span> · ${b.location.address}, ${b.location.zip} ${b.location.city} · ${b.openingHours||""}</div>
    ${b.items.map(dishHtml).join("")}</article>`).join("")
    :`<div class="empty">Keine Mittagsmenüs im gewählten Umkreis. Umkreis vergrössern oder Filter lockern.</div>`;
}

function setPos(lat,lng,label){
  state.pos={lat,lng};
  if(meMarker)meMarker.remove();
  meMarker=L.circleMarker([lat,lng],{radius:8,color:"#fff",weight:3,fillColor:"#1971c2",fillOpacity:1}).addTo(map).bindTooltip("Du bist hier");
  document.getElementById("locStatus").textContent="Standort: "+label;
  render(true);
}
document.getElementById("locate").onclick=()=>{
  if(!navigator.geolocation){document.getElementById("locStatus").textContent="Standort wird vom Browser nicht unterstützt";return;}
  document.getElementById("locStatus").textContent="Standort wird ermittelt…";
  navigator.geolocation.getCurrentPosition(p=>setPos(p.coords.latitude,p.coords.longitude,"aktueller Standort"),
    ()=>{document.getElementById("locStatus").textContent="Standort nicht freigegeben – zeige Zürich HB";},{enableHighAccuracy:true,timeout:10000});
};
setPos(DEFAULT_POS.lat,DEFAULT_POS.lng,"Zürich HB (Standard)");
