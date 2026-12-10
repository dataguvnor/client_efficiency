const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf8');
const script = html.split('<script>')[1].split('</script>')[0];
const el = () => ({ innerHTML: '', textContent: '', style: {}, dataset: {}, classList: { toggle() {} }, addEventListener() {}, set onclick(f) {}, focus() {}, setSelectionRange() {} });
global.document = { querySelectorAll: () => [], getElementById: id => ['src', 'main', 'theme', 'tip', 'tabs', 'rulesBtn', 'xlBtn', 'hb', 'howto'].includes(id) ? el() : null, documentElement: { dataset: {} }, createElement: el };
global.localStorage = { getItem: () => null, setItem() {} };
global.window = { scrollTo() {}, addEventListener() {} }; global.innerWidth = 1200;
global.location = { hash: '' }; global.history = { back() {} };
const E = new Function(script + '\n;return {RES, CL, NOW, S, V, limits, termDay};')();
const out = [];
for (let i = E.NOW - 6; i < E.NOW; i++) E.CL.forEach((c, k) => {
  const r = E.RES[k]; if (r.col[i] === null) return; const v = E.V(c, i), L = E.limits(k, i); if (!L) return;
  out.push({ n: c.n, i, tm: c.tm, lm: c.lm, nt: !!c.nt, a: v.a, D: Math.max(0, c.d[i] - (v.tr || 0)), U: (c.s6 || 0) / 6, sd: c.sd || 0, so: c.so || 0,
    col: r.col[i], sig: r.sig[i], s3: v.s3, nT: L.nT, nL: L.nL });
});
fs.writeFileSync(process.argv[3], JSON.stringify({ tday: E.termDay().now, ordN: E.S.ordN, rows: out }));
console.log('rows', out.length, 'tday', E.termDay().now);
