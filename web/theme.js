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
  markerHtml:(b,i)=>`<div class="pin" style="animation-delay:${i*90}ms"><span style="background-image:url('${catImg(b.category)}')"></span></div>`,
  popup:b=>`<div class="pop"><b>${esc(b.name)}</b>${b.demo?' <span class="demo">Beispiel</span>':""}<small>${esc(CATS[b.category])} · ${distTxt(b.dist)} · ${walkMin(b.dist)} Min. zu Fuss</small>
    ${b.items.map(i=>`<div class="pd"><span>${esc(i.title)}</span><i></i><em>Fr. ${chf(i.priceChf)}</em></div>`).join("")}</div>`,
  card:(b,i)=>`<article class="card" data-id="${esc(b.id)}" style="animation-delay:${i*80}ms;--tilt:${(i%2?1:-1)*0.6}deg">
    <div class="medal" style="background-image:url('${catImg(b.category)}')"></div>
    <p class="cat-label">${esc(CATS[b.category])}${b.demo?' <span class="demo" title="Erfundener Betrieb zum Ausprobieren">Beispiel</span>':""}</p>
    <h3>${esc(b.name)}</h3>
    <p class="meta">${esc(b.location.address)} · ${distTxt(b.dist)} (${walkMin(b.dist)} Min. zu Fuss)<br>${esc(b.openingHours)}${b.phone?` · Tel. ${esc(b.phone)}`:""}</p>
    <div class="orn">~ ❦ ~</div>
    ${b.items.map(it=>`<div class="dish"><div class="line"><span class="dt">${esc(it.title)}</span><i></i><span class="price">Fr. ${chf(it.priceChf)}</span></div>
      ${it.description?`<div class="dd">${esc(it.description)}</div>`:""}
      ${it.tags.length?`<div class="tags">${it.tags.map(t=>`<span class="tag t-${esc(t)}">${esc(t)}</span>`).join(" · ")}</div>`:""}</div>`).join("")}
    ${b.menuUrl?`<p class="src"><a href="${esc(b.menuUrl)}" target="_blank" rel="noopener noreferrer nofollow">Original-Menü (PDF) ansehen</a></p>`:""}
  </article>`
};
document.querySelector(".photo-img").style.backgroundImage=`url('${THEME.img.hero}')`;
