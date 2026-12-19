import * as pdfjs from './vendor/pdf.min.mjs';
import { COPY } from './copy.js';

pdfjs.GlobalWorkerOptions.workerSrc = new URL('./vendor/pdf.worker.min.mjs', import.meta.url).href;
const $ = s => document.querySelector(s);
const SVG = 'http://www.w3.org/2000/svg';
let docId = 0, scanned = false, pending = null, version = -1, last = { circles: [], cards: [] };

// ---------- 文案 ----------
$('#empty h1').textContent = COPY.title;
$('#empty p').textContent = COPY.intro;
$('.pick span').textContent = COPY.pick;
$('#none').textContent = COPY.none;
$('#other').textContent = COPY.other;
$('#typed label').textContent = COPY.typeLabel;
$('#typed button').textContent = COPY.typeOk;
$('#cancel').textContent = COPY.cancel;
$('footer').textContent = COPY.privacy;
const hint = (t = '') => { $('#hint').textContent = t; };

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

function layer(box) {
  const s = document.createElementNS(SVG, 'svg');
  s.setAttribute('viewBox', '0 0 1 1'); s.setAttribute('preserveAspectRatio', 'none');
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
    box.append(img); layer(box); pages.append(box); pen(box);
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
    layer(box); pages.append(box); pen(box); seen.observe(box);
  }
  scanned = texts.join('').replace(/\s/g, '').length < 40;
  await post('text', { doc: doc.id, pages: texts });
  hint(COPY.circle);
}

// ---------- 红笔 ----------
const line = p => p.map(([x, y], i) => (i ? 'L' : 'M') + x.toFixed(4) + ' ' + y.toFixed(4)).join('');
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
  box.onpointermove = e => { if (path) { path.push(at(e)); ink.setAttribute('d', line(path)); } };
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

function card(k) {
  const a = el('article', null, 'card ' + KIND[k['结果']]); a.dataset.circle = k.circle_id;
  const h = el('h2', k['圈住的数']); h.append(el('b', k['结果']));
  if (k['顺着查到的']) a.append(el('p', COPY.related, 'rel'));
  a.append(h, el('p', k['解读'] || COPY.result[k['结果']], 'say'));
  const dl = el('dl'), [sum, basis] = k['算式'].split('，依据为 ');      // 参照值的依据很长，收进“数字从哪来”
  dl.append(el('dt', COPY.labels[1]), el('dd', sum));
  if (k['每个数指谁']) dl.append(el('dd', k['每个数指谁'], 'who'));
  if (k['可能的正当原因'].length) {
    const dd = el('dd'), ul = el('ul'); k['可能的正当原因'].forEach(t => ul.append(el('li', t))); dd.append(ul);
    dl.append(el('dt', COPY.labels[2]), dd);
  }
  dl.append(el('dt', COPY.labels[3]), el('dd', k['建议']));
  const more = el('details'); more.append(el('summary', COPY.labels[0]), el('div', k['出处'] || COPY.noSource)); if (basis) more.append(el('div', basis)); more.ontoggle = place;
  a.append(dl, more);
  return a;
}

function paint(s) {
  document.querySelectorAll('.page svg').forEach(v => v.replaceChildren());
  for (const c of s.circles) {
    const v = document.querySelector(`.page[data-page="${c.page}"] svg`); if (!v) continue;
    const p = document.createElementNS(SVG, 'path'); p.setAttribute('d', line(c.path)); v.append(p);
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
}

function place() {
  const sheet = $('#sheet').getBoundingClientRect(), margin = $('#margin').getBoundingClientRect(), L = $('#lines');
  L.replaceChildren();
  if (getComputedStyle(L).display === 'none') return;
  const cards = [...document.querySelectorAll('.card')].map(n => {
    const c = last.circles.find(v => v.id === +n.dataset.circle), p = document.querySelector(`.page[data-page="${c.page}"]`).getBoundingClientRect();
    return { n, y: p.top + p.height * c.box[1] - margin.top, cx: p.left + p.width * c.box[2] - sheet.left, cy: p.top + p.height * (c.box[1] + c.box[3]) / 2 - sheet.top };
  }).sort((a, b) => a.y - b.y);
  let floor = 0;
  for (const k of cards) {
    const top = Math.max(k.y - 20, floor); k.n.style.top = top + 'px'; floor = top + k.n.offsetHeight + 14;
    const x = margin.left - sheet.left, y = top + margin.top - sheet.top + 28, p = document.createElementNS(SVG, 'path');
    // 顺着查到的卡接在上一张卡下面，不从圈里再拉一根线穿过正文
    p.setAttribute('d', k.n.querySelector('.rel') ? `M${x + 36} ${y - 42}v14`
      : `M${k.cx} ${k.cy}C${(k.cx + x) / 2} ${k.cy} ${(k.cx + x) / 2} ${y} ${x} ${y}`); L.append(p);
  }
  $('#margin').style.minHeight = floor + 'px';
}
// 窗口变宽变窄时，看不见的文字层要跟着缩放，不然圈和字对不上。
new ResizeObserver(() => {
  document.querySelectorAll('.page').forEach(b => b.base && b.querySelector('.textLayer').style.setProperty('--scale-factor', b.clientWidth / b.base));
  place();
}).observe($('#pages'));

// ---------- 换成我的数据 ----------
// 步数表和结果只放在这几个变量里。关掉页面就没了，本机服务也不留。
let table = '', isFake = false, runs = [], code = null, turn = 0, timer = 0;
const L = COPY.lab, num = n => Math.round(n).toLocaleString('en-US'), lab = $('#lab'), slides = ['min_steps', 'gap'].map(k => $('#' + k));
$('#swap').textContent = L.open; $('#labTitle').textContent = L.title; $('#labPrivacy').textContent = L.privacy;
$('#labNone').textContent = L.none; $('#lab .pick span').textContent = L.pick; $('#labFake').textContent = L.fake;
$('#labFormat').textContent = L.format; $('#labCode summary').textContent = L.code;
const labels = () => slides.forEach((s, i) => {
  s.parentNode.querySelector('span').textContent = L.slides[i]; s.parentNode.querySelector('output').textContent = s.value + L.units[i];
});
const toggle = on => {
  if (on) showTalk(false);
  lab.hidden = !on; $('#swap').setAttribute('aria-expanded', on); (on ? $('#labClose') : $('#swap')).focus(); };
$('#swap').onclick = () => toggle(lab.hidden);
$('#labClose').onclick = () => toggle(false);
lab.onkeydown = e => { if (e.key === 'Escape') toggle(false); };

async function count() {
  labels();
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
      const tr = el('tr'); tr.append(el('td', L.rule(x.params.min_steps, x.params.gap)), el('td', num(x.daily))); t.append(tr);
    }
    $('#labRuns').replaceChildren(t);
  } catch (e) { if (me === turn) now.replaceChildren(e instanceof TypeError ? COPY.lost : e.message); }
}
const fresh = (text, fake) => { table = text; isFake = fake; runs = []; $('#labRuns').replaceChildren(); $('#labNow').replaceChildren(); count(); };
slides.forEach(s => { s.oninput = () => { labels(); clearTimeout(timer); timer = setTimeout(count, 180); }; });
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
const T = COPY.talk, talk = $('#talk'), MAX = 14000, at = v => Math.min(100, v / MAX * 100) + '%';
let talked = '';
$('#ask').textContent = T.open; $('#talkTitle').textContent = T.title;
function showTalk(on) { if (on) { lab.hidden = true; $('#swap').setAttribute('aria-expanded', false); } talk.hidden = !on; $('#ask').setAttribute('aria-expanded', on); }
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
  for (let v = 0; v <= 12000; v += 4000) if (!mine || Math.abs(v - mine) > 1300) { const s = el('span', num(v)); s.style.left = at(v); $('#axis').append(s); }
  if (mine) { const s = el('span', num(mine), 'mine'); s.style.left = at(mine); $('#axis').append(s); }
  const first = el('li', null, 'first'), h = o['来历'];
  first.append(el('span', h['年份'], 'who'), el('p', h['名字'] + '。' + h['说明'], 'why'), source(h['原句'], h['链接']));
  for (const r of o['论文']) {
    const li = el('li'), t = el('div', null, 'track'), bar = el('i', null, r.low === r.high ? 'dot' : ''), n = el('b', r.low === r.high ? num(r.low) : num(r.low) + '–' + num(r.high));
    bar.style.left = at(r.low); if (r.low !== r.high) bar.style.width = `calc(${at(r.high)} - ${at(r.low)})`;
    if (r.high > 10500) { n.style.right = `calc(100% - ${at(r.low)})`; } else n.style.left = at(r.high);
    if (mine) { const u = el('u'); u.style.left = at(mine); t.append(u); }
    const foot = el('div', null, 'foot'); foot.append(el('p', r['为什么'], 'why'), source(r['题目'] + ' “' + r['原句'] + '”', r['链接']));
    t.append(bar, n); li.append(el('span', r['谁'], 'who'), t, foot);
    $('#rows').append(li);
  }
  $('#rows').prepend(first);
  showTalk(true);
}
others(null);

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
