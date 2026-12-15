// ---------- utilidades comuns (desenho e animação) ----------
function E(tag, at, pai, txt) {
  const e = document.createElementNS(NS, tag);
  for (const k in at) e.setAttribute(k, at[k]);
  if (pai) pai.appendChild(e);
  if (txt != null) e.textContent = txt;
  return e;
}
const $ = id => document.getElementById(id);
function comp(id, info, pai) { return E('g', { id: 'c-' + id, class: 'comp', 'data-info': info || id, style: 'opacity:0' }, pai || svg); }
function grupo(id, pai) { return E('g', { id, style: 'opacity:0' }, pai || svg); }
function T(pai, x, y, s, k, cls, extra) { return E('text', Object.assign({ x, y, 'font-size': lay.fs * k, class: cls || 's' }, extra || {}), pai, s); }
function rota() { return [[0, 0], [0, 0]]; }
async function voar(c, rotulo, tipo, p, ms) {
  if (c.inst || REDUZ) return;
  const fs = lay.fs;
  const g = E('g', { class: 'pk ' + tipo }, $('pacotes'));
  const w = fs * 0.6 * Math.max(2, rotulo.length) + fs * 0.9, h = fs * 1.4;
  E('rect', { x: -w / 2, y: -h / 2, width: w, height: h, rx: h / 2 }, g);
  E('text', { x: 0, y: fs * 0.29, 'text-anchor': 'middle', 'font-size': fs * 0.78 }, g, rotulo);
  const acc = [0];
  for (let i = 1; i < p.length; i++) acc.push(acc[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
  const tot = acc[acc.length - 1] || 1;
  const kf = p.map((q, i) => ({ transform: `translate(${q[0]}px,${q[1]}px)`, opacity: (i === 0 || i === p.length - 1) ? 0.2 : 1, offset: acc[i] / tot }));
  await g.animate(kf, { duration: ms || Math.max(1000, tot / lay.W * 2300), easing: 'ease-in-out', fill: 'forwards' }).finished.catch(() => {});
  g.remove(); c.ok();
}
async function apaga(c, ...ids) {
  const els = ids.map(i => $('c-' + i) || $(i));
  if (c.inst || REDUZ) { els.forEach(e => { e.getAnimations().forEach(a => a.cancel()); e.style.opacity = 0; }); return; }
  await Promise.all(els.map(e => e.animate([{ opacity: getComputedStyle(e).opacity }, { opacity: 0 }], { duration: 420, fill: 'forwards' })
    .finished.then(() => { e.style.opacity = 0; })));
  c.ok();
}
function marca(id, cls, on = true) { const e = $('c-' + id) || $(id); if (e) e.classList.toggle(cls, on); }
async function pulsa(c, ids, ms = 180) {
  if (c.inst || REDUZ) return;
  for (const id of ids) {
    const e = $('c-' + id) || $(id);
    e.animate([{ transform: 'scale(1)' }, { transform: 'scale(1.05)' }, { transform: 'scale(1)' }], { duration: 500 });
    await c.espera(ms);
  }
}
function escolheLay() { lay = (innerWidth / Math.max(1, innerHeight) < 0.85) ? LAY.ret : LAY.pais; svg.setAttribute('viewBox', `0 0 ${lay.W} ${lay.H}`); svg.innerHTML = ''; return lay; }
