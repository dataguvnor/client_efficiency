// Сверка limits(): страница → json для cmp_lim.py.  node cmp_lim.js "<Профиль клиентов.html>" out.json
const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf8');
let script = html.split('<script>')[1].split('</script>')[0];
if (process.env.TDAY) { const f = 'function termDay() {'; if (!script.includes(f)) throw new Error('termDay'); script = script.replace(f, f + ' return { now: true, d: monOf(ASOF) };'); }   // проверить и неделю 1-го числа
const el = () => ({ innerHTML: '', textContent: '', style: {}, dataset: {}, classList: { toggle() {} }, addEventListener() {}, set onclick(f) {}, focus() {}, setSelectionRange() {} });
global.document = { querySelectorAll: () => [], getElementById: id => ['src', 'main', 'theme', 'tip', 'tabs', 'rulesBtn', 'xlBtn', 'hb', 'howto'].includes(id) ? el() : null, documentElement: { dataset: {} }, createElement: el };
global.localStorage = { getItem: () => null, setItem() {} };
global.window = { scrollTo() {}, addEventListener() {} }; global.innerWidth = 1200;
global.location = { hash: '' }; global.history = { back() {} };
const E = new Function(script + '\n;return {RES, CL, NOW, S, V, M, BASE, limits, termDay, lateInfo, up100, Tcur};')();
const out = [], iB = E.M.indexOf(E.S.baseYear + '-12');
for (let i = E.NOW - 12; i < E.NOW; i++) E.CL.forEach((c, k) => {   // сегодняшний день не берём: там действует предложение недели
  const r = E.RES[k]; if (r.col[i] === null || (c.th && c.th.length)) return; const v = E.V(c, i), L = E.limits(k, i); if (!L) return;   // клиенты с новым сроком от отдела продаж — отдельная история (срок на день отгрузки), здесь не сверяем
  const base = iB >= 0 && c.ad[iB] !== null && c.ad[iB] !== undefined ? Math.max(0, c.ad[iB]) : null, rvNow = c.rv[i], rvAgo = i >= 12 ? c.rv[i - 12] : null;
  const isNew = base === null || !(rvAgo > 0), D = Math.max(0, c.d[i] - (v.tr || 0)), li = E.lateInfo(c, v, i);
  out.push({ i, tm: c.tm, lm: c.lm, nt: !!c.nt, a: v.a, D, U: (c.s6 || 0) / 6, one: E.S.ordN > 0 && (c.sd || 0) >= 1 ? E.up100(E.S.ordN * (c.so || 0)) : 0,
    col: r.col[i], sig: r.sig[i].length, s3: v.s3 > 0 ? 51 : 0, g: isNew ? null : [rvNow / rvAgo - 1, base, rvNow, rvAgo], grace: L.grace, loyal: L.loyal, G: li.G,
    nc: { el: v.el || 0, rs: v.rs === undefined || v.rs === null ? 99 : v.rs, rn: v.rn || 0, s3m: (v.s3 || 0) / 3, reg: (v.ac || 0) >= E.S.newM || (c.rv[i] || 0) >= E.S.newUsd },
    T1: c.tm1 === undefined ? c.tm : c.tm1, pen: c.pn !== undefined && c.pn !== null,
    back: c.lm === 1 && !c.nt && (v.rn || 0) >= 3 && !(D > 100) ? (v.s3 || 0) / 3 : null, nT: L.nT, nL: L.nL });
});
fs.writeFileSync(process.argv[3], JSON.stringify({ tday: E.termDay().now, base: !!E.BASE, rows: out }));
console.log('rows', out.length, 'tday', E.termDay().now, 'base', !!E.BASE);
