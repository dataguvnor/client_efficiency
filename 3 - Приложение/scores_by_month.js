// Запускает правила страницы в Node и сохраняет балл, цвет и части балла каждого клиента на каждый конец месяца (для scores_by_month.py).
// node scores_by_month.js "<Профиль клиентов.html>" out.json   (настройки — переменная SVET_SETTINGS, например {"useProfit":1})
const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf8');
const script = html.split('<script>')[1].split('</script>')[0];
const el = () => ({ innerHTML: '', textContent: '', style: {}, dataset: {}, classList: { toggle() {} }, addEventListener() {}, set onclick(f) {}, focus() {}, setSelectionRange() {} });
global.document = { querySelectorAll: () => [], getElementById: id => ['src', 'main', 'theme', 'tip', 'tabs', 'rulesBtn', 'xlBtn', 'hb', 'howto'].includes(id) ? el() : null, documentElement: { dataset: {} }, createElement: el };
global.localStorage = { getItem: () => process.env.SVET_SETTINGS || null, setItem() {} };
global.window = { scrollTo() {}, addEventListener() {} }; global.innerWidth = 1200;
global.location = { hash: '' }; global.history = { back() {} };
const o = new Function(script + '\n;return {RES, CL, N, M, NOW, LAST, S, DATA};')();
const r2 = x => x === null || x === undefined ? null : Math.round(x * 100) / 100;
const clients = o.CL.map((c, k) => {
  const r = o.RES[k];
  return { n: c.n, m: c.m || '', mc: c.mc || '', ht: c.ht ? 1 : 0, tm: c.tm, lm: c.lm, nt: c.nt ? 1 : 0,
    sc: r.sc.map(r2), raw: r.raw.map(r2), col: r.col, pt: o.M.map((m, i) => r.pt[i] ? r.pt[i].map(r2) : null),
    stuck: o.M.map((m, i) => r.stuck[i] ? 1 : 0), late: o.M.map((m, i) => r.late[i] ? 1 : 0), over: o.M.map((m, i) => r.over[i] ? 1 : 0),
    sig: o.M.map((m, i) => r.sig[i] ? r.sig[i].join('; ') : ''), a: c.a, d: c.d };
});
fs.writeFileSync(process.argv[3], JSON.stringify({ months: o.M, asof: o.DATA.asof, partial: o.DATA.partial, useProfit: +o.S.useProfit, clients }));
console.log('months', o.M.length, 'clients', clients.length, 'useProfit', +o.S.useProfit);
