// Запускает скрипт страницы в Node с маленьким поддельным DOM и сохраняет результаты движка (для check_page.py).
const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf8');
const script = html.split('<script>')[1].split('</script>')[0];
const el = () => ({ innerHTML: '', textContent: '', style: {}, dataset: {}, classList: { toggle() {} }, addEventListener() {}, set onclick(f) {}, focus() {}, setSelectionRange() {} });
global.document = { querySelectorAll: () => [], getElementById: id => ['src', 'main', 'theme', 'tip', 'tabs', 'rulesBtn', 'xlBtn', 'hb', 'howto'].includes(id) ? el() : null, documentElement: { dataset: {} }, createElement: el };
global.localStorage = { getItem: () => process.env.SVET_SETTINGS || null, setItem() {} };   // SVET_SETTINGS — настройки для проверки (например {"useProfit":1})
global.window = { scrollTo() {}, addEventListener() {} }; global.innerWidth = 1200;
global.location = { hash: '' }; global.history = { back() {} };
const out = new Function(script + '\n;return {RES, TAB, FC, ADV, CL, N, NOW, LAST, S, fpick, rolling, table, predict};')();
const res = out.RES.map((r, k) => ({ n: out.CL[k].n, sc: r.sc.map(x => x === null ? null : Math.round(x * 100) / 100), col: r.col, sig: r.sig.map(s => s ? s.length : null) }));
fs.writeFileSync(process.argv[3], JSON.stringify({ res, fc: out.FC, adv: out.ADV, roll3: out.rolling(3), roll6: out.rolling(6) }));
const cnt = [0, 0, 0]; out.RES.forEach(r => r.col[out.NOW] !== null && cnt[r.col[out.NOW]]++);
console.log('today R/Y/G', cnt, '| rolling H=3:', out.rolling(3));
