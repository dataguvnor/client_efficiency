// Запускает скрипт страницы в Node и отдаёт данные для понедельничного отчёта (weekly.py): цвет, сигналы, срок и лимит, что сделать.
const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf8');
const script = html.split('<script>')[1].split('</script>')[0];
const el = () => ({ innerHTML: '', textContent: '', style: {}, dataset: {}, classList: { toggle() {} }, addEventListener() {}, set onclick(f) {}, focus() {}, setSelectionRange() {} });
global.document = { querySelectorAll: () => [], getElementById: id => ['src', 'main', 'theme', 'tip', 'tabs', 'rulesBtn', 'xlBtn', 'hb', 'howto'].includes(id) ? el() : null, documentElement: { dataset: {} }, createElement: el };
global.localStorage = { getItem: () => null, setItem() {} };
global.window = { scrollTo() {}, addEventListener() {} }; global.innerWidth = 1200;
global.location = { hash: '' }; global.history = { back() {} };
const E = new Function(script + '\n;return {RES, FC, CL, NOW, S, M, DATA, ADV, termDay, dayRu, fpick, fsay, limits, todo, reasons, pctOf, V, PT, PG, PU};')();
const i = E.NOW, out = [];
E.CL.forEach((c, k) => {
  const r = E.RES[k]; if (r.col[i] === null) return;
  const v = E.V(c, i), w = E.fpick(r.col[i], E.FC[k]);
  out.push({ n: c.n, m: c.m, mc: c.mc, mcn: c.mcn, grp: c.grp, over: !!r.over[i], col: r.col[i], sc: Math.round(r.sc[i]), col3: i >= 3 ? r.col[i - 3] : null, sc3: i >= 3 && r.sc[i - 3] !== null ? Math.round(r.sc[i - 3]) : null,
    mes: E.M.map((m, j) => j < i && m >= '2026-01' && r.sc[j] !== null ? [m, Math.floor(r.sc[j])] : null).filter(Boolean),   // концы месяцев 2026: балл (для баллов поведения)
    sig: r.sig[i], adv: E.ADV[k].kind, why: E.reasons(k), todo: E.todo(k), lim: E.limits(k), late: !!r.late[i], stuck: !!r.stuck[i],
    a: v.a, ld: c.ld === undefined ? null : c.ld, usual: r.usual[i], d: c.d[i], tr: v.tr, ok: v.ok, ep: Math.round(r.ep[i]), g3: E.pctOf(v.x3, v.y3), s6: c.s6,
    fc: w ? { to: w.to, p: w.p, txt: E.fsay(r.col[i], w) } : null });
});
fs.writeFileSync(process.argv[3], JSON.stringify({ month: E.M[i], asof: E.DATA.asof, base: E.DATA.base || null, useProfit: +E.S.useProfit ? 1 : 0, H: E.S.H, cut: E.S.cut, raiseT: E.S.raiseT, baseYear: E.S.baseYear, tMonths: E.S.tMonths, ptsMin: E.S.ptsMin, ptsAdd: E.S.ptsAdd, ptsCap: E.S.ptsCap, tday: E.termDay().now, tnext: E.dayRu(E.termDay().d), maxTerm: E.S.maxTerm, pts: E.PT || {}, gr: E.PG || {}, used: E.PU || {}, rows: out }));
console.log('exported', out.length);
