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
function run(data, useProfit) {            // правила страницы на данных data
  SET = useProfit ? JSON.stringify({ useProfit: 1 }) : null;
  const src = data === DATA ? script : script.replace(m[0], () => 'const DATA = ' + JSON.stringify(data) + ';');
  return new Function(src + '\n;return {RES, CL, N, M, NOW, S, BR, PUSED, PTS};')();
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
const A = run(DATA, 0), B = run(DATA, 1), N = A.N, S = A.S;
const wt = v => +v.S.useProfit ? [v.S.wP, v.S.wE, v.S.wG, v.S.wR, v.S.wT] : [v.S.wP0, 0, v.S.wG0, v.S.wR0, v.S.wT0];   // веса частей: свой набор без прибыли, как на странице
const sum = v => wt(v).reduce((a, b) => a + b, 0);
const mx = v => { const s = sum(v), [p, e, g, r, t] = wt(v); return { ht: [p, e, g, r, t].map(w => r1(w * 100 / s)), no: [p + t, e, g, r, 0].map(w => r1(w * 100 / s)) }; };
const out = { asof: DATA.asof, months: A.M, partial: !!DATA.partial, days: [], dayAsof: [],
  S: { green: S.green, red: S.red, buf: S.buf, payFull: S.payFull, payZero: S.payZero, gFull: S.gFull, gZero: S.gZero, stuckDays: S.stuckDays, minUsd: S.minUsd,
       taraFull: S.taraFull, taraZero: S.taraZero, ptsMin: S.ptsMin, ptsAdd: S.ptsAdd, ptsCap: S.ptsCap, probation: +S.probation ? 1 : 0, cutStep: S.cutStep, capStep: S.capStep, capMin: S.capMin, baseDays: S.baseDays },
  mx: [mx(A), mx(B)], cnt: A.M.map((x, i) => A.RES.filter(r => r.sc[i] !== null).length), cntD: [], clients: [] };
const i26 = A.M.indexOf('2026-01'), closed = N - (DATA.partial ? 1 : 0);
A.CL.forEach((c, k) => {
  let bal = 0; const bp = A.M.map((x, i) => {   // баллы поведения по правилу: +5 за конец месяца с баллом от 80, с января 2026, не больше 20 (траты — в points.json)
    if (i26 < 0 || i < i26 || i >= closed) return null;
    const s = A.RES[k].sc[i], spent = A.PUSED && c.mc && (A.PUSED[c.mc] || []).includes(x);   // в месяц с тратой +5 не даём
    if (s !== null && Math.floor(s) >= S.ptsMin && !spent) bal = Math.min(S.ptsCap, bal + S.ptsAdd); return bal; });
  out.clients.push({ n: c.n, m: c.m || '', mc: c.mc || '', ht: c.ht ? 1 : 0, tm: c.tm || S.baseDays, tm0: c.tm ? 0 : 1, lm: c.lm || 0, nt: c.nt ? 1 : 0, bp, bpn: A.PTS && c.mc && A.PTS[c.mc] !== undefined ? A.PTS[c.mc] : null,
    inp: A.M.map((x, i) => inputs(A, k, i)), v: [A.M.map((x, i) => pack(A, k, i)), A.M.map((x, i) => pack(B, k, i))], dinp: [], dv: [[], []] });
});
const idx = new Map(out.clients.map((c, k) => [c.n, k]));
const dir = process.argv[3];
for (const f of fs.existsSync(dir) ? fs.readdirSync(dir).filter(f => /^\d{4}-\d\d-\d\d\.json$/.test(f)).sort() : []) {
  const day = f.slice(0, 10), J = JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')), i = DATA.months.indexOf(day.slice(0, 7));
  if (i < 0) continue;
  const data = Object.assign({}, DATA, { asof: J.asof, months: DATA.months.slice(0, i + 1), partial: true,
    clients: DATA.clients.map(c => { const c2 = Object.assign({}, c), v = J.v[c.n];
      DATA.fields.forEach((fl, j) => { c2[fl] = c[fl].slice(0, i + 1); c2[fl][i] = v ? v[j] : null; }); return c2; }) });
  const a = run(data, 0), b = run(data, 1);
  out.days.push(day); out.dayAsof.push(J.asof); out.cntD.push(a.RES.filter(r => r.sc[i] !== null).length);
  a.CL.forEach((c, k) => { const o = out.clients[idx.get(c.n)]; o.dinp.push(inputs(a, k, i)); o.dv[0].push(pack(a, k, i)); o.dv[1].push(pack(b, k, i)); });
}
fs.writeFileSync(process.argv[4], JSON.stringify(out));
const cnt = [0, 0, 0]; A.RES.forEach(r => r.col[A.NOW] !== null && cnt[r.col[A.NOW]]++);
console.log('months', N, 'days', out.days.length, 'clients', out.clients.length, 'today R/Y/G', cnt.join('/'));
