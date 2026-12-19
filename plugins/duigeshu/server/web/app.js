import * as pdfjs from './vendor/pdf.min.mjs';
import { getStroke } from './vendor/perfect-freehand.mjs';
import { COPY } from './copy.js';

pdfjs.GlobalWorkerOptions.workerSrc = new URL('./vendor/pdf.worker.min.mjs', import.meta.url).href;
const $ = s => document.querySelector(s);
const SVG = 'http://www.w3.org/2000/svg';
let docId = 0, scanned = false, pending = null, version = -1, last = { circles: [], cards: [] };

// ---------- 文案 ----------
$('#empty h1').textContent = COPY.title;
$('#empty p').textContent = COPY.intro;
$('#empty .pick span').textContent = COPY.pick;
$('#sample').append(COPY.sample[0], Object.assign(document.createElement('b'), { textContent: COPY.sample[1], className: 'ringed' }), COPY.sample[2]);
$('#none').textContent = COPY.none;
$('#other span').textContent = COPY.other;
$('#typed label').textContent = COPY.typeLabel;
$('#typed button').textContent = COPY.typeOk;
$('#cancel').textContent = COPY.cancel;
$('footer').textContent = COPY.privacy;
const hint = (t = '') => { $('#hint').textContent = t; $('#hint').classList.toggle('busy', t === COPY.waiting || t === COPY.working || t === COPY.reading); };

async function post(path, body) {
  const r = await fetch('api/' + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error);
  return j;
}

// ---------- 打开文件 ----------
async function send(file) {
  if (!file) return;
  const name = file.name && /\.\w+$/.test(file.name) ? file.name : '截图.' + (file.type.split('/')[1] || 'png').replace('jpeg', 'jpg');
  const data = await new Promise((ok, no) => {
    const r = new FileReader();
    r.onload = () => ok(String(r.result).split(',')[1]); r.onerror = no; r.readAsDataURL(file);
  });
  try { await post('doc', { name, data }); tick(); } catch (e) { hint(e.message); }
}
$('#file').onchange = e => send(e.target.files[0]);
$('#other').onclick = () => $('#file').click();
addEventListener('paste', e => { if (e.target.id !== 'words') send([...e.clipboardData.files][0]); });
const drop = $('#drop');
addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('over'); });
addEventListener('dragleave', e => { if (!e.relatedTarget) drop.classList.remove('over'); });
addEventListener('drop', e => { e.preventDefault(); drop.classList.remove('over'); const f = e.dataTransfer.files[0]; if (/\.csv$/i.test(f?.name)) { toggle(true); mine(f); } else send(f); });

function layer(box, ratio) {
  const s = document.createElementNS(SVG, 'svg');
  box.ratio = ratio; s.setAttribute('viewBox', `0 0 1000 ${1000 * ratio}`);
  box.append(s);
}

async function load(doc) {
  $('#empty').hidden = true; $('#sheet').hidden = false; $('#other').hidden = false;
  $('#name').textContent = doc.name; hint(COPY.reading); scanned = false; closeTyped();
  const pages = $('#pages'); pages.replaceChildren();
  const src = 'api/doc?v=' + version;
  if (doc.type !== '.pdf') {
    scanned = true;
    const box = document.createElement('div'); box.className = 'page'; box.dataset.page = 1;
    const img = new Image(); img.src = src; img.alt = doc.name; await img.decode();
    box.append(img); layer(box, img.naturalHeight / img.naturalWidth); pages.append(box); pen(box);
    await post('text', { doc: doc.id, pages: [''] });
    return hint(COPY.circle);
  }
  const pdf = await pdfjs.getDocument({ data: await (await fetch(src)).arrayBuffer(), isEvalSupported: false }).promise;
  const texts = [], width = pages.clientWidth;
  const seen = new IntersectionObserver(list => list.forEach(e => {
    if (e.isIntersecting) { seen.unobserve(e.target); e.target.draw(); }
  }), { root: drop, rootMargin: '800px' });
  for (let n = 1; n <= pdf.numPages; n++) {
    const page = await pdf.getPage(n), base = page.getViewport({ scale: 1 });
    const view = page.getViewport({ scale: width / base.width }), content = await page.getTextContent();
    texts.push(content.items.map(i => (i.str ?? '') + (i.hasEOL ? '\n' : '')).join(''));
    const box = document.createElement('div'); box.className = 'page'; box.dataset.page = n;
    box.style.aspectRatio = `${view.width} / ${view.height}`;
    box.draw = async () => {
      const c = document.createElement('canvas'), k = Math.min(2.5, devicePixelRatio || 1) * 1.25;
      c.width = view.width * k; c.height = view.height * k;
      box.prepend(c);
      await page.render({ canvasContext: c.getContext('2d'), viewport: view, transform: [k, 0, 0, k, 0, 0] }).promise;
      const t = document.createElement('div'); t.className = 'textLayer';
      t.style.setProperty('--scale-factor', box.clientWidth / base.width); box.append(t);
      box.base = base.width;
      await new pdfjs.TextLayer({ textContentSource: content, container: t, viewport: view }).render();
      box.ready = true;
    };
    layer(box, view.height / view.width); pages.append(box); pen(box); seen.observe(box);
  }
  scanned = texts.join('').replace(/\s/g, '').length < 40;
  await post('text', { doc: doc.id, pages: texts });
  hint(COPY.circle);
}

// ---------- 红笔 ----------
// 笔画的粗细由 perfect-freehand 按快慢算，像真的笔
function stroke(points, size) {
  const o = getStroke(points, { size, thinning: .55, smoothing: .6, streamline: .4, start: { taper: size * 2 }, end: { taper: size * 4 } });
  return o.length ? o.map(([x, y], i) => { const n = o[(i + 1) % o.length]; return (i ? '' : `M${x.toFixed(1)} ${y.toFixed(1)}`) + `Q${x.toFixed(1)} ${y.toFixed(1)} ${((x + n[0]) / 2).toFixed(1)} ${((y + n[1]) / 2).toFixed(1)}`; }).join('') + 'Z' : '';
}
const line = (p, ratio) => stroke(p.map(([x, y]) => [x * 1000, y * 1000 * ratio]), 6.5);
// 标志和示例上的圈：一笔画出来的椭圆，头尾错开一点
const ring = (w, h, size) => stroke(Array.from({ length: 44 }, (_, i) => { const a = -2.5 + i / 43 * 6.75, k = 1 + i / 43 * .07; return [w / 2 + Math.cos(a) * w * .44 * k, h / 2 + Math.sin(a) * h * .42 * k]; }), size);
const inked = (svg, w, h, size) => { svg.setAttribute('viewBox', `0 0 ${w} ${h}`); const p = document.createElementNS(SVG, 'path'); p.setAttribute('d', ring(w, h, size)); svg.replaceChildren(p); };
inked($('.mark svg'), 100, 100, 9);
{ const s = document.createElementNS(SVG, 'svg'); s.setAttribute('preserveAspectRatio', 'none'); inked(s, 220, 90, 7); $('.ringed').append(s); }
function within([x, y], poly) {
  let hit = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [a, b] = poly[i], [c, d] = poly[j];
    if ((b > y) !== (d > y) && x < (c - a) * (y - b) / (d - b) + a) hit = !hit;
  }
  return hit;
}

function pen(box) {
  let path = null, ink = null;
  const at = e => { const r = box.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]; };
  box.onpointerdown = e => {
    if (e.button || pending) return;
    box.setPointerCapture(e.pointerId); path = [at(e)];
    ink = document.createElementNS(SVG, 'path'); box.querySelector('svg').append(ink);
  };
  box.onpointermove = e => { if (path) { path.push(at(e)); ink.setAttribute('d', line(path, box.ratio)); } };
  box.onpointercancel = () => { ink?.remove(); path = null; };
  box.onpointerup = () => {
    if (!path) return;
    const p = path, mark = ink; path = ink = null;
    const xs = p.map(v => v[0]), ys = p.map(v => v[1]);
    const b = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
    if (p.length < 6 || (b[2] - b[0]) * box.clientWidth < 8) { mark.remove(); return; }
    while (p.length > 360) for (let i = p.length - 2; i > 0; i -= 2) p.splice(i, 1);
    const c = { page: +box.dataset.page, box: b, path: p };
    if (scanned) { pending = { c, mark }; $('#typed').hidden = false; $('#words').focus(); return; }
    const found = pick(box, p, b);
    if (!/\d/.test(found.inside)) { mark.remove(); return hint(box.ready ? COPY.noNumber : COPY.reading); }
    mark.remove(); finish({ ...c, ...found });
  };
}

// 圈里有哪些词：看每个词的中心在不在圈里；太小的圈再看有没有压到词。
function pick(box, poly, b) {
  const r = box.getBoundingClientRect(), words = [], range = document.createRange();
  const walk = document.createTreeWalker(box.querySelector('.textLayer') || box, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    for (const m of n.data.matchAll(/\S+/g)) {
      range.setStart(n, m.index); range.setEnd(n, m.index + m[0].length);
      const q = range.getBoundingClientRect();
      words.push({ t: m[0], x0: (q.left - r.left) / r.width, x1: (q.right - r.left) / r.width, y0: (q.top - r.top) / r.height, y1: (q.bottom - r.top) / r.height });
    }
  }
  const mid = w => [(w.x0 + w.x1) / 2, (w.y0 + w.y1) / 2];
  let inside = words.filter(w => within(mid(w), poly));
  if (!inside.length) inside = words.filter(w => { const [, y] = mid(w); return y > b[1] && y < b[3] && Math.min(w.x1, b[2]) - Math.max(w.x0, b[0]) > 0; });
  if (!inside.length) return { inside: '' };
  const text = l => l.map(w => w.t).join(' ');
  const y0 = Math.min(...inside.map(w => mid(w)[1])), y1 = Math.max(...inside.map(w => mid(w)[1]));
  const x0 = Math.min(...inside.map(w => w.x0)), x1 = Math.max(...inside.map(w => w.x1)), h = inside[0].y1 - inside[0].y0;
  const row = words.filter(w => mid(w)[1] > y0 - h * .45 && mid(w)[1] < y1 + h * .45).sort((a, c) => a.x0 - c.x0);
  const column = words.filter(w => w.x1 > x0 && w.x0 < x1 && mid(w)[1] < y0 - h * .5 && mid(w)[1] > y0 - .3).sort((a, c) => a.y0 - c.y0);
  const i = words.indexOf(inside[0]), j = words.indexOf(inside.at(-1));
  return { inside: text(inside), row: text(row), column: text(column), context: text(words.slice(Math.max(0, i - 90), j + 90)) };
}

async function finish(c) {
  try { await post('circle', { doc: docId, ...c }); await tick(); } catch (e) { hint(e.message); }
}
$('#typed').onsubmit = e => {
  e.preventDefault();
  const t = $('#words').value.trim();
  if (!/\d/.test(t)) return $('#words').focus();
  const { c, mark } = pending; mark.remove(); closeTyped();
  finish({ ...c, typed: t, inside: t });
};
function closeTyped() { pending = null; $('#typed').hidden = true; $('#words').value = ''; }
$('#cancel').onclick = () => { pending?.mark.remove(); closeTyped(); };

// ---------- 批注 ----------
const el = (tag, text, cls) => { const n = document.createElement(tag); if (text != null) n.textContent = text; if (cls) n.className = cls; return n; };
const KIND = { '吻合': 'ok', '不一致': 'bad', '无法核验': 'na' };

const comma = s => s.replace(/(?<![\d.,])\d{4,}(?![\d,]|\.\d)/g, n => n.replace(/\B(?=(\d{3})+$)/g, ','));      // 只改显示，存下来的还是原样
const shown = new Set();      // 章只在第一次贴上来时盖一下，刷新时不再动
// 有参照范围的，画一条标尺：参照在哪一段，这篇落在哪
function gauge(text) {
  const m = /≈\s*([\d.]+)%，参照范围\s*\[([\d.]+),\s*([\d.]+)\]%/.exec(text); if (!m) return null;
  const [v, a, b] = m.slice(1).map(Number), max = Math.max(v, b) * 1.18, g = el('div', null, 'gauge'), x = n => n / max * 100 + '%';
  const band = el('i'), dot = el('u'), l1 = el('span', `${COPY.gauge[0]} ${a}–${b}%`), l2 = el('b', `${COPY.gauge[1]} ${v}%`);
  band.style.left = x(a); band.style.width = `max(6px, ${x(b - a)})`; dot.style.left = x(v);
  if (v > b) { l1.style.left = 0; l2.style.right = 0; } else { l1.style.right = 0; l2.style.left = 0; }
  g.append(l1, l2, band, dot); return g;
}

function card(k) {
  const a = el('article', null, 'card ' + KIND[k['结果']]); a.dataset.circle = k.circle_id;
  const h = el('h2', comma(k['圈住的数']).replace('/', ' / ')); const stamp = el('b', k['结果'], 'stamp'); h.append(stamp);
  if (k['圈住的数'].length > 10) h.classList.add('long');
  if (!shown.has(k.check_id)) { shown.add(k.check_id); a.classList.add('fresh'); }
  if (k['顺着查到的']) a.append(el('p', COPY.related, 'rel'));
  a.append(h, el('p', k['解读'] || COPY.result[k['结果']], 'say'));
  const dl = el('dl'), [sum, basis] = k['算式'].split('，依据为 ');      // 参照值的依据很长，收进“数字从哪来”
  dl.append(el('dt', COPY.labels[1]), el('dd', comma(sum), 'sum'));
  const g = gauge(k['算式']); if (g) dl.append(g);
  if (k['可能的正当原因'].length) {
    const dd = el('dd'), ul = el('ul'); k['可能的正当原因'].forEach(t => ul.append(el('li', t))); dd.append(ul);
    dl.append(el('dt', COPY.labels[2]), dd);
  }
  dl.append(el('dt', COPY.labels[3]), el('dd', k['建议']));
  const more = el('details'); more.append(el('summary', COPY.labels[0]), el('div', k['出处'] || COPY.noSource)); if (k['每个数指谁']) more.append(el('div', k['每个数指谁'], 'who')); if (basis) more.append(el('div', basis)); more.ontoggle = place;
  a.append(dl, more);
  if (k['可以试']) { const b = el('button', COPY.what.open, 'try'); b.type = 'button'; b.onclick = () => showWhat(true); a.append(b); }
  return a;
}

function paint(s) {
  document.querySelectorAll('.page svg').forEach(v => v.replaceChildren());
  for (const c of s.circles) {
    const v = document.querySelector(`.page[data-page="${c.page}"] svg`); if (!v) continue;
    const p = document.createElementNS(SVG, 'path'); p.setAttribute('d', line(c.path, v.parentNode.ratio)); v.append(p);
  }
  const m = $('#margin'); m.querySelectorAll('.card').forEach(n => n.remove());
  $('#none').hidden = s.circles.length > 0;
  for (const c of s.circles) {
    const done = s.cards.filter(k => k.circle_id === c.id).sort((a, b) => a['顺着查到的'] - b['顺着查到的']);   // 用户圈的那个数永远排第一
    if (done.length) done.forEach(k => m.append(card(k)));
    else {
      const t = el('article', null, 'card todo'); t.dataset.circle = c.id;
      t.append(el('h2', c.inside.slice(0, 60)), el('p', c.compared ? COPY.compared : s.status === 'work' && c === s.circles.at(-1) ? COPY.working : s.status === 'alone' ? COPY.alone : COPY.waiting, 'say'));
      m.append(t);
    }
  }
  place();
  const fresh = [...m.querySelectorAll('.fresh')].at(-1), r = fresh?.getBoundingClientRect(), view = drop.getBoundingClientRect();
  if (r && (r.bottom > view.bottom || r.top < view.top)) drop.scrollBy({ top: Math.min(r.bottom - view.bottom + 30, r.top - view.top - 40), behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' });
}

const circleOf = n => last.circles.find(v => v.id === +n.dataset.circle), pageOf = c => document.querySelector(`.page[data-page="${c.page}"]`).getBoundingClientRect();
function place() {
  // 论文比窗口短，就钉在左边，批注往下滚时圈还看得见。量位置时先松开。
  const pages = $('#pages'), margin = $('#margin'); pages.classList.remove('pin');
  const top = margin.getBoundingClientRect().top;
  if (getComputedStyle($('#lines')).display === 'none') return;
  const cards = [...document.querySelectorAll('.card')].map(n => { const c = circleOf(n), p = pageOf(c); return { n, y: p.top + p.height * c.box[1] - top }; }).sort((a, b) => a.y - b.y);
  let floor = 0;
  for (const k of cards) { const y = Math.max(k.y - 20, floor); k.n.style.top = y + 'px'; floor = y + k.n.offsetHeight + 14; }
  margin.style.minHeight = floor + 'px';
  pages.classList.toggle('pin', pages.offsetHeight + 50 < drop.clientHeight);
  thread();
}
// 圈到纸条的红线：在圈下面的行缝里走到纸边，不穿过正文
function thread() {
  const sheet = $('#sheet').getBoundingClientRect(), L = $('#lines'); L.replaceChildren();
  const draw = (d, cls) => { const p = document.createElementNS(SVG, 'path'); p.setAttribute('d', d); if (cls) p.setAttribute('class', cls); L.append(p); };
  for (const n of document.querySelectorAll('.card')) {
    const c = circleOf(n), p = pageOf(c), x = n.offsetLeft + $('#margin').offsetLeft, y = parseFloat(n.style.top) + $('#margin').offsetTop + 34;
    if (n.querySelector('.rel')) { draw(`M${x + 40} ${y - 48}v14`, 'mat'); continue; }
    const cx = p.left + p.width * c.box[2] - sheet.left - 10, cy = p.top + p.height * c.box[3] - sheet.top, edge = p.right - sheet.left, m = (edge + x) / 2;
    draw(`M${cx} ${cy}H${edge}`); draw(`M${edge} ${cy}C${m} ${cy} ${m} ${y} ${x} ${y}`, 'mat');
  }
}
drop.addEventListener('scroll', () => { if ($('#pages').classList.contains('pin')) thread(); }, { passive: true });
// 窗口变宽变窄时，看不见的文字层要跟着缩放，不然圈和字对不上。
new ResizeObserver(() => {
  document.querySelectorAll('.page').forEach(b => b.base && b.querySelector('.textLayer').style.setProperty('--scale-factor', b.clientWidth / b.base));
  place();
}).observe($('#pages'));

// ---------- 换成我的数据 ----------
// 步数表和结果只放在这几个变量里。关掉页面就没了，本机服务也不留。
let table = '', isFake = false, runs = [], code = null, turn = 0, timer = 0;
const L = COPY.lab, num = n => Math.round(n).toLocaleString('en-US'), lab = $('#lab'), slides = ['min_steps', 'gap'].map(k => $('#' + k));
$('#swap span').textContent = L.open; $('#labTitle').textContent = L.title; $('#labPrivacy').textContent = L.privacy;
$('#labNone').textContent = L.none; $('#lab .pick span').textContent = L.pick; $('#labFake').textContent = L.fake;
$('#labFormat').textContent = L.format; $('#labCode summary').textContent = L.code;
const labels = () => slides.forEach((s, i) => {
  s.parentNode.querySelector('span').textContent = L.slides[i]; s.parentNode.querySelector('output').textContent = s.value + L.units[i];
});
// 第一天每分钟走了几步：只画表里原来的数，够没够到门槛一眼看出来
function drawDay() {
  const box = $('#dayBox'); box.hidden = !table; if (!table || lab.hidden) return;
  const rows = table.split(/\r?\n/).slice(1).filter(Boolean), first = rows[0]?.slice(0, 10), v = [];
  for (const r of rows) { if (!r.startsWith(first)) break; v.push(+r.split(',')[1] || 0); }
  const c = $('#day'), w = c.clientWidth, h = c.clientHeight, k = devicePixelRatio || 1, g = c.getContext('2d'), line = +slides[0].value;
  const top = Math.max(120, ...v) * 1.05, y = n => h - 18 - n / top * (h - 24), bw = w / Math.max(v.length, 1);
  c.width = w * k; c.height = h * k; g.setTransform(k, 0, 0, k, 0, 0);
  v.forEach((n, i) => { if (!n) return; g.fillStyle = n >= line ? '#2c7a5c' : '#c9c4b4'; g.fillRect(i * bw, y(n), Math.max(bw, .9), h - 18 - y(n)); });
  g.strokeStyle = '#cc2f1f'; g.lineWidth = 1.5; g.beginPath(); g.moveTo(0, y(line)); g.lineTo(w, y(line)); g.stroke();
  g.fillStyle = '#6b6a5e'; g.font = '12px "Microsoft YaHei",sans-serif'; const t0 = +(rows[0]?.slice(11, 13) || 0) * 60 + +(rows[0]?.slice(14, 16) || 0);
  for (const hour of [0, 6, 12, 18, 24]) { const x = (hour * 60 - t0) * bw; if (x < -1 || x > w + 1) continue; g.textAlign = hour === 0 ? 'left' : hour === 24 ? 'right' : 'center'; g.fillText(hour + ':00', x, h - 3); }
}
$('#dayBox figcaption').textContent = L.day; new ResizeObserver(drawDay).observe($('#day'));
const toggle = on => {
  if (on) { showTalk(false); what.hidden = true; }
  lab.hidden = !on; $('#swap').setAttribute('aria-expanded', on); (on ? $('#labClose') : $('#swap')).focus(); };
$('#swap').onclick = () => toggle(lab.hidden);
$('#labClose').onclick = () => toggle(false);
lab.onkeydown = e => { if (e.key === 'Escape') toggle(false); };

async function count() {
  labels(); drawDay();
  const me = ++turn, now = $('#labNow');
  if (!table || !code) return;
  try {
    const r = await post('steps', { csv: table, params: { min_steps: +slides[0].value, gap: +slides[1].value } });
    if (me !== turn) return;                       // 拖得快时，只认最后一次
    if (r.error) return now.replaceChildren(L.errors[r.error]);
    now.replaceChildren(L.daily, el('strong', num(r.daily)), ...(isFake ? [el('span', L.isFake, 'dim')] : []));
    const key = JSON.stringify(r.params);
    runs = [...runs.filter(x => x.key !== key), { key, ...r }].slice(-8);
    const t = el('table', null, 'runs'); t.append(el('caption', L.runs));
    for (const x of [...runs].sort((a, b) => b.daily - a.daily)) {
      const tr = el('tr'); const rule = el('td', L.rule(x.params.min_steps, x.params.gap)), bar = el('i'); bar.style.width = 100 * x.daily / Math.max(...runs.map(v => v.daily), 1) + '%'; rule.append(bar);
      if (x.key === key) tr.className = 'now'; tr.append(rule, el('td', num(x.daily))); t.append(tr);
    }
    $('#labRuns').replaceChildren(t);
  } catch (e) { if (me === turn) now.replaceChildren(e instanceof TypeError ? COPY.lost : e.message); }
}
const fresh = (text, fake) => { table = text; isFake = fake; runs = []; $('#labRuns').replaceChildren(); $('#labNow').replaceChildren(); count(); };
slides.forEach(s => { s.oninput = () => { labels(); drawDay(); clearTimeout(timer); timer = setTimeout(count, 180); }; });
// 连着换文件时只认最后选的那个；旧的读取和旧的计算都作废
let chosen = 0;
async function choose(read, fake) {
  const me = ++chosen; turn++;
  try { const text = await read(); if (me === chosen) fresh(text, fake); } catch { if (me === chosen) $('#labNow').replaceChildren(COPY.lost); }
}
const mine = f => choose(() => f.text(), false);
$('#steps').onchange = e => { if (e.target.files[0]) mine(e.target.files[0]); e.target.value = ''; };
$('#labFake').onclick = () => choose(async () => (await (await fetch('api/fake')).json()).csv, true);
function method(m) {
  if (m.code === code) return;
  const first = code === null; code = m.code;
  $('#labNone').hidden = !!code; $('#labWork').hidden = !code;
  $('#labAbout').textContent = m.about; $('#labCode pre').textContent = code;
  runs = []; $('#labRuns').replaceChildren(); count();
  if (code && (!first || !last.doc)) toggle(true);      // Spark 刚交来新算法，把面板打开
}

// ---------- 别人怎么说 ----------
const T = COPY.talk, talk = $('#talk'), at = v => v / MAX * 100 + '%';
let MAX = 14000;
let talked = '';
$('#ask span').textContent = T.open; $('#talkTitle').textContent = T.title;
function showTalk(on) { if (on) { lab.hidden = true; $('#what').hidden = true; $('#swap').setAttribute('aria-expanded', false); } talk.hidden = !on; $('#ask').setAttribute('aria-expanded', on); }
$('#ask').onclick = () => { showTalk(talk.hidden); if (!talk.hidden) $('#talkClose').focus(); };
$('#talkClose').onclick = () => { showTalk(false); $('#ask').focus(); };
talk.onkeydown = e => { if (e.key === 'Escape') $('#talkClose').click(); };
const source = (quote, link) => {
  const d = el('details'), a = el('a', T.link); a.href = link; a.target = '_blank'; a.rel = 'noreferrer';
  d.append(el('summary', T.quote), el('div', quote), a); return d;
};
function others(o) {
  const now = JSON.stringify(o); if (now === talked) return; talked = now;
  $('#talkNote').textContent = o ? T.note : T.none; $('#axis').replaceChildren(); $('#rows').replaceChildren();
  if (!o) return;
  const mine = o['圈的数'];
  MAX = Math.max(14000, Math.ceil((Math.max(mine || 0, ...o['论文'].map(r => r.high)) + 2000) / 1000) * 1000);
  for (let v = 0; v <= MAX - 2000; v += 4000) if (!mine || Math.abs(v - mine) > 1300) { const s = el('span', num(v)); s.style.left = at(v); $('#axis').append(s); }
  if (mine) { const s = el('span', num(mine), 'mine'); s.style.left = at(mine); $('#axis').append(s); }
  const first = el('li', null, 'first'), h = o['来历'];
  first.append(el('span', h['年份'], 'who'), el('p', h['名字'] + '。' + h['说明'], 'why'), source(h['原句'], h['链接']));
  for (const r of o['论文']) {
    // 原句写成一段范围才画长条；两种结果各有一个数时，画成两个点
    const li = el('li'), t = el('div', null, 'track'), range = r.low !== r.high && r['是一段范围'], two = r.low !== r.high && !range;
    const bar = el('i', null, range ? '' : 'dot'), n = el('b', r.low === r.high ? num(r.low) : num(r.low) + (range ? '–' : ' 和 ') + num(r.high));
    if (two) { const d = el('i', null, 'dot'); d.style.left = at(r.high); t.append(d); }
    bar.style.left = at(r.low); if (range) bar.style.width = `calc(${at(r.high)} - ${at(r.low)})`;
    if (r.high > MAX * .75) { n.style.right = `calc(100% - ${at(r.low)})`; } else n.style.left = at(r.high);
    if (mine) { const u = el('u'); u.style.left = at(mine); t.append(u); }
    const foot = el('div', null, 'foot'); foot.append(el('p', r['为什么'], 'why'), source(r['题目'] + ' “' + r['原句'] + '”', r['链接']));
    t.append(bar, n); li.append(el('span', r['谁'], 'who'), t, foot);
    $('#rows').append(li);
  }
  $('#rows').prepend(first);
  showTalk(true);
}
others(null);

// ---------- 试一种可能：没化验的人被当成达标 ----------
// 公开数据里每个化验值有几个人（hba1c.json），人数和比例都在这里现加现除。
const W = COPY.what, what = $('#what'), flip = $('#blank');
let people = null, moved = 0, running = 0;
$('#whatTitle').textContent = W.title; $('#whatIntro').textContent = W.intro; $('#whatCaution').textContent = W.caution; $('.flip span').textContent = W.flip;
async function showWhat(on) {
  if (on) { showTalk(false); lab.hidden = true; $('#swap').setAttribute('aria-expanded', false); }
  what.hidden = !on;
  if (!on) return;
  $('#whatClose').focus();
  try { people ??= lineUp(await (await fetch('hba1c.json')).json()); } catch { return $('#whatSource').replaceChildren(COPY.lost); }
  flip.checked = false; moved = 0; tally(); drawPeople();
}
$('#whatClose').onclick = () => showWhat(false);
what.onkeydown = e => { if (e.key === 'Escape') showWhat(false); };
// 一个点一个人，每人占的地方一样大，所以红点的面积就是人数。横轴画到 14，再往右的几个人归到 14。
function lineUp(d) {
  const put = (x0, cols, n) => Array.from({ length: n }, (_, i) => ({ x: x0 + (i % cols + .5) / 30, y: Math.floor(i / cols) }));
  const at = {}; for (const [v, n] of d.bins) { const k = Math.min(v, 14).toFixed(1); at[k] = (at[k] || 0) + n; }
  const dots = Object.entries(at).flatMap(([v, n]) => put(+v, 3, n)), from = dots.length;
  return { d, dots: [...dots, ...put(2.75, 18, d.missing)], from, to: put(14.6, 18, d.missing), high: Math.ceil(Math.max(...Object.values(at)) / 3) };
}
function tally() {
  const { d } = people, have = d.bins.reduce((s, [, n]) => s + n, 0), hit = d.bins.reduce((s, [v, n]) => s + (v >= d.line ? n : 0), 0);
  const a = hit + (flip.checked ? d.missing : 0), b = have + (flip.checked ? d.missing : 0);
  $('#whatNow strong').textContent = W.people(num(a)); $('#whatNow b').textContent = W.share(num(a), num(b), (100 * a / b).toFixed(1));
  $('#whatNow span').textContent = (flip.checked ? W.on : W.off)(num(d.missing)); $('#whatSource').textContent = W.source(num(have + d.missing));
}
function drawPeople() {
  if (!people || what.hidden) return;
  const c = $('#people'), w = c.clientWidth, h = c.clientHeight, k = devicePixelRatio || 1, g = c.getContext('2d'), { d, dots, from, to, high } = people;
  c.width = w * k; c.height = h * k; g.setTransform(k, 0, 0, k, 0, 0);
  const X = v => (v - 2.6) / 12.8 * w, base = h - 28, Y = n => base - 4 - n * (base - 34) / high, r = Math.max(.8, w / 700), red = X(d.line);
  g.font = '13px "Microsoft YaHei",sans-serif'; g.textAlign = 'center'; g.fillStyle = '#5b666d';
  for (const v of [4, 5, 6, 7, 8, 10, 12]) g.fillText(v, X(v), h - 8);
  if (moved < 1) { g.globalAlpha = 1 - moved; g.fillText(W.blank, X(3.05), h - 8); g.globalAlpha = 1; }
  if (moved > 0) { g.globalAlpha = moved; g.fillStyle = '#c5301c'; g.fillText('∞', X(14.9), h - 8); g.globalAlpha = 1; }
  dots.forEach((p, i) => {
    let x = X(p.x), y = Y(p.y), over = p.x >= d.line;
    if (i >= from) {
      const q = to[i - from], s = Math.min(1, Math.max(0, moved * 1.6 - (i - from) / d.missing * .6)), e = s * s * (3 - 2 * s);
      x += (X(q.x) - x) * e; y += (Y(q.y) - y) * e - Math.sin(Math.PI * e) * 150; over = x >= red && s > 0;
    }
    g.fillStyle = over ? '#c5301c' : i >= from ? '#9aa5ac' : '#3d6a8a'; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill();
  });
  g.strokeStyle = '#c5301c'; g.lineWidth = 1.5; g.beginPath(); g.moveTo(red, 22); g.lineTo(red, base); g.stroke();
  g.fillStyle = '#c5301c'; g.textAlign = 'left'; g.fillText(W.line(d.line), red + 6, 18);
}
flip.onchange = () => {
  tally(); const me = ++running, goal = +flip.checked, start = moved, t0 = performance.now(), all = matchMedia('(prefers-reduced-motion:reduce)').matches ? 1 : 1300;
  const step = now => { if (me !== running) return; const s = Math.min(1, (now - t0) / all); moved = start + (goal - start) * s; drawPeople(); if (s < 1) requestAnimationFrame(step); };
  requestAnimationFrame(step);
};
new ResizeObserver(drawPeople).observe($('#people'));

// ---------- 和本机服务对时 ----------
let busy = false;
async function tick() {
  if (busy) return; busy = true;
  try {
    const s = await (await fetch('api/state')).json();
    if (s.version !== version || s.status !== last?.status) {
      version = s.version;
      last = s; method(s.lab); others(s.others);
      if (s.doc && s.doc.id !== docId) { docId = s.doc.id; await load(s.doc); version = -1; }
      else { paint(s); if (s.doc) hint(s.status === 'alone' ? COPY.alone : s.status === 'wait' ? COPY.waiting : s.status === 'work' ? COPY.working : COPY.circle); }
    }
  } catch (e) { hint(e instanceof TypeError ? COPY.lost : e.message); } finally { busy = false; }
}
tick(); setInterval(tick, 700);
