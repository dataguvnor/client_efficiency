# -*- coding: utf-8 -*-
"""Теоретический прогон: сегодняшние правила срока и лимита + баллы поведения (0–20) с 1 сентября 2026.
Бот 1С не пропускает заказ, если клиент опаздывает (самая старая неоплаченная отгрузка старше срока) или заказ выводит долг за лимит.
Баллы: +5 за каждый конец месяца с баллом ≥ 80 (не больше 20; на 1 сентября — за январь–август 2026).
Тратит: 20 — срок +20% (когда опаздывает и этого хватает) или лимит +20% (когда лимит не пропускает заказ);
10 — один заказ при опоздании не больше 10 дней. Если бот пропускает, а в жизни клиент не покупал (в жизни опаздывал),
считаем, что он купил как в те же дни 2025 года × рост Январь–Август 2026 к 2025, и заплатил через свои обычные дни."""
import json, sys, os, json, re, statistics, datetime as dt, collections, math, pickle, itertools, bisect
sys.stdout.reconfigure(encoding='utf-8')
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # «3 - Приложение»
SC = os.path.dirname(APP); HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(APP, 'score.py'), encoding='utf-8').read()
G = {'__file__': os.path.join(APP, 'score.py'), '__name__': 'score_exec'}
exec(compile(src[:src.index('# ---------- 4.')], 'score.py', 'exec'), G)       # карточки, клиенты, отгрузки по дням (только чтение)
unit_of, TARA, internal, cards, DEBU = G['unit_of'], G['TARA'], G['internal'], G['cards'], G['deb']

html = open(os.path.join(SC, 'Профиль клиентов.html'), encoding='utf-8').read()
D = json.loads(re.search(r'^const DATA = (.*?);\s*$', html, re.M).group(1))
M, CL, BR, FL = D['months'], D['clients'], D['breaks'], D['fields']; N = len(M)
S = dict(wP=35, wE=0, wG=20, wR=10, wT=5, taraFull=30, taraZero=180, payFull=14, payZero=90, rate=10, gFull=100, gZero=30, green=70, red=50, buf=5,
         stuckDays=180, minUsd=1000, sAge=30, sPlus=15, sVol=50, sDrop=10, cut=20, cutL=5, raiseL=5, raiseT=20, maxTerm=62, capM=3, baseDays=30, ordN=1, cutStep=10, capStep=0, capMin=9, loyalM=12, loyalUp=10, ptsCap=20, newM=6, newUsd=100000)
lin = lambda x, a, b: max(0.0, min(1.0, (x - a) / (b - a)))
r100 = lambda x: math.floor(x / 1000 + 0.5) * 1000 if x >= 10000 else math.floor(x / 100 + 0.5) * 100   # как Math.round на странице: ровно половина — вверх (round() в Python округлил бы $450 до $400)
up100 = lambda x: math.ceil(x / 1000) * 1000 if x >= 10000 else math.ceil(x / 100) * 100
iAug = M.index('2026-08'); iSep = iAug + 1
START, TODAY = dt.date(2026, 8, 31), dt.date(2026, 12, 6)
POLICIES = ('A', 'B', 'C', 'D')
# Решение 10.12.2026: баллы поведения тратятся только в день НАСТОЯЩЕГО заказа, когда клиент опаздывает по сроку или не проходит в лимит.
# В понедельник (без заказа) баллы не тратим. Покупок, которых в жизни не было, не придумываем.
ORDER_POINTS = True    # False — как раньше: «извинение» и срок +20% ещё и по понедельникам
DAY_POINTS = True      # решение встречи 10.12.2026 (вечер): 1 балл = 1 день на оплату просрочки; отгрузку баллы не открывают («извинений» и лимита +20% нет)
# Решение 10.12.2026 (2): срок клиента на старте — базовый (июнь 2026, data/base_terms.json) и он же максимум: правило «сейчас» выше не поднимает.
_bt = os.path.join(SC, 'data', 'base_terms.json')
BASE_T = json.load(open(_bt, encoding='utf-8'))['terms'] if os.path.exists(_bt) else None
ASSUME = False         # True — как раньше: клиент, которого в жизни не пускали, «покупает как обычно» (по тренду)
MEND = {dt.date(2026, 9, 30): iAug + 1, dt.date(2026, 10, 31): iAug + 2, dt.date(2026, 11, 30): iAug + 3}

# ---------- фактические баллы по месяцам (как check_page.py) ----------
def parts_all(i):
    ks = [k for k, c in enumerate(CL) if c['a'][i] is not None]
    ep = {k: CL[k]['gp'][i] * 12 / CL[k]['sp'][i] - S['rate'] / 100 * CL[k]['ad'][i] for k in ks}
    order = sorted(ks, key=lambda k: -ep[k]); pos = {}; j = 0
    while j < len(order):
        e = j
        while e + 1 < len(order) and ep[order[e + 1]] == ep[order[j]]: e += 1
        for t in range(j, e + 1): pos[order[t]] = (j + e) / 2 + 1
        j = e + 1
    n = len(ks)
    return {k: S['wE'] * ((n - pos[k]) / (n - 1) if n > 1 else 1) for k in ks}
PROF = [parts_all(i) for i in range(N)]

def score(k, i, a, o180, T, cur, dl, x6=None, y6=None, ac=None, G=0):   # G — дней защиты баллами поведения
    """Балл клиента k по полям месяца i; оплата, опоздание, лимит и залежавшийся долг — из прогона."""
    c = CL[k]; ht = c['ht']; g = lambda f: c[f][i]
    if g('a') is None: return None
    x6 = g('x6') if x6 is None else x6; y6 = g('y6') if y6 is None else y6; ac = g('ac') if ac is None else ac
    pay = (S['wP'] + (0 if ht else S['wT'])) * (1 - lin(a, S['payFull'], S['payZero']))
    grow = S['wG'] * lin(100 * x6 / y6, S['gZero'], S['gFull']) if y6 > 0 else S['wG'] * (0.75 if x6 > 0 else 0.5)
    reg = S['wR'] * min(1, ac / g('sp'))
    tara = S['wT'] * ((1 - lin(g('ta'), S['taraFull'], S['taraZero'])) if g('tr') > 1 else 1) if ht else 0   # тара — в штуках
    K = 100 / (S['wP'] + S['wE'] + S['wG'] + S['wR'] + S['wT']); R = lambda z: math.floor(z * K + 0.5)   # без прибыли — остальные части до 100; каждая часть округляется до целого (16.12.2026)
    raw = R(pay) + R(PROF[i].get(k, 0)) + R(grow) + R(reg) + R(tara)
    T0 = T or S['baseDays']
    L_ = 0 if c['nt'] else max(0, a - T0); X_ = max(0, L_ - (0 if cur == 1 else G))   # срок не задан — 30 дн.; X_ — дней опоздания без защиты
    late = X_ > 0; gr = L_ > 0 and X_ == 0
    over = not c['nt'] and (dl > cur if cur > 1 else cur == 1 and dl > 100)
    stuck0 = o180 >= S['minUsd']; stuck = stuck0 or late or over
    cap = S['red'] - 1 if stuck0 else None   # опоздание балл не срезает (15.12.2026); под защитой и в испытательный месяц — тоже, только не выше жёлтого (16.12.2026)
    return (raw if cap is None else min(raw, cap)), stuck, late, over, gr

def colour(s, stuck, prev):
    g, r_, b = S['green'], S['red'], S['buf']
    if prev == 2: g -= b; r_ -= b
    elif prev == 1: g += b; r_ -= b
    elif prev == 0: g += b; r_ += b
    return 0 if stuck else (2 if s >= g else 1 if s >= r_ else 0)

_ST = json.load(open(os.path.join(HERE, 'start_tl.json'), encoding='utf-8')) if os.path.exists(os.path.join(HERE, 'start_tl.json')) else {}
ACT_LATE = {}   # опоздал по сроку на конец месяца (для испытательного месяца)
ACT = {}   # фактические балл/цвет по месяцам (для стартовых баллов, буфера цвета и «балл упал»)
for k, c in enumerate(CL):
    prev, sc, col, lt_prev, lts = None, [None] * N, [None] * N, False, [False] * N
    for i in range(N):
        if c['a'][i] is None: prev = None; lt_prev = False; continue
        dl = c['d'][i]
        tm_, lm_ = (_ST[c['n']][0], _ST[c['n']][1]) if c['n'] in _ST and M[i] <= '2026-08' else (c['tm'], c['lm'])   # до сентября — срок и лимит на 31 авг.
        s, st, lt_, _, _g = score(k, i, c['a'][i], c['o'][i][BR.index(180)], int(tm_), lm_, dl)
        sc[i] = s; col[i] = colour(s, st, prev)
        if (lt_prev and not st) or _g: col[i] = min(1, col[i])   # испытательный месяц / под защитой баллов — не выше жёлтого
        prev = col[i]; lt_prev = lts[i] = bool(lt_)
    ACT[k] = (sc, col); ACT_LATE[k] = lts

# ---------- деньги по дням ----------
P = json.load(open(os.path.join(HERE, 'daily4000.json'), encoding='utf-8'))
day = lambda s: dt.date.fromisoformat(s[:10])
NET = collections.defaultdict(lambda: collections.defaultdict(float)); SALE = collections.defaultdict(lambda: collections.defaultdict(float))
for d, c, v in P['net']:
    if c in unit_of and c not in internal and c not in TARA: NET[unit_of[c]][day(d)] += v
for d, c, v in P['sale']:
    if c in unit_of and c not in internal and c not in TARA and v > 0: SALE[unit_of[c]][day(d)] += v

def aging(debits, end, debt):
    """Как score.py: FIFO, долг до $100 не считаем. debits — список (день, сумма) по возрастанию."""
    if debt <= 100: return 0, 0.0, 0.0
    tol = min(100.0, 0.01 * debt); left, oldest, o30, o180 = debt, end, 0.0, 0.0
    for d, a in reversed(debits):
        if d > end: continue
        if left > tol: oldest = d
        take = min(a, left); left -= take
        if (end - d).days > 30: o30 += take
        if (end - d).days > 180: o180 += take
        if left <= 0.005: break
    if left > 0.005:
        if left > tol: oldest = dt.date(2023, 10, 1)
        o30 += left; o180 += left if (end - dt.date(2023, 10, 1)).days > 180 else 0
    return (end - oldest).days, o30, o180

DAYS = [START + dt.timedelta(n) for n in range((TODAY - START).days + 1)]
MONDAYS = [d for d in DAYS if d.weekday() == 0]
mon_of = lambda d: d - dt.timedelta(d.weekday())
first_mon = lambda d: d.weekday() == 0 and (d.day == 1 or (d + dt.timedelta(6)).day <= 6)   # неделя, на которую приходится 1-е число

# ---------- вариант Б (диапазоны балла; предложение ChatGPT, упрощённое): только для прогона ----------
SB = dict(wP=50, wP0=57, wG=29, wR=14, wT=7, buf=3, prior=0.70, hw=0.70, gBaseT=5, gBaseUsd=5000,
          steps=(-7, -3, 3, 7), fac=(0.70, 0.90, 1.0, 1.20), maxTerm=62, maxL=0.10, qMin=0.90, nMin=3)
clip = lambda x, lo, hi: max(lo, min(hi, x))
band_of = lambda s: 0 if s < 50 else 1 if s < 70 else 2 if s < 80 else 3
BAND_NAME = ('0–49', '50–69', '70–79', '80–100')
def colour_b(s, severe, prev):
    g, r_, b = S['green'], S['red'], SB['buf']
    if prev == 2: g -= b; r_ -= b
    elif prev == 1: g += b; r_ -= b
    elif prev == 0: g += b; r_ += b
    return 0 if severe else (2 if s >= g else 1 if s >= r_ else 0)

def limits(c, T, cur, a, Dd, U, one, col, sig, d, s3=1, g=None, grace=False, loyal=False, G=0, nc=None, back=None, T1=None, pen=False):   # T1 — срок в 1С сейчас (в прогоне его нет: предложение вносится сразу); pen — в 1С стоит наше урезание   # G — дней защиты баллами; nc — новый/вернувшийся клиент: dict(el, rs, rn, s3m)
    """Сегодняшнее правило страницы (limits): T и cur — что «стоит в 1С» в прогоне. Возвращает и причины."""
    D_ = Dd if Dd > 100 else 0; pre = cur == 1; T0 = T or S['baseDays']
    ref0 = cur if cur > 1 else r100(U * T0 / 30)
    overNow = not pre and (cur > 1 and D_ > cur or cur <= 1 and U >= 1 and D_ > ref0 and a > T0)
    good = col == 2 and not sig and not overNow and not a > T0 and s3 > 50   # за 30 дн. (отгрузки от $50, как на странице) ничего не купил — не повышаем
    why = ('не зелёный' if col != 2 else 'есть сигнал «пошёл не туда»' if sig else 'опаздывает' if a > T0
           else 'долг больше лимита' if overNow else 'за 30 дн. ничего не купил')
    nT = T0; tw = ''; cut0 = False
    if c['nt']: nT = T; tw = 'срок не проверяем'
    elif pre and back is not None: nT = T0; tw = 'на предоплате купил три месяца подряд, долга нет — возвращаем на кредит'
    elif pre: nT = 0; tw = 'только предоплата'
    elif T1 in (7, 1):   # в 1С код: 7 — предоплата, 1 — отгрузки остановлены; срок не трогаем
        nT = T1; tw = 'в 1С код предоплаты — срок не трогаем'
        cut0 = a > T0 and not grace and T0 * (100 - S['cut'] * max(1, math.ceil(max(0, a - T0 - G) / S['cutStep']))) // 100 <= 0
    elif T1 is not None:   # как на странице с базовым сроком: в 1С оставляем что стоит; меняем, только если срок не задан, урезаем или возвращаем после оплаты
        keep = T1 if T1 > 0 else T0
        if grace: nT = keep; tw = 'опаздывает, но есть баллы поведения — срок не трогаем'
        elif a > T0:
            stn = max(1, math.ceil(max(0, a - T0 - G) / S['cutStep'])); cutT = max(0, T0 * (100 - S['cut'] * stn) // 100)
            nT = min(cutT, T1) if T1 > 0 else cutT; tw = 'опаздывает: урезаем от срока-базы; в 1С меньше — оставляем'
        elif pen and 0 < T1 < T0: nT = T0; tw = 'опоздание оплачено — возвращаем срок-базу'
        else: nT = keep; tw = 'в 1С оставляем как есть'
    elif grace: tw = f'опаздывает на {a - T0} дн., но есть баллы поведения — дни на оплату; срок не урезаем'
    elif a > T0:
        stn = max(1, math.ceil(max(0, a - T0 - G) / S['cutStep'])); nT = max(0, T0 * (100 - S['cut'] * stn) // 100)
        tw = f'опаздывает: ждёт {a} дн. при сроке {T0}, защита баллами {G} дн. → сразу минус 20% срока и ещё 20% каждые 10 дн. ({stn} раз)'
    elif good and first_mon(d):
        nT = min(max(T0, S['maxTerm']), math.floor(T0 + S['raiseT'] / 100 * (T0 - a)))
        tw = (f'хороший зелёный, неделя 1-го числа: ждёт {a} дн. из {T0}, не использует {T0 - a} дн. → +20%' if nT > T0 else 'хороший зелёный, но уже максимум')
    elif good: tw = 'хороший зелёный; срок повышаем раз в месяц, в неделю 1-го числа'
    else: tw = f'не меняем: {why}'
    nL = cur; lw = ''
    # Лимит — новое правило: раз в месяц (неделя 1-го числа) на половину роста продаж с 1 января к тем же дням прошлого года, в обе стороны.
    # Нет продаж год назад (новый клиент) — не меняем. Еженедельных урезаний и повышений больше нет.
    if c['nt']: lw = 'лимит не проверяем'
    elif pre and back is not None: nL = max(100, r100(back)); lw = 'возврат на кредит: лимит — средние покупки в месяц за 3 месяца'
    elif pre or nT == 0 or cut0: nL = 1; lw = 'только предоплата'
    elif g is not None and (first_mon(d) if cur > 1 else (U >= 1 and not (nc and nc['rs'] < 12 and not nc.get('reg')))):
        # как на странице: заданный лимит — раз в месяц (неделя 1-го числа); не заданный в 1С — в любой понедельник, если клиент покупал за полгода или был долг в 2025 г.
        gg, Dly, ty, ly = g                              # средний долг 2025 г. × (1 + рост продаж ÷ 2), не меньше одной обычной закупки
        t0 = max(r100(Dly * (1 + gg / 2)), one, 100); nL = r100(t0 * (1 + S['loyalUp'] / 100)) if loyal else t0
        raise_blocked = cur > 1 and nL > cur and (a > T0 or overNow)   # опоздавшему и превысившему лимит лимит не повышаем (как на странице)   # зелёный 12 мес. подряд — ещё +10% к готовому лимиту
        lw = (('неделя 1-го числа: ' if cur > 1 else 'в 1С не задан: ') + f'продажи 12 мес. ${ty:,.0f} к ${ly:,.0f} годом раньше ({gg * 100:+.0f}%); средний долг 2025 г. ${Dly:,.0f} × (1 {gg * 50:+.0f}%)'
              + (' → не меньше одной обычной закупки' if t0 == one and one > r100(Dly * (1 + gg / 2)) else '') + (' → зелёный 12 мес. подряд: ещё +10%' if loyal else ''))
        if raise_blocked: nL = cur; lw = 'опаздывает или долг больше лимита — лимит не повышаем'
    elif cur > 1: lw = 'лимит меняется раз в месяц, в неделю 1-го числа' if g is not None else 'новый клиент (меньше года) — не меняем'
    elif U < 1: nL = 1; lw = 'лимита нет, за полгода не покупал — только предоплата, пока не купит три месяца подряд'
    elif nc and nc['rs'] < 12 and not nc.get('reg') and not nc['el']: nL = 1; lw = f"новый или вернувшийся клиент: кредит после трёх месяцев покупок подряд (сейчас {nc['rn']}) — пока предоплата"
    elif nc and nc['rs'] < 12 and not nc.get('reg'): nL = max(100, r100(nc['s3m'])); lw = 'новый или вернувшийся клиент, три месяца подряд есть: первый лимит — средние покупки в месяц за 3 месяца'
    else: nL = max(100, one, r100(U)); lw = f'в 1С не задан, прошлогодней базы нет: покупки ${U:,.0f}/мес, не меньше одной обычной закупки'
    return nT, nL, tw, lw

_RT = json.load(open(os.path.join(HERE, 'real_term.json'), encoding='utf-8')) if os.path.exists(os.path.join(HERE, 'real_term.json')) else {}


def recent_policy(pol, monthly, st, T, current, nT, nL, tw, lw,
                  one, monthly_sales, buys30, recent_debt, sales12, prior12):
    """C/D: срок от балла, лимит от недавнего долга и половины роста продаж."""
    if not monthly and current > 1:
        return nT, nL, tw, lw, {}
    band = band_of(st.get('credit_score', st['s']))
    min_band = 2 if pol == 'C' else 3
    eligible = (band >= min_band and st['a'] <= T and not st['sig'] and buys30 > 50
                and st['o180'] < S['minUsd'])
    growth = clip((sales12 - prior12) / max(prior12, 3 * one, 1), -0.50, 1.00) if prior12 > 0 else 0
    base = recent_debt if recent_debt > 0 else monthly_sales * T / 30
    target = base * (1 + growth / 2)
    if pol == 'D' and not eligible:
        return nT, nL, tw, lw, {}
    target = max(100, one, r100(target))
    cap = 0.25 if pol == 'C' else 0.15
    ceiling = math.floor(current * (1 + cap))
    if current > 1:
        target = clip(target, math.ceil(current * (1 - cap)), ceiling)
        if not eligible:
            target = min(current, target)
    debt = max(st['D'], 0)
    if eligible:
        # C гарантирует место для обычного заказа. D сохраняет строгий потолок.
        floor = up100(debt + one)
        target = max(target, min(floor, ceiling) if pol == 'D' and current > 1 else floor)
    elif current > 1:
        target = max(target, min(current, up100(debt)))
    if monthly and st['a'] <= T:
        step = (3 if band == 2 else 7) if eligible else 0
        term = min(max(T, S['maxTerm']), T + min(step, T - st['a']))
        nT = min(nT, term) if pol == 'D' else term
        tw = f'Диапазон {BAND_NAME[band]}: срок {T} → {nT} дн.'
    if buys30 > 50 or current > 1:
        nL = target
        lw = f'База недавнего долга {base:,.0f} USD; половина роста {growth / 2:+.0%}; лимит {target:,.0f} USD'
    return nT, nL, tw, lw, dict(R=target, B6=round(base), g=growth, band=band)


def run(k, use_points, block=True, pol='A'):   # block=False — 1С не блокирует: все настоящие заказы проходят, предполагаемых нет
    c = CL[k]; u = c['n']; nt = c['nt']; pa = use_points and pol != 'B'   # в Б баллы не снимают блокировку и не поднимают срок/лимит
    base_deb = list(DEBU.get(u, []))                       # все дебеты (для FIFO), фактические
    pre_sep = [(d, v) for d, v in base_deb if d < dt.date(2026, 9, 1)]
    sale = SALE.get(u, {}); net = NET.get(u, {})
    D0 = c['d'][iAug]
    hist = sorted([(d, v) for d, v in base_deb if d < dt.date(2026, 9, 1)] + list(sale.items()))   # продажи: до сентября — дебеты, потом — только отгрузки
    real_D = {}; x = D0
    for d in DAYS:
        if d > START: x += net.get(d, 0.0)
        real_D[d] = x
    if pol == 'D':
        x = D0
        for offset in range(1, 92):
            prev = START - dt.timedelta(offset)
            x -= net.get(prev + dt.timedelta(1), 0.0)
            real_D[prev] = x
    # когда в жизни оплачена отгрузка дня d (FIFO): первый день t, когда долг не больше дебетов после d
    cdeb = {}; acc = 0.0; dd_ = collections.defaultdict(float)
    for d, v in base_deb:
        if d > START: dd_[d] += v
    for d in DAYS: acc += dd_.get(d, 0.0); cdeb[d] = acc
    def paid_parts(d, s_):                                 # по дням: сколько из отгрузки дня d оплачено в жизни (FIFO, частями)
        out, prev = {}, 0.0
        for t in DAYS:
            if t < d: continue
            unpaid = min(s_, max(0.0, real_D[t] - (cdeb[t] - cdeb[d])))
            paid = s_ - unpaid
            if paid > prev + 0.005: out[t] = paid - prev; prev = paid
        return out
    # обычные дни оплаты и рост к прошлому году
    ages = [c['a'][j] for j in range(iAug - 11, iAug + 1) if c['a'][j] is not None]
    usual_pay = max(7, int(statistics.median(ages))) if ages else 30
    ly = lambda a, b: sum(v for d, v in base_deb if a <= d <= b)
    s25, s26 = ly(dt.date(2025, 1, 1), dt.date(2025, 8, 31)), ly(dt.date(2026, 1, 1), dt.date(2026, 8, 31))
    trend = max(0.5, min(2.0, s26 / s25)) if s25 > 0 else None
    ly_day = collections.defaultdict(float)
    for d, v in base_deb:
        if dt.date(2025, 8, 25) <= d <= dt.date(2025, 12, 15): ly_day[d] += v
    # в жизни бот не пускал (опаздывал по сроку из 1С) и неделю ничего не купил → можно предположить покупки
    tl = _RT.get(c['n'])                                  # настоящий срок в 1С по дням (история версий); нет — сегодняшний
    def realT(day):
        t = c['tm']
        if tl: t = ([v for dd, v in tl if dd <= str(day)] or [tl[0][1]])[-1]   # до 31 авг. — значение на 31 авг.
        return t or S['baseDays']
    real_deb_all = sorted(base_deb)
    blocked_real_week = {}; ontime_real = True
    for m in MONDAYS:
        wk = [m + dt.timedelta(j) for j in range(7)]
        a_r = aging(real_deb_all, m - dt.timedelta(1), real_D.get(m - dt.timedelta(1), D0))[0]
        blocked_real_week[m] = (not nt) and a_r > realT(m - dt.timedelta(1)) and sum(sale.get(d, 0) for d in wk) <= 0
        if not nt and a_r > realT(m - dt.timedelta(1)): ontime_real = False
    late_checks = []
    if pol == 'D' and not nt:
        start_check = START - dt.timedelta(7 * 12)
        for delta in range(0, (TODAY - start_check).days, 7):
            check = start_check + dt.timedelta(delta - 1)
            age = aging(real_deb_all, check, real_D[check])[0]
            if age > realT(check):
                late_checks.append(check)
    # состояние прогона
    T, cur, src = _ST[c['n']] if c['n'] in _ST else (c['tm'], c['lm'], 'как сейчас')
    T = int(T)
    if BASE_T and pol == 'A' and not c.get('grp') and c['mc'] in BASE_T and BASE_T[c['mc']]['t'] is not None:
        T = int(BASE_T[c['mc']]['t']); src = 'срок — июнь 2026 (' + BASE_T[c['mc']]['src'] + ')'
    Tcap = (T or S['baseDays']) if BASE_T and pol == 'A' else None   # максимум срока
    pts = 0
    if use_points:
        sc_act = ACT[k][0]
        pts = min(20, 5 * sum(1 for j in range(M.index('2026-01'), iAug + 1) if sc_act[j] is not None and math.floor(sc_act[j]) >= 80))
    adj = collections.defaultdict(float)                   # поправка долга прогона к жизни по дням
    deb_sim = dict(collections.Counter())                   # дебеты прогона с 1 сентября: день → сумма
    for d, v in base_deb:
        if d >= dt.date(2026, 9, 1): deb_sim[d] = deb_sim.get(d, 0) + v
    me_sc, me_col, me_a = dict(), dict(), dict()          # прогон: балл, цвет, возраст на концах месяцев (индекс месяца)
    me_late = {j: ACT_LATE[k][j] for j in range(iAug + 1)}   # опоздал на конец месяца
    used_m = set()                                        # месяцы ('2026-09'), в которые клиент тратил баллы поведения: после них испытательного месяца нет
    out_m = set(); gused = 0                              # месяцы, когда дней на оплату не хватило; сколько баллов уже ушло на текущее опоздание
    me_D = {j: max(0.0, (c['d'][j] or 0)) for j in range(iAug + 1) if c['d'][j] is not None}   # товарный долг на концы месяцев
    Thist = [(START, T)]                                  # срок прогона по дням (для договорной даты оплаты)
    def T_at(day):
        if day < START: return realT(day)
        return ([v for dd, v in Thist if dd <= day][-1]) or S['baseDays']
    first_ship = min((d for d, v in base_deb if v > 50), default=None)
    sc_act, col_act = ACT[k]
    for j in range(iAug + 1): me_sc[j], me_col[j], me_a[j] = sc_act[j], col_act[j], c['a'][j]
    simsale = collections.defaultdict(float); assumed = collections.defaultdict(float); removed = collections.defaultdict(float)
    log, weeks = [], []
    adj_run = 0.0
    theo = [None]                                         # день, с которого клиент «как обычно»: покупки и оплаты по тренду
    excused = [dt.date(2000, 1, 1)]                       # «извинение» действует до этого дня (воскресенье)
    def Dsim(d):
        base = real_D[theo[0]] if theo[0] and d > theo[0] else real_D.get(d, D0)
        return base + sum(v for dd, v in adj.items() if dd <= d)
    def switch(d):
        """С дня d жизнь клиента теоретическая: настоящие отгрузки и оплаты после d не берём;
        долг на конец d гасится через обычные дни от отгрузки, просроченное — в тот же день («извинение»)."""
        for dd in [x for x in adj if x > d]: adj.pop(dd)
        for dd, v in base_deb:
            if dd > d and dd in deb_sim:
                deb_sim[dd] -= v
                if deb_sim[dd] <= 0.005: deb_sim.pop(dd)
        theo[0] = d
        left = Dsim(d); sunday = d + dt.timedelta(6 - d.weekday())
        for dd, v in reversed(debits_upto()):
            if left <= 0.005: break
            take = min(v, left); left -= take
            due = dd + dt.timedelta(usual_pay)
            if due <= d: due = d                       # просроченное платит в день «извинения»
            adj[due] -= take
        if left > 0.005: adj[d] -= left
    def debits_upto(): return sorted(pre_sep + list(deb_sim.items()))
    def sales_window(end, days):                         # продажи прогона за days дней по end
        a0 = end - dt.timedelta(days)
        s = sum(v for d, v in base_deb if a0 < d <= end and d < dt.date(2026, 9, 1))
        s += sum(v for d, v in simsale.items() if a0 < d <= end)
        return s
    def growth(end):                                     # (рост продаж 12 мес. к 12 мес. годом раньше, средний долг тех ранних 12 мес.); новый клиент — None
        first = min((d for d, v in base_deb if v > 50), default=None)
        if first is None or first > end - dt.timedelta(365): return None
        a0, a1 = end - dt.timedelta(365), end - dt.timedelta(730)
        ty = sum(v for d, v in base_deb if a0 < d <= end and d < dt.date(2026, 9, 1)) + sum(v for d, v in simsale.items() if a0 < d <= end)
        ly = sum(v for d, v in base_deb if a1 < d <= a0)
        if ly <= 0: return None
        j = M.index('2025-12')                           # база долга закреплена на год: средний долг на концы месяцев 2025 г.
        return ty / ly - 1, max(0.0, c['ad'][j] or 0.0), ty, ly
    def pay_parts(d, Dd, Q):                             # Б: доля денег, оплаченных к договорной дате (окно 90…7 дн.), и существенная просрочка
        debs = [(dd, v) for dd, v in debits_upto() if dd <= d]
        left = Dd if Dd > 100 else 0.0; D8 = D30 = 0.0
        for dd, v in reversed(debs):
            if left <= 0.005: break
            take = min(v, left); left -= take
            od = (d - dd).days - T_at(dd)
            if od >= 8: D8 += take
            if od >= 30: D30 += take
        if left > 0.005: D8 += left; D30 += left
        Dp = max(Dd, 0.0)
        u = 0.0 if Dp <= 0 or D8 < max(100, min(1000, 0.05 * Dp)) else min(1.0, (D8 + D30) / (2 * Dp))
        days = [dd for dd, v in debs]; cum = list(itertools.accumulate(v for dd, v in debs))
        C = O = 0.0; n = set()
        for j, (dd, v) in enumerate(debs):
            due = dd + dt.timedelta(T_at(dd))
            if due < START or not (d - dt.timedelta(90) <= due <= d - dt.timedelta(7)): continue
            after = cum[bisect.bisect_right(days, due) - 1] - cum[bisect.bisect_right(days, dd) - 1]
            unpaid = min(v, max(0.0, Dsim(due) - after))
            C += v; O += v - unpaid; n.add(due)
        q = (O + SB['prior'] * Q) / (C + Q) if C + Q > 0 else SB['prior']
        return q, u, D8, D30, len(n)
    def sales_between(a0, a1):
        return sum(v for d, v in base_deb if a0 < d <= a1 and d < dt.date(2026, 9, 1)) + sum(v for d, v in simsale.items() if a0 < d <= a1)
    def limits_b(d, st, one, s3w, use_pts, U=0):
        """Б: раз в месяц, в неделю 1-го числа. Диапазон балла → шаг срока и доля расчётного лимита R; пределы за месяц ±7 дн., ±10%."""
        nonlocal T, cur, pts
        info = {}
        if not first_mon(d): return 'меняем раз в месяц, в неделю 1-го числа', 'меняем раз в месяц, в неделю 1-го числа', info
        if T == 0 and not nt: T = S['baseDays']           # срок в 1С не задан — считаем от 30 (как сейчас), это не предоплата
        T0 = T or S['baseDays']; L0 = cur; Dd = st['D']; D_ = Dd if Dd > 100 else 0.0; Q = one
        bnd = 0 if st['severe'] else band_of(st['s']); info['band'] = bnd
        late = st['a'] > T0; over = L0 > 1 and D_ > L0 or L0 == 1 and D_ > 100
        newc = first_ship is None or first_ship > d - dt.timedelta(365)
        raiseOK = (st['col'] == 2 and bnd >= 2 and s3w > 50 and not st['sig'] and not late and not over
                   and st['q'] >= SB['qMin'] and st['n'] >= SB['nMin'] and not st['severe'])
        defer = use_pts and bnd == 1 and not late and not over and not st['severe'] and pts >= 10
        if defer: pts -= 10; info['spent'] = '−10: отложили урезание на месяц (диапазон 50–69)'
        why_no = ('не зелёный' if st['col'] != 2 else 'балл < 70' if bnd < 2 else 'за 30 дн. не покупал' if s3w <= 50 else 'есть сигнал' if st['sig']
                  else 'опаздывает' if late else 'долг больше лимита' if over else f'оплачено в срок {st["q"]:.0%} < 90%' if st['q'] < SB['qMin']
                  else f'мало оплат по сроку ({st["n"]} < 3)' if st['n'] < SB['nMin'] else '')
        # срок
        if nt: tw = 'срок не проверяем'
        elif L0 == 1: tw = 'только предоплата'
        elif newc: tw = 'новый клиент (меньше года) — срок не меняем'
        else:
            stp = 0 if defer else SB['steps'][bnd]
            if stp > 0 and not raiseOK: stp = 0
            nT = max(0, min(T0 + stp, max(T0, SB['maxTerm'])))
            tw = f'диапазон {BAND_NAME[bnd]}{" (просрочка 30+/180+ → как красный)" if st["severe"] else ""}: срок {T0} → {nT}' + (f' (повышение закрыто: {why_no})' if SB['steps'][bnd] > 0 and stp == 0 and not defer else '') + (' — отложено за 10 баллов' if defer else '')
            T = nT
        # лимит
        fac = 1.0 if defer else SB['fac'][bnd]
        L_ = M.index(f'{(d.replace(day=1) - dt.timedelta(1)):%Y-%m}')
        B6 = statistics.mean(me_D.get(j, 0.0) for j in range(L_ - 5, L_ + 1))
        end = dt.date.fromisoformat(M[L_] + '-01').replace(day=28) + dt.timedelta(4); end -= dt.timedelta(end.day)
        S12, Sp = sales_between(end - dt.timedelta(365), end), sales_between(end - dt.timedelta(730), end - dt.timedelta(365))
        g = clip((S12 - Sp) / max(Sp, 3 * Q, 1), -0.50, 1.00)
        full = L_ - 23 >= 0 and c['d'][L_ - 23] is not None
        Bp = statistics.mean(me_D.get(j, 0.0) for j in range(L_ - 23, L_ - 11)) if full else None
        R = clip(Bp * (1 + g / 2), 0.75 * B6, 1.25 * B6) if full else B6
        info.update(R=round(R), B6=round(B6), Bp=None if Bp is None else round(Bp), g=g, raiseOK=raiseOK)
        if nt: lw = 'лимит не проверяем'
        elif L0 == 1 or T == 0: cur = 1; lw = 'только предоплата'
        elif newc and L0 == 0 and U >= 1:               # новый, в 1С не задан — как сейчас: покупки × срок ÷ 30, не меньше обычной закупки
            cur = max(max(100, r100(U * T0 / 30)), Q, math.ceil(D_ / 100) * 100); lw = f'новый клиент, в 1С не задан: покупки ${U:,.0f}/мес × {T0} дн. ÷ 30, не меньше обычной закупки и долга'
        elif newc:
            lw = 'новый клиент (меньше года) — лимит не меняем'
        elif L0 <= 1:
            cur = max(Q, r100(fac * R), math.ceil(D_ / 100) * 100, 100); lw = f'не задан в 1С: ставим {fac:.0%} × R ${R:,.0f}, не меньше обычной закупки и долга'
        elif D_ > L0: lw = f'долг ${D_:,.0f} больше лимита — лимит оставляем, кредит закрыт'
        else:
            lo = math.ceil(max(Q, 0.9 * L0, D_) / 100) * 100; hi = math.floor(1.1 * L0 / 100) * 100
            if not raiseOK: hi = min(hi, L0)
            if lo > hi: lw = f'обычная закупка ${Q:,.0f} не помещается в пределы — на согласование, оставляем'
            else:
                cur = min(hi, max(lo, r100(fac * R)))
                lw = f'{fac:.0%} × R ${R:,.0f} (база ${(Bp if full else B6):,.0f}{"" if full else " — полгода"}, продажи {g * 100:+.0f}%), пределы ${lo:,.0f}–${hi:,.0f}'
        return tw, lw, info
    def ones(end):                                        # одна обычная закупка: медиана дневной отгрузки > $50 за 183 дня
        a0 = end - dt.timedelta(183)
        xs = [v for d, v in base_deb if a0 < d < dt.date(2026, 9, 1) and v > 50] + [v for d, v in simsale.items() if a0 < d <= end and v > 50]
        s6 = sales_window(end, 182)
        return (up100(min(statistics.median(xs), s6)) if xs else 0), s6 / 6
    def month_fields(i, end):                             # объём, регулярность и сигнал «покупает меньше» с поправкой на прогон
        x6, y6, x3, y3, ac, rv = (c[f][i] for f in ('x6', 'y6', 'x3', 'y3', 'ac', 'rv'))
        def ratio(days, x, y):
            real = sum(v for d, v in hist if end - dt.timedelta(days) < d <= end)
            sim = sales_window(end, days)
            ly_ = sum(v for d, v in base_deb if end - dt.timedelta(days + 364) < d <= end - dt.timedelta(364))
            if real > 0: return x * sim / real
            return y * sim / ly_ if ly_ > 0 else x
        x6s, x3s = ratio(182, x6, y6), ratio(91, x3, y3)
        acs = ac
        for j in range(iSep, i + 1):
            y_, m_ = map(int, M[j].split('-'))
            rm = sum(v for d, v in hist if d.year == y_ and d.month == m_ and d <= end)
            sm = sum(v for d, v in base_deb if d.year == y_ and d.month == m_ and d < dt.date(2026, 9, 1)) + sum(v for d, v in simsale.items() if d.year == y_ and d.month == m_ and d <= end)
            acs += (sm > 0) - (rm > 0)
        rvs = rv + sales_window(end, 364) - sum(v for d, v in hist if end - dt.timedelta(364) < d <= end)
        return x6s, x3s, y3, acs, rvs
    def state(d, i_parts, prev_col, sc3):
        while i_parts > 0 and c['a'][i_parts] is None: i_parts -= 1   # месяц без оценки — берём последний оценённый
        Dd = Dsim(d); a, o30, o180 = aging(debits_upto(), d, Dd)
        x6s, x3s, y3, acs, rvs = month_fields(i_parts, d)
        if pol == 'B':
            if c['a'][i_parts] is None: return None
            Q = ones(d)[0]; q, u_, D8, D30, nq = pay_parts(d, Dd, Q)
            pay = (SB['wP'] if c['ht'] else SB['wP0']) * (SB['hw'] * q + (1 - SB['hw']) * (1 - u_))
            y6 = c['y6'][i_parts]
            if y6 and y6 > 0:
                w_ = min(1.0, y6 / (SB['gBaseT'] if c['t'] else SB['gBaseUsd'])); grow = SB['wG'] * (0.5 + w_ * (clip((x6s / y6 - 0.30) / 0.80, 0, 1) - 0.5))
            else: grow = SB['wG'] / 2
            reg = SB['wR'] * min(1, acs / c['sp'][i_parts])
            tara = SB['wT'] * (1 - clip(((c['ta'][i_parts] or 0) - 30) / 150, 0, 1) * clip(((c['tr'][i_parts] or 0) * 65 - 100) / max(100, 0.10 * Q), 0, 1)) if c['ht'] else 0
            s = pay + grow + reg + tara; severe = o180 >= S['minUsd'] or D30 >= max(1000, 0.10 * max(Dd, 0))
            T0_ = T or S['baseDays']; late = not nt and a > T0_; over = not nt and (cur > 1 and Dd > cur or cur == 1 and Dd > 100)
            col = colour_b(s, severe, prev_col)
            if sc3 is not None and i_parts - 2 < iSep: sc3 = None     # «балл упал» — только между баллами варианта Б
            extra = dict(q=q, u=u_, D30=D30, n=nq, severe=severe, band=band_of(s), parts=(pay, grow, reg, tara))
        else:
            r = score(k, i_parts, a, o180, (Tcap if Tcap is not None else T), cur, Dd, x6=x6s, ac=acs, G=(gused + pts) if pa and DAY_POINTS else 0)
            if r is None: return None
            s, st, late, over, gr_ = r
            pm = i_parts - 1 if d in MEND and MEND[d] == i_parts else i_parts     # прошлый закрытый месяц
            col = colour(s, st, prev_col); extra = {}
            if gr_ or (not st and me_late.get(pm)): col = min(1, col)   # под защитой баллов / испытательный месяц — не выше жёлтого                                    # под защитой баллов — не выше жёлтого
            if pol in ('C', 'D') and over and not late:
                extra['credit_score'] = score(k, i_parts, a, o180, (Tcap if Tcap is not None else T), 0, Dd, x6=x6s, ac=acs)[0]
        hist = [me_a[j] for j in range(max(0, i_parts - 11), i_parts + 1) if me_a.get(j) is not None]
        usual = statistics.median(hist) if hist else None
        sig = []
        if usual is not None and a >= S['sAge'] and a >= usual + S['sPlus'] and o30 >= S['minUsd']: sig.append('платит медленнее')
        # как на странице (10.12.2026): «покупает меньше» — мало и за 3, и за 6 месяцев; «балл упал» — только пока не растёт к прошлому концу месяца
        y6_ = c['y6'][i_parts]
        if y3 > 0 and 100 * x3s / y3 < S['sVol'] and rvs >= 12000 and not (y6_ and y6_ > 0 and 100 * x6s / y6_ >= 100): sig.append('покупает меньше')
        s_now = extra.get('credit_score', s); s_prev = me_sc.get(i_parts - 1) if M[i_parts] in [M[j] for j in MEND.values()] and d in MEND else me_sc.get(i_parts)
        if sc3 is not None and s_now - sc3 <= -S['sDrop'] and not (s_prev is not None and s_now > s_prev): sig.append('балл упал')
        return dict(D=Dd, a=a, o180=o180, s=s, col=col, sig=sig, late=late, over=over, **extra)
    def prev_me(d):                                        # последний конец месяца до дня d
        return max((j for j in me_sc if me_sc.get(j) is not None and M[j] <= f'{(d.replace(day=1) - dt.timedelta(1)):%Y-%m}'), default=iAug)
    wk = None; pre_since = None
    for d in DAYS:
        pts_day0 = pts
        pend = []; grace_d = False
        if pa and DAY_POINTS and not nt and cur != 1 and T != 0:   # 1 балл = 1 день на оплату: каждый день опоздания списывает балл, пока баллов хватает
            y_ = d - dt.timedelta(1); Dy = Dsim(y_)
            late_d = (aging(debits_upto(), y_, Dy)[0] if Dy > 100 else 0) - ((Tcap if Tcap is not None else T) or S['baseDays'])   # опоздание — против июньского срока, как на странице
            if late_d <= 0: gused = 0
            else:
                if late_d < gused: gused = late_d            # оплатил часть: новые дни опоздания снова стоят баллов
                take = min(pts, late_d - gused)
                if take > 0: pend.append(f'−{take}: дни на оплату, опаздывает {late_d} дн.'); pts -= take; gused += take
                grace_d = late_d <= gused                   # «шанс»: клиент жёлтый, срок в понедельник не трогаем
                if not grace_d and gused: out_m.add(f'{d:%Y-%m}')   # защита кончилась — «чёрный список»
        if d.weekday() == 0:                               # понедельник: правило срока и лимита по данным на вчера
            y = d - dt.timedelta(1)
            ip = prev_me(d) if prev_me(d) is not None else iAug
            st = state(y, ip, me_col.get(ip), me_sc.get(ip - 2) if ip - 2 >= 0 else None)
            if st is None: return None   # в этом месяце не оценивался
            if wk: weeks.append(wk)
            one, U = ones(y)
            T_old, cur_old = T, cur
            spent_mon = []; pts_before = pts
            T0m = T or S['baseDays']
            if pa and not ORDER_POINTS and not nt and cur != 1 and T != 0 and 0 < st['a'] - T0m <= 10 and pts >= 10 and d > excused[0]:
                pts -= 10; excused[0] = d + dt.timedelta(6); spent_mon.append(f'−10: извинение, опаздывал {st["a"] - T0m} дн.')
                if block and trend and blocked_real_week.get(d) and not theo[0]:
                    switch(d); spent_mon.append('дальше — как обычно (по тренду)')
                st = dict(st, a=min(st['a'], T0m))           # эту неделю не опаздывает: срок и лимит не режем
            if pa and not ORDER_POINTS and not nt and cur != 1 and T != 0 and st['a'] - T0m > 10 and pts >= 20 and st['a'] <= math.floor(T0m * 1.2):   # до 10 дней — сначала «извинение» за 10
                pts -= 20; T = math.floor(T0m * 1.2); spent_mon.append(f'−20: срок +20% → {T} дн. (опаздывал {st["a"] - T0m} дн.)')
                st = state(y, ip, me_col.get(ip), me_sc.get(ip - 2) if ip - 2 >= 0 else None)
            gw = growth(d - dt.timedelta(1))
            s3w = sales_window(d - dt.timedelta(1), 30)   # покупки за 30 дн. (правило страницы: за 30 дн. ничего не купил — не повышаем)
            if pol == 'B': tw, lw, binfo = limits_b(d, st, one, s3w, use_points, U); gw = None
            else:
                if cur != 1: pre_since = None
                elif pre_since is None: pre_since = d - dt.timedelta(7)
                e_ = d - dt.timedelta(1)                     # возврат с предоплаты: 3 месяца на предоплате, покупки в каждом из трёх месяцев, долга нет
                back_d = (sales_window(e_, 91) / 3 if DAY_POINTS and cur == 1 and not nt and pre_since and (d - pre_since).days >= 91 and st['D'] <= 100
                          and sales_window(e_, 30) > 50 and sales_between(e_ - dt.timedelta(60), e_ - dt.timedelta(30)) > 50
                          and sales_between(e_ - dt.timedelta(91), e_ - dt.timedelta(60)) > 50 else None)
                loyal_d = DAY_POINTS and st['col'] == 2 and all(me_col.get(j) == 2 for j in range(ip - S['loyalM'] + 1, ip + 1))   # зелёный 12 концов месяцев подряд и сейчас
                T, cur, tw, lw = limits(c, (Tcap if Tcap is not None else T), cur, st['a'],   # срок каждую неделю считаем от июньского (не накапливаем урезание), как на странице
                                           st['D'], U, one, st['col'], st['sig'], d, s3w, gw, grace=grace_d, loyal=loyal_d, G=gused if pa and DAY_POINTS else 0,
                                          nc=dict(el=c['el'][ip] or 0, rs=c['rs'][ip] if c['rs'][ip] is not None else 99, rn=c['rn'][ip] or 0, s3m=sales_window(d - dt.timedelta(1), 91) / 3, reg=(c['ac'][ip] or 0) >= S['newM'] or (c['rv'][ip] or 0) >= S['newUsd']) if 'el' in c else None, back=back_d)
                if Tcap is not None and T > Tcap: T = Tcap; tw = f'срок {Tcap} дн. — максимум (как в июне 2026), выше не поднимаем'
                binfo = {}
                end = d - dt.timedelta(1)
                recent_late = pol == 'D' and any(end - dt.timedelta(90) <= check <= end for check in late_checks)
                if recent_late and not nt and cur > 1 and first_mon(d):
                    cap = max(one, up100(st['D']) if st['D'] > 100 else 100)
                    cur = min(cur, cap)
                    lw = f'Просрочка за 90 дней: лимит до текущего долга или обычного заказа ({cap:,.0f} USD)'
                if pol in ('C', 'D') and not recent_late and not nt and cur != 1 and (first_mon(d) or cur_old == 0):
                    closed = [j for j in me_D if M[j] < f'{d:%Y-%m}' or end in MEND and j == MEND[end]]
                    recent = [me_D[j] for j in sorted(closed)[-3:]]
                    sales12 = sales_window(end, 365)
                    prior12 = sales_between(end - dt.timedelta(730), end - dt.timedelta(365))
                    T, cur, tw, lw, binfo = recent_policy(
                        pol, first_mon(d), st, T0m, cur_old, T, cur, tw, lw, one, U, s3w,
                        statistics.mean(recent) if recent else 0, sales12, prior12,
                    )
            if binfo.get('spent'): spent_mon.append(binfo['spent'])
            if T != T_old: Thist.append((d, T))
            wk = dict(binfo=binfo, q=st.get('q'), band=st.get('band'), severe=st.get('severe'), parts=st.get('parts'), g=gw[0] if gw else None, gD=round(gw[1]) if gw else None, tw=tw, lw=lw, s3=round(s3w), U=round(U), one=one, T0w=T_old or S['baseDays'], mon=d, T=T, L=cur, T_was=T_old, L_was=cur_old, pts_start=pts, a=st['a'], D=round(st['D']), col=st['col'], s=st['s'], sig=st['sig'],
                      ok=0, blk=0, blk_sum=0.0, real=0.0, sim=0.0, ass=0.0, spent=spent_mon, earned=0, why=set(), T_mon=T_old, pts_mon=pts_before, blk_real=0.0)
        if pend: wk['spent'] += pend
        # заказы дня: фактические и (если в жизни бот не пускал) предполагаемые
        orders = []
        if sale.get(d, 0) > 0:
            wk['real'] += sale[d]
            if not theo[0]: orders.append((sale[d], False))
        if ASSUME and block and trend and (theo[0] or blocked_real_week.get(mon_of(d))) and ly_day.get(d - dt.timedelta(364), 0) > 0:
            orders.append((round(ly_day[d - dt.timedelta(364)] * trend, 2), True))
        for s_, is_ass in orders:
            ok = True
            if not block and not nt:                         # без блокировки: заказ проходит, только отмечаем, что бот бы не пустил
                Dd = Dsim(d - dt.timedelta(1)) + sum(v for dd, v in adj.items() if dd == d)
                a = aging(debits_upto(), d, Dd)[0] if Dd > 100 else 0
                T0 = T or S['baseDays']
                w_ = ('только предоплата' if (cur == 1 or T == 0) and Dd > 100 else f'опаздывает {a - T0} дн.' if cur != 1 and T != 0 and a > T0 and d > excused[0]
                      else 'лимит' if cur > 1 and Dd + s_ > cur else None)
                if w_: wk['blk_sum'] += s_; wk['blk_real'] += s_; wk['why'].add(w_)
            elif not nt:
                Dd = Dsim(d - dt.timedelta(1)) + sum(v for dd, v in adj.items() if dd == d)
                a = aging(debits_upto(), d, Dd)[0] if Dd > 100 else 0
                T0 = T or S['baseDays']
                if cur == 1 or T == 0:
                    if Dd > 100: ok = False; wk['why'].add('только предоплата')
                else:
                    late = a > T0 and d > excused[0]; over_d = a - T0
                    if late:
                        if pa and not DAY_POINTS and pts >= 10 and over_d <= 10:          # «извинение»: 10 баллов, неделя без опоздания
                            pts -= 10; excused[0] = d + dt.timedelta(6 - d.weekday()); wk['spent'].append(f'−10: извинение, опаздывал {over_d} дн.')
                            if is_ass and not theo[0]:
                                switch(d); wk['spent'].append('дальше — как обычно (по тренду)')
                                Dd = Dsim(d - dt.timedelta(1)) + sum(v for dd, v in adj.items() if dd == d)
                        elif pa and ORDER_POINTS and not DAY_POINTS and pts >= 20 and over_d > 10 and a <= math.floor((T0 + 10) * 1.2):   # 20 баллов: ждёт не дольше (срок + 10 дн.) × 1,2 — заказ проходит, срок не меняется
                            pts -= 20; excused[0] = d + dt.timedelta(6 - d.weekday()); wk['spent'].append(f'−20: большое извинение, опаздывал {over_d} дн. (не дольше {math.floor((T0 + 10) * 1.2)} дн.)')
                        else: ok = False; wk['why'].add(f'опаздывает {over_d} дн.')
                    raise_to = None
                    if ok and cur > 1 and Dd + s_ > cur:
                        r_ = math.floor(cur * 1.2 / 100) * 100
                        if pa and not DAY_POINTS and pts >= 20 and Dd + s_ <= r_: raise_to = r_
                        else: ok = False; wk['why'].add('лимит')
                    if ok and raise_to: pts -= 20; cur = raise_to; wk['spent'].append(f'−20: лимит +20% → ${cur:,.0f}'.replace(',', ' '))
            back = d + dt.timedelta(usual_pay)
            if ok:
                wk['ok'] += 1; wk['sim'] += s_; simsale[d] += s_
                if is_ass:
                    wk['ass'] += s_; assumed[d] += s_; adj[d] += s_; deb_sim[d] = deb_sim.get(d, 0) + s_; adj[back] -= s_
                    if not theo[0]: switch(d); wk['theo'] = True
            else:
                wk['blk'] += 1; wk['blk_sum'] += s_
                if not is_ass:
                    wk['blk_real'] += s_
                    removed[d] += s_; adj[d] -= s_; deb_sim[d] = deb_sim.get(d, 0) - s_
                    for t_, v_ in paid_parts(d, s_).items(): adj[t_] += v_   # настоящие оплаты этой отгрузки — в прогоне их не было
                    if deb_sim[d] <= 0.005: deb_sim.pop(d)
        if pts < pts_day0: used_m.add(f'{d:%Y-%m}')        # сегодня тратил баллы поведения
        if d in MEND:                                      # конец месяца: балл прогона, +5 баллов за ≥ 80
            i = MEND[d]
            st = state(d, i, me_col.get(i - 1), me_sc.get(i - 3))
            me_sc[i], me_col[i], me_a[i] = st['s'], st['col'], st['a']; me_D[i] = max(0.0, Dsim(d)); me_late[i] = bool(st['late'])
            if use_points and math.floor(st['s']) >= 80 and pts < 20 and f'{d:%Y-%m}' not in used_m: pts = min(20, pts + 5); wk['earned'] += 5   # в месяц с тратой +5 не даём
    weeks.append(wk)
    ip = prev_me(TODAY)
    st = state(TODAY, ip, me_col.get(ip), me_sc.get(ip - 2))
    Dend = Dsim(TODAY); o60 = o90 = 0.0; left = Dend if Dend > 100 else 0.0
    for dd, v in reversed(debits_upto()):
        if left <= 0.005: break
        take = min(v, left); left -= take
        if (TODAY - dd).days > 60: o60 += take
        if (TODAY - dd).days > 90: o90 += take
    if left > 0.005: o60 += left; o90 += left
    peak = max(Dsim(m) for m in MONDAYS)
    return dict(pol=pol, ontime=ontime_real, o60=o60, o90=o90, peak=peak, k=k, src=src, T31=_ST.get(c['n'], [None, None])[0], L31=_ST.get(c['n'], [None, None])[1], weeks=weeks, end=dict(T=T, L=cur, pts=pts, **st), usual=usual_pay, trend=trend, theo=theo[0],
                assumed=sum(assumed.values()), removed=sum(removed.values()), sim=sum(simsale.values()),
                real=sum(v for d, v in sale.items() if d >= dt.date(2026, 9, 1)),
                recon=[(str(d), round(real_D[d]), round(CL[k]['d'][i])) for d, i in MEND.items() if CL[k]['d'][i] is not None])

if __name__ == '__main__':
    only = sys.argv[1] if len(sys.argv) > 1 else None
    res = {}
    for k, c in enumerate(CL):
        if c['a'][iAug] is None: continue   # оценивался на 31 августа
        if only and not re.search(only, c['n'], re.I): continue
        res[k] = {(b, p, pol): run(k, p, b, pol) for pol in POLICIES for b in (True, False) for p in (True, False)}
    pickle.dump(res, open(os.path.join(HERE, 'sim.pkl'), 'wb'))
    print('clients', len(res))
