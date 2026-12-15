// Данные для страницы «Баллы клиентов по дням, месяцам и годам» (scores_page.py): запускает правила страницы в Node
// дважды (без прибыли и с прибылью) для концов месяцев и для каждого дня из дневника data/live/days.
// node scores_page.js "<Профиль клиентов.html>" "<папка days>" out.json
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(process.argv[2], 'utf8');
const script = html.split('<script>')[1].split('</script>')[0];
const m = script.match(/^const DATA = (.*);\s*$/m);
const DATA = JSON.parse(m[1]);
const el = () => ({ innerHTML: '', textContent: '', style: {}, dataset: {}, classList: { toggle() {} }, addEventListener() {}, set onclick(f) {}, focus() {}, setSelectionRange() {} });
global.document = { querySelectorAll: () => [], getElementById: id => ['src', 'main', 'theme', 'tip', 'tabs', 'rulesBtn', 'xlBtn', 'hb', 'howto'].includes(id) ? el() : null, documentElement: { dataset: {} }, createElement: el };
global.window = { scrollTo() {}, addEventListener() {} }; global.innerWidth = 1200;
global.location = { hash: '' }; global.history = { back() {} };
let SET = null;
global.localStorage = { getItem: () => SET, setItem() {} };
const CONST = (src, name, val) => src.replace(new RegExp('^const ' + name + ' = [^\\n]*?;(?=[ \\t]*//)', 'm'), () => 'const ' + name + ' = ' + JSON.stringify(val) + ';');
function run(data, useProfit, pts) {       // правила страницы на данных data; pts — {PTS, PGR}: баллы поведения на этот день (null — страница считает прогон сама)
  SET = useProfit ? JSON.stringify({ useProfit: 1 }) : null;
  let src = data === DATA ? script : script.replace(m[0], () => 'const DATA = ' + JSON.stringify(data) + ';');
  if (pts !== undefined) { src = CONST(src, 'PTS', pts ? pts.PTS : null); src = CONST(src, 'PGR', pts ? pts.PGR : null); if (pts && pts.PUSED) src = CONST(src, 'PUSED', pts.PUSED); }
  return new Function(src + '\n;return {RES, CL, N, M, NOW, S, BR, PUSED, PTS, PT, PG, PU, PHIST};')();
}
const r1 = x => x === null || x === undefined ? null : Math.round(x * 10) / 10;
const r2 = x => x === null || x === undefined ? null : Math.round(x * 100) / 100;
const pack = (o, k, i) => {                // балл клиента k в точке i: [балл, цвет, [части], балл без «всегда красный», флаги, место по прибыли, сигналы]
  const r = o.RES[k]; if (r.sc[i] === null || r.sc[i] === undefined) return null;
  return [r2(r.sc[i]), r.col[i], r.pt[i].map(r1), r2(r.raw[i]), (r.stuck[i] ? 1 : 0) + (r.late[i] ? 2 : 0) + (r.over[i] ? 4 : 0) + (r.prob[i] ? 8 : 0) + (r.gr[i] ? 16 : 0), r.pos[i], (r.sig[i] || []).join('; ')];
};
const inputs = (o, k, i) => {              // числа, из которых получился балл: [ждёт оплаты, долг, тара шт., тара дн., x6, y6, мес. с покупками, мес. с нами, долг старше 180 дн.]
  const c = o.CL[k]; if (c.a[i] === null || c.a[i] === undefined) return null;
  return [c.a[i], Math.round(c.d[i]), Math.round(c.tr[i] || 0), c.ta[i] || 0, r2(c.x6[i]), r2(c.y6[i]), c.ac[i], c.sp[i], Math.round((c.o[i] || [])[o.BR.indexOf(180)] || 0)];
};
// Баллы поведения — единый прогон с января 2024 (simPoints страницы): запускаем его здесь один раз (без прибыли), берём историю по месяцам и дням.
const A = run(DATA, 0, null), PH = A.PHIST, B = run(DATA, 1, { PTS: A.PT, PGR: A.PG }), N = A.N, S = A.S;
// Тот же расчёт без баллов поведения (галочка «второй шанс» снята): защиты нет ни у кого, опоздал — сразу красный.
const NOP = { PTS: {}, PGR: {}, PUSED: {} }, A0 = run(DATA, 0, NOP), B0 = run(DATA, 1, NOP);
const wt = v => +v.S.useProfit ? [v.S.wP, v.S.wE, v.S.wG, v.S.wR, v.S.wT] : [v.S.wP0, 0, v.S.wG0, v.S.wR0, v.S.wT0];   // веса частей: свой набор без прибыли, как на странице
const sum = v => wt(v).reduce((a, b) => a + b, 0);
const mx = v => { const s = sum(v), [p, e, g, r, t] = wt(v); return { ht: [p, e, g, r, t].map(w => r1(w * 100 / s)), no: [p + t, e, g, r, 0].map(w => r1(w * 100 / s)) }; };
const out = { asof: DATA.asof, months: A.M, partial: !!DATA.partial, days: [], dayAsof: [],
  S: { green: S.green, red: S.red, buf: S.buf, payFull: S.payFull, payZero: S.payZero, gFull: S.gFull, gZero: S.gZero, stuckDays: S.stuckDays, minUsd: S.minUsd,
       taraFull: S.taraFull, taraZero: S.taraZero, ptsMin: S.ptsMin, ptsAdd: S.ptsAdd, ptsCap: S.ptsCap, probation: +S.probation ? 1 : 0, cutStep: S.cutStep, capStep: S.capStep, capMin: S.capMin, baseDays: S.baseDays },
  mx: [mx(A), mx(B)], cnt: A.M.map((x, i) => A.RES.filter(r => r.sc[i] !== null).length), cntD: [], clients: [] };
const i26 = A.M.indexOf('2026-01'), closed = N - (DATA.partial ? 1 : 0);
A.CL.forEach((c, k) => {
  const hm = c.mc && PH.m[c.mc], hs = c.mc && PH.s[c.mc];
  const bp = A.M.map((x, i) => !hm || i >= closed ? null : hm[i] ?? null);   // баллы на конец закрытого месяца (после +5 за него)
  const bs = A.M.map((x, i) => !hs ? 0 : hs[i] || 0);                       // потрачено за месяц (1 балл = 1 день опоздания)
  out.clients.push({ n: c.n, m: c.m || '', mc: c.mc || '', ht: c.ht ? 1 : 0, tm: c.tm || S.baseDays, tm0: c.tm ? 0 : 1, lm: c.lm || 0, nt: c.nt ? 1 : 0, bp, bs, bpn: c.mc ? A.PT[c.mc] || 0 : null, bpd: [],
    inp: A.M.map((x, i) => inputs(A, k, i)), v: [A.M.map((x, i) => pack(A, k, i)), A.M.map((x, i) => pack(B, k, i))], vn: [A.M.map((x, i) => pack(A0, k, i)), A.M.map((x, i) => pack(B0, k, i))], dinp: [], dv: [[], []], dvn: [[], []] });
});
const idx = new Map(out.clients.map((c, k) => [c.n, k]));
const dir = process.argv[3];
for (const f of fs.existsSync(dir) ? fs.readdirSync(dir).filter(f => /^\d{4}-\d\d-\d\d\.json$/.test(f)).sort() : []) {
  const day = f.slice(0, 10), J = JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')), i = DATA.months.indexOf(day.slice(0, 7));
  if (i < 0) continue;
  const data = Object.assign({}, DATA, { asof: J.asof, months: DATA.months.slice(0, i + 1), partial: true,
    clients: DATA.clients.map(c => { const c2 = Object.assign({}, c), v = J.v[c.n];
      DATA.fields.forEach((fl, j) => { c2[fl] = c[fl].slice(0, i + 1); c2[fl][i] = v ? v[j] : null; }); return c2; }) });
  const off = Math.round((Date.UTC(+day.slice(0, 4), +day.slice(5, 7) - 1, +day.slice(8, 10)) - Date.UTC(2023, 9, 1)) / 864e5), P = { PTS: {}, PGR: {} };   // баллы поведения на этот день — из того же прогона
  DATA.clients.forEach(c => { if (!c.mc) return; const d = (PH.d[c.mc] || {})[off], hm = PH.m[c.mc] || [], p = d ? d[0] : (i > 0 ? hm[i - 1] : 0) || 0; if (p) P.PTS[c.mc] = p; if (d && d[1]) P.PGR[c.mc] = d[1]; });
  const a = run(data, 0, P), b = run(data, 1, P), a0 = run(data, 0, NOP), b0 = run(data, 1, NOP);
  out.days.push(day); out.dayAsof.push(J.asof); out.cntD.push(a.RES.filter(r => r.sc[i] !== null).length);
  a.CL.forEach((c, k) => { const o = out.clients[idx.get(c.n)]; o.dinp.push(inputs(a, k, i)); o.dv[0].push(pack(a, k, i)); o.dv[1].push(pack(b, k, i)); o.dvn[0].push(pack(a0, k, i)); o.dvn[1].push(pack(b0, k, i)); o.bpd.push(c.mc ? P.PTS[c.mc] || 0 : null); });
}
fs.writeFileSync(process.argv[4], JSON.stringify(out));
const cnt = [0, 0, 0]; A.RES.forEach(r => r.col[A.NOW] !== null && cnt[r.col[A.NOW]]++);
console.log('months', N, 'days', out.days.length, 'clients', out.clients.length, 'today R/Y/G', cnt.join('/'));
