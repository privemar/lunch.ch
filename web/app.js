// Gemeinsame Logik für beide Designvorschläge (Daten, Filter, Karte).
// Jedes Design liefert window.THEME = {img:{hero, cats:{...}}, card(b), markerHtml(b), popup(b), ringColor}
const CATS = {restaurant:"Restaurant", baeckerei:"Bäckerei", konditorei:"Konditorei", metzgerei:"Metzgerei", cafe:"Café", takeaway:"Take-away"};
const ICON = {restaurant:"🍴", baeckerei:"🥖", konditorei:"🍰", metzgerei:"🥩", cafe:"☕", takeaway:"🥡"};
const TAGS = ["vegetarisch","vegan","glutenfrei","fleisch","fisch","suppe","salat"];
const DEFAULT_POS = {lat:47.4115, lng:8.5445}; // Bahnhof Oerlikon (dort sind die echten Betriebe)
const DEFAULT_LABEL = "Bahnhof Oerlikon";
const T = window.THEME;

// --- Sicherheit: Menüdaten stammen aus gescrapten PDFs und gelten als nicht vertrauenswürdig. ---
// esc() wandelt HTML-Sonderzeichen um, damit Text nie als Code ausgeführt wird (Schutz vor XSS).
const esc = v => String(v ?? "").replace(/[&<>"'`=\/]/g, c => "&#" + c.charCodeAt(0) + ";");
// Daten prüfen und auf erwartete Typen/Längen zurechtstutzen; ungültige Einträge fallen weg.
const txt = (v, max = 300) => typeof v === "string" ? v.slice(0, max) : "";
const num = v => typeof v === "number" && Number.isFinite(v) ? v : null;
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;
const SAFE_TAG = /^[a-zäöü-]{1,30}$/;
function cleanData(raw) {
  if (!Array.isArray(raw)) return [];
  return raw.slice(0, 5000).map(b => {
    const lat = num(b?.location?.lat), lng = num(b?.location?.lng);
    if (lat == null || lng == null || Math.abs(lat) > 90 || Math.abs(lng) > 180) return null;
    return {
      id: txt(b.id, 100), name: txt(b.name, 120), category: CATS[b.category] ? b.category : "restaurant",
      // Logo nur aus dem eigenen Ordner img/logos/ (keine fremden Adressen, passt zur CSP)
      logo: /^img\/logos\/[a-z0-9-]{1,80}\.(png|jpg|webp)$/.test(b.logo || "") ? b.logo : "",
      openingHours: txt(b.openingHours, 120), phone: txt(b.phone, 40), demo: b.demo === true,
      // Link zum Original-Menü nur, wenn es eine echte https-Adresse ist (keine javascript:-Links o.ä.)
      menuUrl: /^https:\/\/[^\s"'<>]+$/.test(b?.source?.url || "") ? b.source.url.slice(0, 500) : "",
      location: {lat, lng, address: txt(b.location.address, 160), zip: txt(b.location.zip, 10), city: txt(b.location.city, 60)},
      menus: (Array.isArray(b.menus) ? b.menus : []).filter(m => ISO_DAY.test(m?.date)).slice(0, 31).map(m => ({
        date: m.date,
        items: (Array.isArray(m.items) ? m.items : []).slice(0, 50).map(i => ({
          title: txt(i?.title, 200), description: txt(i?.description, 500), priceChf: num(i?.priceChf),
          tags: (Array.isArray(i?.tags) ? i.tags : []).filter(t => typeof t === "string" && SAFE_TAG.test(t)).slice(0, 10)
        })).filter(i => i.title)
      }))
    };
  }).filter(Boolean);
}
const data = cleanData(window.LUNCH_DATA);
const state = {pos:DEFAULT_POS, radius:3, day:null, cats:new Set(), tags:new Set(), view:"map", openNow:false, maxPrice:null, sort:"near"};
const $ = s => document.querySelector(s);
const chf = p => typeof p==="number" ? p.toFixed(2) : "";
const distTxt = d => d<1 ? Math.round(d*1000)+" m" : d.toFixed(1)+" km";
const walkMin = d => Math.max(1, Math.round(d*1000/80)); // ~80 m pro Minute
// Adresse öffnet die Route in der Karten-App (Apple-Geräte: Apple Karten, sonst Google Maps)
const isApple=/iPhone|iPad|iPod|Macintosh/.test(navigator.userAgent);
const routeUrl=b=>isApple?`https://maps.apple.com/?daddr=${b.location.lat},${b.location.lng}&dirflg=w`
  :`https://www.google.com/maps/dir/?api=1&destination=${b.location.lat},${b.location.lng}&travelmode=walking`;
// Telefonnummer als tel:-Link (nur Ziffern und +)
const telUrl=p=>"tel:"+String(p).replace(/[^\d+]/g,"");
const catImg = c => T.img.cats[c] || T.img.cats.restaurant;
const bizImg = b => b.logo || catImg(b.category);   // Logo des Betriebs, sonst Kategorie-Bild

function km(a,b){const R=6371,r=x=>x*Math.PI/180,dLa=r(b.lat-a.lat),dLo=r(b.lng-a.lng);
  const h=Math.sin(dLa/2)**2+Math.cos(r(a.lat))*Math.cos(r(b.lat))*Math.sin(dLo/2)**2;return 2*R*Math.asin(Math.sqrt(h));}


// --- Öffnungszeiten: Text wie «Mo–Fr 11:30–14:00, 18:00–22:00; Sa 07:00–16:00» in Zeiten pro Wochentag umwandeln ---
// Was sich nicht sicher lesen lässt, gilt als «unbekannt» (dann wird nichts behauptet und nichts weggefiltert).
const WD=["so","mo","di","mi","do","fr","sa"];
const hm=t=>{const [h,m]=t.split(/[:.]/).map(Number);return h*60+(m||0);};
function parseHours(text){
  if(!text)return null;
  const clean=text.toLowerCase().replace(/\([^)]*\)/g," ").replace(/[–—]/g,"-").replace(/\s+/g," ");
  const week={};let found=false;
  for(const group of clean.split(";")){
    let days=null;
    for(const part of group.split(",")){
      const ds=[];
      if(/täglich|jeden tag/.test(part))ds.push(0,1,2,3,4,5,6);
      for(const m of part.matchAll(/\b(mo|di|mi|do|fr|sa|so)\b(?:\s*-\s*\b(mo|di|mi|do|fr|sa|so)\b)?/g)){
        let a=WD.indexOf(m[1]);const b=m[2]?WD.indexOf(m[2]):a;
        for(let i=0;i<7;i++){ds.push(a);if(a===b)break;a=(a+1)%7;}
      }
      if(ds.length)days=ds;
      if(!days)continue; // Zeit ohne Tag am Anfang einer Gruppe (z.B. «Menüs ab 11:00»): nicht raten
      const times=[...part.matchAll(/(\d{1,2}[:.]\d{2})\s*-\s*(\d{1,2}[:.]\d{2})/g)].map(m=>[hm(m[1]),hm(m[2])]);
      const ab=!times.length&&part.match(/ab (\d{1,2}[:.]\d{2})/);
      if(ab)times.push([hm(ab[1]),null]); // «ab 06:00»: Ende unbekannt
      for(const d of days)for(const t of times){(week[d]??=[]).push(t);found=true;}
    }
  }
  return found?week:null;
}
// Schweizer Zeit jetzt: Wochentag (0=So) und Minuten seit Mitternacht
function zurichNow(){
  const p=Object.fromEntries(new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/Zurich",weekday:"short",hour:"2-digit",minute:"2-digit",hourCycle:"h23"})
    .formatToParts(new Date()).map(x=>[x.type,x.value]));
  return {wd:["Sun","Mon","Tue","Wed","Thu","Fri","Sat"].indexOf(p.weekday),min:+p.hour*60+ +p.minute};
}
const clock=m=>String(Math.floor(m/60)).padStart(2,"0")+":"+String(m%60).padStart(2,"0");
// Ergebnis: {open:true|false|null, text:"Jetzt offen · bis 14:00" | "Öffnet um 11:30" | "Heute geschlossen" | ""}
function openStatus(b){
  if(b._hours===undefined)b._hours=parseHours(b.openingHours);
  if(!b._hours)return {open:null,text:""};
  const {wd,min}=zurichNow(),slots=(b._hours[wd]||[]).slice().sort((x,y)=>x[0]-y[0]);
  for(const [a,e] of slots){
    if(min>=a&&(e==null||min<e))return {open:true,text:e==null?"Jetzt offen":"Jetzt offen · bis "+clock(e)};
  }
  const next=slots.find(([a])=>a>min);
  if(next)return {open:false,text:"Öffnet heute um "+clock(next[0])};
  return {open:false,text:slots.length?"Heute schon geschlossen":"Heute geschlossen"};
}

// Tage als Pillen
const todayIso=new Date().toLocaleDateString("sv-SE",{timeZone:"Europe/Zurich"}); // JJJJ-MM-TT, Schweizer Zeit
const allDays=[...new Set(data.flatMap(b=>b.menus.map(m=>m.date)))].sort();
const days=allDays.some(d=>d>=todayIso)?allDays.filter(d=>d>=todayIso):allDays; // vergangene Tage ausblenden
state.day = days.includes(todayIso) ? todayIso : days[0];
// "Montag, 7. Dezember" – zeigt auf jeder Karte, für welchen Tag das Menü gilt
const dayLabel=d=>{const dt=new Date(d+"T12:00");
  return (d===todayIso?"Heute, ":"")+dt.toLocaleDateString("de-CH",{weekday:"long",day:"numeric",month:"long"});};
function renderDays(){
  $("#days").innerHTML='<span class="days-label">Tag wählen:</span>'+days.map(d=>{const dt=new Date(d+"T12:00");
    return `<button class="day ${d===state.day?"on":""}" data-d="${esc(d)}"><small>${d===todayIso?"Heute":dt.toLocaleDateString("de-CH",{weekday:"short"})}</small><b>${dt.getDate()}.${dt.getMonth()+1}.</b></button>`}).join("");
}
$("#days").onclick=e=>{const b=e.target.closest(".day");if(!b)return;state.day=b.dataset.d;renderDays();syncQuick();render();};
renderDays();

const radiusTxt=r=>r>=10?"alle":r+" km (~"+walkMin(r)+" Min.)";
$("#radius").oninput=e=>{state.radius=+e.target.value;$("#radiusVal").textContent=radiusTxt(state.radius);render(true);};
$("#radiusVal").textContent=radiusTxt(state.radius);

// Kategorien als Bildkacheln
$("#cats").innerHTML=Object.keys(CATS).filter(c=>data.some(b=>b.category===c)).map(c=>
  `<button class="cat" data-k="${c}"><span class="cat-img" style="background-image:url('${catImg(c)}')"></span><span>${CATS[c]}</span></button>`).join("");
$("#cats").onclick=e=>{const b=e.target.closest(".cat");if(!b)return;const k=b.dataset.k;
  state.cats.has(k)?state.cats.delete(k):state.cats.add(k);b.classList.toggle("on");render();};
// Schnellfilter: jetzt offen, Preis, Sortierung
$("#quickf").onclick=e=>{const b=e.target.closest("button");if(!b)return;
  if(b.dataset.f==="open")state.openNow=!state.openNow;
  if(b.dataset.price){const p=+b.dataset.price;state.maxPrice=state.maxPrice===p?null:p;}
  syncQuick();render();};
$("#sort").onchange=e=>{state.sort=e.target.value;render();};
function syncQuick(){
  const isToday=state.day===todayIso;
  const ob=$('#quickf [data-f="open"]');ob.disabled=!isToday;ob.title=isToday?"":"Nur für heute verfügbar";
  ob.classList.toggle("on",state.openNow&&isToday);ob.setAttribute("aria-pressed",state.openNow&&isToday);
  document.querySelectorAll("#quickf [data-price]").forEach(x=>{const on=state.maxPrice===+x.dataset.price;x.classList.toggle("on",on);x.setAttribute("aria-pressed",on);});
}
$("#tags").innerHTML=TAGS.map(k=>`<button class="chip" data-k="${k}">${k[0].toUpperCase()+k.slice(1)}</button>`).join("");
$("#tags").onclick=e=>{const k=e.target.dataset.k;if(!k)return;state.tags.has(k)?state.tags.delete(k):state.tags.add(k);e.target.classList.toggle("on");render();};

document.querySelectorAll(".tab").forEach(t=>t.onclick=()=>{
  document.querySelectorAll(".tab").forEach(x=>x.classList.toggle("active",x===t));
  state.view=t.dataset.view;$("#main").className="view-"+state.view;
  if(state.view==="map")setTimeout(()=>map.invalidateSize(),0);
});

// Karte
const map=L.map("map",{zoomControl:false,scrollWheelZoom:false}).setView([state.pos.lat,state.pos.lng],14);
L.control.zoom({position:"bottomright"}).addTo(map);
L.tileLayer(T.tiles||"https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png",
  {maxZoom:19,attribution:"© OpenStreetMap-Mitwirkende © CARTO"}).addTo(map);
const markers=L.layerGroup().addTo(map);
const markerById={};
let meMarker=null,ring=null;

function visible(){
  const isToday=state.day===todayIso;
  const cheapest=b=>Math.min(...b.items.map(i=>i.priceChf??Infinity));
  return data.map(b=>{
    const dist=km(state.pos,b.location);
    const menu=b.menus.find(m=>m.date===state.day);
    let items=menu?menu.items:[];
    if(state.tags.size)items=items.filter(i=>[...state.tags].every(t=>i.tags.includes(t)||(t==="vegetarisch"&&i.tags.includes("vegan"))));
    if(state.maxPrice)items=items.filter(i=>i.priceChf!=null&&i.priceChf<=state.maxPrice);
    const status=isToday?openStatus(b):{open:null,text:""};
    return {...b,dist,items,status};
  }).filter(b=>(state.radius>=10||b.dist<=state.radius) && (!state.cats.size||state.cats.has(b.category)) && b.items.length
      && (!(state.openNow&&isToday)||b.status.open===true))
    .sort((a,b)=>state.sort==="price"?(cheapest(a)-cheapest(b))||(a.dist-b.dist):a.dist-b.dist);
}

// «Heute in der Nähe»: ein Gericht pro Betrieb, offene zuerst, echte vor Beispielen, dann die nächsten – sofort sichtbar, ohne Scrollen
function renderToday(){
  const el=$("#todayList");if(!el)return;
  const isToday=state.day===todayIso;
  $("#todayTitle").textContent=isToday?"Heute in der Nähe":"Am "+dayLabel(state.day);
  const rank=b=>b.status.open===true?0:b.status.open===null?1:2;
  const list=visible().sort((a,b)=>rank(a)-rank(b)||(a.demo-b.demo)||a.dist-b.dist).slice(0,6); // echte Betriebe vor Beispielen
  el.innerHTML=list.length?list.map(b=>T.mini(b)).join("")
    :`<p class="today-empty">Gerade nichts in der Nähe. <a href="#finder">Umkreis vergrössern</a></p>`;
}

function countUp(el,to){const from=+el.textContent||0,t0=performance.now();
  const step=t=>{const p=Math.min(1,(t-t0)/500);el.textContent=Math.round(from+(to-from)*(1-(1-p)**3));if(p<1)requestAnimationFrame(step);};requestAnimationFrame(step);}

function render(fit){
  const list=visible();
  markers.clearLayers();
  list.forEach((b,i)=>{
    const icon=L.divIcon({className:"pin-wrap",html:T.markerHtml(b,i),iconSize:[48,56],iconAnchor:[24,52],popupAnchor:[0,-48]});
    markerById[b.id]=L.marker([b.location.lat,b.location.lng],{icon}).addTo(markers).bindPopup(T.popup(b),{maxWidth:300});
  });
  if(ring)ring.remove();
  if(state.radius<10){
    ring=L.circle([state.pos.lat,state.pos.lng],{radius:state.radius*1000,color:T.ringColor,weight:2,dashArray:"6 8",fillColor:T.ringColor,fillOpacity:.06}).addTo(map);
    if(fit)map.flyToBounds(ring.getBounds(),{duration:.8});
  }
  renderToday();
  const dishes=list.reduce((n,b)=>n+b.items.length,0);
  countUp($("#count"),dishes);countUp($("#countBiz"),list.length);
  $("#list").innerHTML=list.length?list.map((b,i)=>T.card(b,i)).join("")
    :`<div class="empty">${T.empty||"Keine Mittagsmenüs im gewählten Umkreis. Umkreis vergrössern oder Filter lockern."}</div>`;
}
// Klick auf Karte in Liste -> Marker zeigen
$("#list").addEventListener("click",e=>{const c=e.target.closest("[data-id]");if(!c||e.target.closest("a,[data-week]"))return;
  const m=markerById[c.dataset.id];if(!m)return;
  if(state.view!=="map"&&innerWidth<1000)document.querySelector('.tab[data-view="map"]').click();
  map.flyTo(m.getLatLng(),16,{duration:.7});setTimeout(()=>m.openPopup(),700);});

function setPos(lat,lng,label){
  state.pos={lat,lng};
  if(meMarker)meMarker.remove();
  meMarker=L.marker([lat,lng],{icon:L.divIcon({className:"",html:'<div class="me"><span></span></div>',iconSize:[22,22],iconAnchor:[11,11]})}).addTo(map).bindTooltip("Du bist hier");
  $("#locStatus").textContent=label;
  render(true);
}
$("#locate").onclick=()=>{
  if(!navigator.geolocation){$("#locStatus").textContent="Standort wird vom Browser nicht unterstützt";return;}
  $("#locStatus").textContent="Standort wird ermittelt …";$("#locate").classList.add("busy");
  navigator.geolocation.getCurrentPosition(p=>{$("#locate").classList.remove("busy");setPos(p.coords.latitude,p.coords.longitude,"Dein Standort");
      document.getElementById(innerWidth<820?"today":"finder").scrollIntoView({behavior:"smooth"});},
    ()=>{$("#locate").classList.remove("busy");$("#locStatus").textContent="Standort nicht freigegeben – zeige "+DEFAULT_LABEL;},{enableHighAccuracy:true,timeout:10000});
};
syncQuick();
setPos(DEFAULT_POS.lat,DEFAULT_POS.lng,DEFAULT_LABEL);

// --- Wochenplan: Klick auf den Namen oder «Ganzer Wochenplan» zeigt alle Tage eines Betriebs ---
const weekDlg=$("#week");
function openWeek(id){
  const b=data.find(x=>x.id===id);if(!b)return;
  const menus=[...b.menus].sort((x,y)=>x.date<y.date?-1:1);
  $("#weekBody").innerHTML=`<div class="medal ${b.logo?"logo":""}" style="background-image:url('${bizImg(b)}')"></div>
    <p class="cat-label">${esc(CATS[b.category])}${b.demo?' <span class="demo">Beispiel</span>':""}</p>
    <h3 id="weekTitle">${esc(b.name)}</h3>
    ${T.contact(b)}
    <h4 class="week-h">Wochenplan</h4>
    ${menus.length?menus.map(m=>`<section class="wday ${m.date===todayIso?"today":""} ${m.date<todayIso?"past":""}">
      <h5>${esc(dayLabel(m.date))}</h5>${m.items.map(it=>T.dish(it)).join("")}</section>`).join("")
      :'<p class="meta">Für diese Woche ist noch kein Menü da.</p>'}
    ${b.menuUrl?`<p class="src"><a href="${esc(b.menuUrl)}" target="_blank" rel="noopener noreferrer nofollow">Original-Menü (PDF) ansehen</a></p>`:""}`;
  weekDlg.showModal();
  weekDlg.scrollTop=0;
}
document.addEventListener("click",e=>{const w=e.target.closest("[data-week]");if(!w)return;e.preventDefault();e.stopPropagation();openWeek(w.dataset.week);},true);
weekDlg.querySelector(".week-close").onclick=()=>weekDlg.close();
weekDlg.addEventListener("click",e=>{if(e.target===weekDlg)weekDlg.close();}); // Klick neben das Fenster schliesst es
