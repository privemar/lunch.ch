// Gemeinsame Logik für beide Designvorschläge (Daten, Filter, Karte).
// Jedes Design liefert window.THEME = {img:{hero, cats:{...}}, card(b), markerHtml(b), popup(b), ringColor}
const CATS = {restaurant:"Restaurant", baeckerei:"Bäckerei", konditorei:"Konditorei", metzgerei:"Metzgerei", cafe:"Café", takeaway:"Take-away"};
const ICON = {restaurant:"🍴", baeckerei:"🥖", konditorei:"🍰", metzgerei:"🥩", cafe:"☕", takeaway:"🥡"};
const TAGS = ["vegetarisch","vegan","glutenfrei","fleisch","fisch","suppe","salat"];
const DEFAULT_POS = {lat:47.3779, lng:8.5403}; // Zürich HB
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
      menuUrl: /^https:\/\/[^\s"'<>]+$/.test(b?.source?.url || "") && b?.source?.type !== "link" ? b.source.url.slice(0, 500) : "",
      // Betriebe, deren Menü noch nicht ausgelesen wird: Link auf ihre Menü-Seite + Tage mit Mittagsmenü (1 = Montag)
      menuLink: /^https:\/\/[^\s"'<>]+$/.test(b.menuLink || "") ? b.menuLink.slice(0, 500) : "",
      lunchDays: (Array.isArray(b.lunchDays) ? b.lunchDays : []).filter(d => Number.isInteger(d) && d >= 1 && d <= 7),
      lunchInfo: txt(b.lunchInfo, 160),
      location: {lat, lng, address: txt(b.location.address, 160)},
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
const state = {pos:DEFAULT_POS, radius:2, day:null, cats:new Set(), tags:new Set(), view:"map"};
const $ = s => document.querySelector(s);
const chf = p => typeof p==="number" ? p.toFixed(2) : "";
const distTxt = d => d<1 ? Math.round(d*1000)+" m" : d.toFixed(1)+" km";
const walkMin = d => Math.max(1, Math.round(d*1000/80)); // ~80 m pro Minute
const catImg = c => T.img.cats[c] || T.img.cats.restaurant;
const bizImg = b => b.logo || catImg(b.category);   // Logo des Betriebs, sonst Kategorie-Bild

function km(a,b){const R=6371,r=x=>x*Math.PI/180,dLa=r(b.lat-a.lat),dLo=r(b.lng-a.lng);
  const h=Math.sin(dLa/2)**2+Math.cos(r(a.lat))*Math.cos(r(b.lat))*Math.sin(dLo/2)**2;return 2*R*Math.asin(Math.sqrt(h));}

const isoWeekday=d=>{const w=new Date(d+"T12:00").getDay();return w===0?7:w;}; // 1 = Montag … 7 = Sonntag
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
$("#days").onclick=e=>{const b=e.target.closest(".day");if(!b)return;state.day=b.dataset.d;renderDays();render();};
renderDays();

$("#radius").oninput=e=>{state.radius=+e.target.value;$("#radiusVal").textContent=state.radius>=10?"alle":state.radius+" km";render(true);};

// Kategorien als Bildkacheln
$("#cats").innerHTML=Object.keys(CATS).filter(c=>data.some(b=>b.category===c)).map(c=>
  `<button class="cat" data-k="${c}"><span class="cat-img" style="background-image:url('${catImg(c)}')"></span><span>${CATS[c]}</span></button>`).join("");
$("#cats").onclick=e=>{const b=e.target.closest(".cat");if(!b)return;const k=b.dataset.k;
  state.cats.has(k)?state.cats.delete(k):state.cats.add(k);b.classList.toggle("on");render();};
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
  return data.map(b=>{
    const dist=km(state.pos,b.location);
    const menu=b.menus.find(m=>m.date===state.day);
    let items=menu?menu.items:[];
    // Nur Link aufs Menü: an seinen Menü-Tagen zeigen (nicht bei Gericht-Filtern wie «vegan», die wir nicht prüfen können)
    const linkOnly=!b.menus.length&&!!b.menuLink&&!state.tags.size&&b.lunchDays.includes(isoWeekday(state.day));
    if(state.tags.size)items=items.filter(i=>[...state.tags].every(t=>i.tags.includes(t)||(t==="vegetarisch"&&i.tags.includes("vegan"))));
    return {...b,dist,items,linkOnly};
  }).filter(b=>(state.radius>=10||b.dist<=state.radius) && (!state.cats.size||state.cats.has(b.category)) && (b.items.length||b.linkOnly))
    .sort((a,b)=>a.dist-b.dist);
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
      document.getElementById("finder").scrollIntoView({behavior:"smooth"});},
    ()=>{$("#locate").classList.remove("busy");$("#locStatus").textContent="Standort nicht freigegeben – zeige Zürich HB";},{enableHighAccuracy:true,timeout:10000});
};
setPos(DEFAULT_POS.lat,DEFAULT_POS.lng,"Zürich HB");

// --- Wochenplan: Klick auf den Namen oder «Ganzer Wochenplan» zeigt alle Tage eines Betriebs ---
const weekDlg=$("#week");
function openWeek(id){
  const b=data.find(x=>x.id===id);if(!b)return;
  const menus=[...b.menus].sort((x,y)=>x.date<y.date?-1:1);
  $("#weekBody").innerHTML=`<div class="medal ${b.logo?"logo":""}" style="background-image:url('${bizImg(b)}')"></div>
    <p class="cat-label">${esc(CATS[b.category])}${b.demo?' <span class="demo">Beispiel</span>':""}</p>
    <h3 id="weekTitle">${esc(b.name)}</h3>
    <p class="meta">${esc(b.location.address)}${b.openingHours?" · "+esc(b.openingHours):""}${b.phone?" · Tel. "+esc(b.phone):""}</p>
    <h4 class="week-h">Wochenplan</h4>
    ${menus.length?menus.map(m=>`<section class="wday ${m.date===todayIso?"today":""} ${m.date<todayIso?"past":""}">
      <h5>${esc(dayLabel(m.date))}</h5>${m.items.map(it=>T.dish(it)).join("")}</section>`).join("")
      :b.menuLink?`<p class="meta">${b.lunchInfo?esc(b.lunchInfo)+". ":""}Das aktuelle Menü steht auf der Webseite des Betriebs.</p>
        <a class="menu-link" href="${esc(b.menuLink)}" target="_blank" rel="noopener noreferrer nofollow">Aktuelles Mittagsmenü ansehen ›</a>`
      :'<p class="meta">Für diese Woche ist noch kein Menü da.</p>'}
    ${b.menuUrl?`<p class="src"><a href="${esc(b.menuUrl)}" target="_blank" rel="noopener noreferrer nofollow">Original-Menü (PDF) ansehen</a></p>`:""}`;
  weekDlg.showModal();
  weekDlg.scrollTop=0;
}
document.addEventListener("click",e=>{const w=e.target.closest("[data-week]");if(!w)return;e.preventDefault();e.stopPropagation();openWeek(w.dataset.week);},true);
weekDlg.querySelector(".week-close").onclick=()=>weekDlg.close();
weekDlg.addEventListener("click",e=>{if(e.target===weekDlg)weekDlg.close();}); // Klick neben das Fenster schliesst es
