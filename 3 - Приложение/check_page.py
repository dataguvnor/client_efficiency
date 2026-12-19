# -*- coding: utf-8 -*-
"""Проверка страницы «Профиль клиентов.html»: считает те же правила заново на Python (настройки по умолчанию)
и сравнивает каждый месяц каждого клиента с тем, что посчитала страница (её скрипт запускается в Node через check_page.js).
Запуск: python check_page.py [--profit]   (--profit — с прибылью в балле)   →   должно быть: worst score diff ≤ 0.01, colour differences 0, signal-count differences 0."""
import json, re, sys, io, os, math, statistics, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
PROFIT = '--profit' in sys.argv; ARGS = [a for a in sys.argv[1:] if a != '--profit']
page = ARGS[0] if ARGS else os.path.join(os.path.dirname(HERE), 'Профиль клиентов.html')
js_out = os.path.join(tempfile.gettempdir(), 'svetofor_check.json')
r = subprocess.run(['node', os.path.join(HERE, 'check_page.js'), page, js_out], capture_output=True, text=True, encoding='utf-8',
                   env=dict(os.environ, SVET_SETTINGS=json.dumps({'useProfit': 1}) if PROFIT else ''))
if r.returncode: sys.exit('node failed: ' + r.stderr[-800:])
print(r.stdout.strip())
h = io.open(page, encoding='utf-8').read()
D = json.loads(re.search(r'const DATA = (.*?);\n', h, re.S).group(1))
J = json.load(io.open(js_out, encoding='utf-8'))
S = dict(wP=35, wE=30, wG=20, wR=10, wT=5, wP0=50, wG0=28.6, wR0=14.3, wT0=7.1, taraFull=30, taraZero=180, termPlus=0, payFull=14, payZero=90, rate=10, gFull=100, gZero=30, green=70, red=50, buf=5,
         stuckDays=180, minUsd=1000, sAge=30, sPlus=15, sVol=50, sDrop=10, useProfit=0, probation=1, baseDays=30, cutStep=10, capStep=0, capMin=9)
if PROFIT: S['useProfit'] = 1
wE = S['wE'] if S['useProfit'] else 0   # прибыль выключена — её вес 0
# без прибыли на пульте стоят 50 · 28,6 · 14,3 · 7,1 (wP0…) — это округлённые доли 35 : 20 : 10 : 5; страница со стандартными числами считает по точным долям, поэтому здесь те же wP, wG, wR, wT
M, CL, BR, FL = D['months'], D['clients'], D['breaks'], D['fields']; N = len(M)
lin = lambda x, a, b: max(0.0, min(1.0, (x - a) / (b - a)))
def v(c, i): return {f: c[f][i] for f in FL}
sc = [[None] * N for _ in CL]; col = [[None] * N for _ in CL]; sig = [[None] * N for _ in CL]
lateF = [[False] * N for _ in CL]   # опоздал по сроку на конец месяца
import calendar, datetime as _dt
def day_of(i):   # конец месяца i; последний месяц — день данных
    if i == N - 1: return _dt.date.fromisoformat(D['asof'][:10])
    y, mo = int(M[i][:4]), int(M[i][5:7]); return _dt.date(y, mo, calendar.monthrange(y, mo)[1])
def term_on(c, a, i):
    """Срок, по которому судим: июньский, а после решения отдела продаж (c['th'] — [дата, срок]) — тот, что действовал в день отгрузки. Не задан — 30 дн."""
    t = c['tm']
    if c.get('th'):
        ship = (day_of(i) - _dt.timedelta(days=a or 0)).isoformat()
        for d, x in c['th']:
            if d <= ship and x not in (7, 1): t = x   # 7 и 1 — коды предоплаты, не дни
    return t or S['baseDays']
_pu = re.search(r'^const PUSED = (.*?);[ \t]*//', h, re.M); PUSED = (json.loads(_pu.group(1)) if _pu else None) or {}   # месяцы, когда баллов поведения хватило на опоздание
def _const(name):
    m_ = re.search(r'^const ' + name + r' = (.*?);[ \t]*//', h, re.M); return json.loads(m_.group(1)) if m_ else None
PTS, PGR = _const('PTS'), _const('PGR') or {}   # баллы поведения сегодня и сколько уже списано на текущее опоздание: защита = PTS + PGR дней
for i in range(N):
    ks = [k for k, c in enumerate(CL) if c['a'][i] is not None]
    ep = {k: CL[k]['gp'][i] * 12 / CL[k]['sp'][i] - S['rate'] / 100 * CL[k]['ad'][i] for k in ks}
    order = sorted(ks, key=lambda k: -ep[k]); pos = {}
    j = 0
    while j < len(order):                       # одинаковая прибыль -> среднее место
        e = j
        while e + 1 < len(order) and ep[order[e + 1]] == ep[order[j]]: e += 1
        for t in range(j, e + 1): pos[order[t]] = (j + e) / 2 + 1
        j = e + 1
    n = len(ks)
    for k in ks:
        x = v(CL[k], i)
        ht = CL[k]['ht']
        pay = (S['wP'] + (0 if ht else S['wT'])) * (1 - lin(x['a'], S['payFull'], S['payZero']))
        prof = wE * ((n - pos[k]) / (n - 1) if n > 1 else 1)
        grow = S['wG'] * lin(100 * x['x6'] / x['y6'], S['gZero'], S['gFull']) if x['y6'] > 0 else S['wG'] * (0.75 if x['x6'] > 0 else 0.5)
        reg = S['wR'] * min(1, x['ac'] / x['sp'])
        tara = S['wT'] * ((1 - lin(x['ta'], S['taraFull'], S['taraZero'])) if x['tr'] > 1 else 1) if ht else 0   # тара — в штуках; один ящик не считаем
        K = 100 / (S['wP'] + wE + S['wG'] + S['wR'] + S['wT']); R = lambda z: math.floor(z * K + 0.5)   # каждая часть округляется до целого (16.12.2026)
        raw = R(pay) + R(prof) + R(grow) + R(reg) + R(tara)
        c = CL[k]; mc = c.get('mc') or ''
        # Опоздание: срок не задан — 30 дн.; L — дней сверх срока; G — дней защиты баллами поведения; X — дней без защиты
        L = 0 if c['nt'] else max(0, x['a'] - term_on(c, x['a'], i) - S['termPlus']); G = 0
        if L and c['lm'] != 1 and mc:
            if i == N - 1: G = (PTS.get(mc, 0) + PGR.get(mc, 0)) if PTS is not None else 0
            elif M[i] in PUSED.get(mc, []): G = L
        X = max(0, L - G); late = X > 0; gr = L > 0 and X == 0; st = math.ceil(X / S['cutStep'])
        dl = x['d']; over = not c['nt'] and (dl > c['lm'] if c['lm'] > 1 else c['lm'] == 1 and dl > 100)   # долг сверх лимита из 1С
        stuck0 = x['o'][BR.index(S['stuckDays'])] >= S['minUsd']; red = stuck0 or late or over
        lateF[k][i] = bool(late)
        prob = S['probation'] and i > 0 and lateF[k][i - 1] and not red   # испытательный месяц
        cap = S['red'] - 1 if stuck0 else None   # опоздание балл не срезает (15.12.2026); под защитой и в испытательный месяц — тоже (16.12.2026)
        sc[k][i] = (raw if cap is None else min(raw, cap), red, gr or prob)
for k, c in enumerate(CL):
    prev = None
    for i in range(N):
        if sc[k][i] is None: prev = None; continue
        s, stuck, gr = sc[k][i]
        g, r_, b = S['green'], S['red'], S['buf']
        if prev == 2: g -= b; r_ -= b
        elif prev == 1: g += b; r_ -= b
        elif prev == 0: g += b; r_ += b
        cc = 0 if stuck else (2 if s >= g else 1 if s >= r_ else 0)
        if gr: cc = min(1, cc)   # под защитой баллов поведения и в испытательный месяц — не выше жёлтого
        col[k][i] = cc; prev = cc
        hist = [c['a'][j] for j in range(max(0, i - 12), i) if c['a'][j] is not None]
        usual = statistics.median(hist) if hist else None
        x = v(c, i); cnt = 0
        if usual is not None and x['a'] >= S['sAge'] and x['a'] >= usual + S['sPlus'] and x['o'][0] >= S['minUsd']: cnt += 1
        if x['y3'] > 0 and 100 * x['x3'] / x['y3'] < S['sVol'] and x['rv'] >= 12000 and not (x['y6'] > 0 and 100 * x['x6'] / x['y6'] >= 100): cnt += 1   # и за 6 мес. меньше прошлого года
        s3 = sc[k][i - 3][0] if i >= 3 and sc[k][i - 3] is not None else None
        s1 = sc[k][i - 1][0] if i >= 1 and sc[k][i - 1] is not None else None
        if s3 is not None and s - s3 <= -S['sDrop'] and not (s1 is not None and s > s1): cnt += 1   # упал и не растёт
        sig[k][i] = cnt
worst, cdiff, sdiff, n = 0, 0, 0, 0
for k, c in enumerate(CL):
    js = J['res'][k]; assert js['n'] == c['n']
    for i in range(N):
        if sc[k][i] is None: assert js['sc'][i] is None; continue
        n += 1; worst = max(worst, abs(js['sc'][i] - sc[k][i][0]))
        cdiff += js['col'][i] != col[k][i]; sdiff += js['sig'][i] != sig[k][i]
print(f'client-months {n}: worst score diff {worst:.3f}, colour differences {cdiff}, signal-count differences {sdiff}')
sys.exit(0 if worst <= 0.01 and not cdiff and not sdiff else 1)
