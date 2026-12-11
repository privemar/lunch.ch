// Design-Einstellungen (Bilder, Vorlagen für Karte und Liste).
// Alle Texte aus den Menüdaten werden mit esc() abgesichert, bevor sie ins HTML kommen (Schutz vor XSS).
const CDN="img/";
window.THEME={
  img:{hero:CDN+"hero.jpg",
    cats:{restaurant:CDN+"restaurant.jpg",
      baeckerei:CDN+"baeckerei.jpg",
      konditorei:CDN+"konditorei.jpg",
      metzgerei:CDN+"metzgerei.jpg",
      cafe:CDN+"cafe.jpg"}},
  ringColor:"#b5121b",
  tiles:"https://{s}.basemaps.cartocdn.com/rastertiles/voyager_nolabels/{z}/{x}/{y}{r}.png",
  empty:"Heute ist die Küche hier leider zu. Umkreis vergrössern oder Filter lockern.",
  markerHtml:(b,i)=>`<div class="pin" style="animation-delay:${i*90}ms"><span class="${b.logo?"logo":""}" style="background-image:url('${bizImg(b)}')"></span></div>`,
  popup:b=>`<div class="pop"><b>${esc(b.name)}</b>${b.demo?' <span class="demo">Beispiel</span>':""}<small>${esc(CATS[b.category])}</small>${THEME.status(b)}${THEME.contact(b)}<small class="pop-day">${esc(dayLabel(state.day))}</small>
    ${b.items.map(i=>`<div class="pd"><span>${esc(i.title)}</span><i></i><em>${i.priceChf!=null?"Fr. "+chf(i.priceChf):""}</em></div>`).join("")}
    <button class="week-btn" data-week="${esc(b.id)}">Ganzer Wochenplan ›</button></div>`,
  // Öffnungs-Hinweis (nur für heute): grün = offen, grau = zu
  status:b=>b.status&&b.status.text?`<span class="status ${b.status.open?"is-open":"is-closed"}">${esc(b.status.text)}</span>`:"",
  // Kleines Kärtchen für «Heute in der Nähe» (oben, sofort sichtbar)
  mini:b=>{const it=b.items[0];return `<button class="mini" data-week="${esc(b.id)}">
    <span class="mini-img ${b.logo?"logo":""}" style="background-image:url('${bizImg(b)}')"></span>
    <span class="mini-body"><span class="mini-dish">${esc(it.title)}</span>
      <span class="mini-biz">${esc(b.name)}${b.demo?' <span class="demo">Beispiel</span>':""}</span>
      <span class="mini-meta"><b>${walkMin(b.dist)} Min.</b> zu Fuss${it.priceChf!=null?` · <b class="price">Fr. ${chf(it.priceChf)}</b>`:""}${b.items.length>1?` · +${b.items.length-1} weitere`:""}</span>
      ${THEME.status(b)}</span></button>`;},
  // Adresse, Öffnungszeiten, Telefon: bei allen Betrieben gleich aufgebaut und an derselben Stelle (unter dem Namen)
  contact:b=>`<ul class="contact">
      <li><span class="ci" aria-hidden="true">📍</span><a href="${esc(routeUrl(b))}" target="_blank" rel="noopener noreferrer" title="Route in der Karten-App öffnen">${esc(b.location.address)}${b.location.city?", "+esc([b.location.zip,b.location.city].filter(Boolean).join(" ")):""}</a></li>
      ${b.dist!=null?`<li><span class="ci" aria-hidden="true">🚶</span><span>${walkMin(b.dist)} Min. zu Fuss (${distTxt(b.dist)})</span></li>`:""}
      ${b.openingHours?`<li><span class="ci" aria-hidden="true">🕑</span><span>${esc(b.openingHours)}</span></li>`:""}
      ${b.phone?`<li><span class="ci" aria-hidden="true">📞</span><a href="${esc(telUrl(b.phone))}">${esc(b.phone)}</a></li>`:""}
    </ul>`,
  // Ein Gericht (für Liste und Wochenplan)
  dish:it=>`<div class="dish"><div class="line"><span class="dt">${esc(it.title)}</span><i></i><span class="price">${it.priceChf!=null?"Fr. "+chf(it.priceChf):""}</span></div>
      ${it.description?`<div class="dd">${esc(it.description)}</div>`:""}
      ${it.tags.length?`<div class="tags">${it.tags.map(t=>`<span class="tag t-${esc(t)}">${esc(t)}</span>`).join(" · ")}</div>`:""}</div>`,
  card:(b,i)=>`<article class="card" data-id="${esc(b.id)}" style="animation-delay:${i*80}ms;--tilt:${(i%2?1:-1)*0.6}deg">
    <div class="medal ${b.logo?"logo":""}" style="background-image:url('${bizImg(b)}')"></div>
    <p class="cat-label">${esc(CATS[b.category])}${b.demo?' <span class="demo" title="Erfundener Betrieb zum Ausprobieren">Beispiel</span>':""}</p>
    <h3><button class="name-link" data-week="${esc(b.id)}" title="Ganzen Wochenplan ansehen">${esc(b.name)}</button></h3>
    ${THEME.status(b)}
    ${THEME.contact(b)}
    <div class="orn">~ ❦ ~</div>
    <p class="menu-day">Menü für ${esc(dayLabel(state.day))}</p>
    ${b.items.map(it=>THEME.dish(it)).join("")}
    <button class="week-btn" data-week="${esc(b.id)}">Ganzer Wochenplan ›</button>
    ${b.menuUrl?`<p class="src"><a href="${esc(b.menuUrl)}" target="_blank" rel="noopener noreferrer nofollow">Original-Menü (PDF) ansehen</a></p>`:""}
  </article>`
};
document.querySelector(".photo-img").style.backgroundImage=`url('${THEME.img.hero}')`;
