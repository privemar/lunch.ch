// Design-Einstellungen (Bilder, Vorlagen für Karte und Liste).
// Alle Texte aus den Menüdaten werden mit esc() abgesichert, bevor sie ins HTML kommen (Schutz vor XSS).
const CDN="img/";
window.THEME={
  img:{hero:CDN+"hf_20261126_061508_60cdfb5e-d4b4-4d57-a7ed-fed700d24efb.png",
    cats:{restaurant:CDN+"hf_20261126_061507_9c0b1e5d-13a5-488b-a078-4ede4e22a809.png",
      baeckerei:CDN+"hf_20261126_061510_2d7d72a6-5ed2-44d5-91f9-2960a205ed38.png",
      konditorei:CDN+"hf_20261126_061507_45d20aa6-59e9-4d2b-af2d-5dfd227383ab.png",
      metzgerei:CDN+"hf_20261126_061507_c7694217-e8dc-40d3-a13b-999204211645.png",
      cafe:CDN+"hf_20261126_061508_a5b52b3f-4202-4add-a42b-266914297754.png"}},
  ringColor:"#b5121b",
  tiles:"https://{s}.basemaps.cartocdn.com/rastertiles/voyager_nolabels/{z}/{x}/{y}{r}.png",
  empty:"Heute ist die Küche hier leider zu. Umkreis vergrössern oder Filter lockern.",
  markerHtml:(b,i)=>`<div class="pin" style="animation-delay:${i*90}ms"><span class="${b.logo?"logo":""}" style="background-image:url('${bizImg(b)}')"></span></div>`,
  popup:b=>`<div class="pop"><b>${esc(b.name)}</b>${b.demo?' <span class="demo">Beispiel</span>':""}<small>${esc(CATS[b.category])} · ${distTxt(b.dist)} · ${walkMin(b.dist)} Min. zu Fuss</small><small class="pop-day">${esc(dayLabel(state.day))}</small>
    ${b.items.map(i=>`<div class="pd"><span>${esc(i.title)}</span><i></i><em>Fr. ${chf(i.priceChf)}</em></div>`).join("")}
    <button class="week-btn" data-week="${esc(b.id)}">Ganzer Wochenplan ›</button></div>`,
  // Ein Gericht (für Liste und Wochenplan)
  dish:it=>`<div class="dish"><div class="line"><span class="dt">${esc(it.title)}</span><i></i><span class="price">Fr. ${chf(it.priceChf)}</span></div>
      ${it.description?`<div class="dd">${esc(it.description)}</div>`:""}
      ${it.tags.length?`<div class="tags">${it.tags.map(t=>`<span class="tag t-${esc(t)}">${esc(t)}</span>`).join(" · ")}</div>`:""}</div>`,
  card:(b,i)=>`<article class="card" data-id="${esc(b.id)}" style="animation-delay:${i*80}ms;--tilt:${(i%2?1:-1)*0.6}deg">
    <div class="medal ${b.logo?"logo":""}" style="background-image:url('${bizImg(b)}')"></div>
    <p class="cat-label">${esc(CATS[b.category])}${b.demo?' <span class="demo" title="Erfundener Betrieb zum Ausprobieren">Beispiel</span>':""}</p>
    <h3><button class="name-link" data-week="${esc(b.id)}" title="Ganzen Wochenplan ansehen">${esc(b.name)}</button></h3>
    <p class="meta">${esc(b.location.address)} · ${distTxt(b.dist)} (${walkMin(b.dist)} Min. zu Fuss)<br>${esc(b.openingHours)}${b.phone?` · Tel. ${esc(b.phone)}`:""}</p>
    <div class="orn">~ ❦ ~</div>
    <p class="menu-day">Menü für ${esc(dayLabel(state.day))}</p>
    ${b.items.map(it=>THEME.dish(it)).join("")}
    <button class="week-btn" data-week="${esc(b.id)}">Ganzer Wochenplan ›</button>
    ${b.menuUrl?`<p class="src"><a href="${esc(b.menuUrl)}" target="_blank" rel="noopener noreferrer nofollow">Original-Menü (PDF) ansehen</a></p>`:""}
  </article>`
};
document.querySelector(".photo-img").style.backgroundImage=`url('${THEME.img.hero}')`;
