# -*- coding: utf-8 -*-
"""Профиль клиентов САМ ПЛАСТ — готовит данные для страницы.

Что делает:
  1. Берёт историю 1С (сохранённые файлы до ноября 2026) и свежую выгрузку pull_1c.py (с ноября 2026 по сегодня).
  2. Для каждого клиента на конец каждого месяца с января 2024 (и на сегодня) считает простые числа:
     сколько дней ждёт оплаты самая старая неоплаченная отгрузка, долг, прибыль за год,
     тонны за 6 и 3 месяца против тех же месяцев год назад, в скольких месяцах из 12 были покупки.
  3. Кладёт эти числа в страницу «Профиль клиентов.html» (в корне проекта).
Баллы, цвета, сигналы и прогноз считает сама страница — поэтому любую настройку там можно поменять и сразу увидеть итог.
Каждый день сохраняет сегодняшние числа по клиентам в data/live/days (90 дней). С 8 декабря 2026 страница их не показывает
(блок «Что изменилось» убран по просьбе пользователя); дневник оставлен, чтобы его можно было вернуть."""
import os, re, json, glob, calendar, collections, datetime as dt, time
if os.name != 'nt': os.environ['TZ'] = 'Asia/Tashkent'; time.tzset()   # сервер может жить по UTC: даты и время — по Ташкенту
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(HERE)
DATA = os.path.join(SC, 'data'); LIVE = os.path.join(DATA, 'live'); DAYS = os.path.join(LIVE, 'days')
PAGE = os.path.join(SC, 'Профиль клиентов.html')
rows = lambda p: json.load(open(p, encoding='utf-8'))['rows']
META = json.load(open(os.path.join(LIVE, 'meta.json'), encoding='utf-8'))
ASOF = dt.datetime.fromisoformat(META['asof']); LIVE_FROM = META['live_from'][:7]
cards = {r['КодК']: r for r in rows(os.path.join(LIVE, 'cards.json'))}

# ---------- 1. Какие карточки 1С считаем одним клиентом ----------
MANUAL = {
    'Coca-Cola (все юрлица)': ['000000016', '000000892', '000000884', '000000343', '000000485', '000000220'],
    'International Beverages Tashkent (Pepsi)': ['000000012', '000000378'],
    'Hydrolife (все карточки)': ['000000041', '000000324', '000000084', '000000176'],
    'ALVIERO / FABRICCANTE': ['000000284', '000000021'],
}
unit_of = {c: name for name, codes in MANUAL.items() for c in codes}
for c, r in cards.items():                      # группа 1С = один клиент (кроме групп 002 и 003)
    if c not in unit_of:
        unit_of[c] = f"{r['Группа']} (группа)" if r['ГрКод'] and r['ГрКод'] not in ('000000002', '000000003') else r['Имя'].strip()
same = collections.Counter(unit_of[c] for c in cards if unit_of[c] == cards[c]['Имя'].strip())
for c in cards:                                 # одинаковые имена у разных карточек — добавляем код
    if unit_of[c] == cards[c]['Имя'].strip() and same[unit_of[c]] > 1: unit_of[c] = f"{cards[c]['Имя'].strip()} [{c[-4:]}]"
plain = {cards[c]['Имя'].strip(): unit_of[c] for c in cards}
for c in cards:                                 # «(Давальческий)», «(Тара)», «Тара» — к основной карточке
    base = re.sub(r'\s*(\((Давальческий|Тара)\)|Тара)\s*$', '', cards[c]['Имя'].strip(), flags=re.I).strip()
    if base != cards[c]['Имя'].strip() and base in plain: unit_of[c] = plain[base]
    if cards[c]['Имя'].startswith('Olami Kandilho'): unit_of[c] = 'Olami Kandilho (Таджикистан)'
internal = {c for c, r in cards.items() if r['ТипК'] == 'Внутренний'}
# Этих клиентов программа не трогает совсем (решение 11.12.2026): нет ни балла, ни цвета, ни срока, ни лимита, в списках их нет.
# Coca-Cola (все юрлица и «Таджикистан (Coca Cola)»), Pepsi (International Beverages Tashkent), Hydrolife, PET AGRO OIL, PUREMILKY WORKS.
# SAM PLAST KZ в 1С и так «Внутренний». Считаем их как внутренние компании: в расчёт и в места среди клиентов не попадают.
# Один клиент — несколько карточек 1С (решение 16.12.2026). Как узнаём: имя → последние 7 цифр телефона (поле «Телефоны» карточки) → менеджер;
# список отметил пользователь. Только коды карточек; первая — главная (больше всех продаж), имя клиента берём от неё.
# Вместе с карточкой переходит всё, что к ней уже привязано (группа 1С, карточки «Тара» / «Давальческий»).
MERGE = [
    ['000000054', '000000137', '000000328'],
    ['000000174', '000000867'],
    ['000000704', '000000723'],
    ['000000363', '000000661', '000000474'],
    ['000000143', '000000560', '000000561'],
    ['000000497', '000001027'],
    ['000000236', '000000092'],
    ['000000792', '000000858'],
    ['000000821', '000000226', '000000290'],
    ['000000279', '000000013', '000000142'],
    ['000000443', '000000401'],
    ['000000245', '000000390', '000000197'],
    ['000000522', '000000073', '000000748'],
    ['000000080', '000000079', '000000179'],
    ['000000155', '000000230'],
    ['000000732', '000000886'],
    ['000000770', '000000733'],
    ['000000591', '000000007'],
    ['000000227', '000000894'],
    ['000000415', '000000597'],
    ['000000411', '000000456'],
    ['000000418', '000000536'],
    ['000000475', '000000514'],
    ['000000650', '000001016'],
    ['000000427', '000000751'],
    ['000000062', '000000423'],
    ['000000554', '000000569'],
    ['000000613', '000000614'],
    ['000000403', '000000441'],
    ['000000138', '000000216'],
    ['000000144', '000000662'],
    ['000000189', '000000207'],
    ['000000543', '000000570'],
    ['000000852', '000000854'],
    ['000000837', '000000865'],
    ['000000870', '000000585'],
    ['000000820', '000000160'],
    ['000000702', '000000701'],
    ['000000034', '000000033'],
    ['000000439', '000000045', '000000691'],
    ['000000260', '000000100', '000000235', '000000296'],
    ['000000487', '000000320'],
    ['000000896', '000000664', '000000895'],
    ['000000887', '000000880', '000000721', '000000750'],
    ['000000017', '000000087'],
    ['000000047', '000000498'],
    ['000000442', '000000686'],
    ['000000210', '000000833'],
    ['000000133', '000000184'],
    ['000000369', '000000373'],
    ['000000477', '000000725'],
    ['000000094', '000000318', '000000471'],
]
for _codes in MERGE:
    _codes = [c for c in _codes if c in unit_of]
    if len(_codes) < 2: continue
    _tgt = unit_of[_codes[0]]; _old = {unit_of[c] for c in _codes[1:]} - {_tgt}
    for c in unit_of:
        if unit_of[c] in _old: unit_of[c] = _tgt
HANDS_OFF = set(MANUAL['Coca-Cola (все юрлица)'] + MANUAL['International Beverages Tashkent (Pepsi)'] + MANUAL['Hydrolife (все карточки)']) | {'000000285', '000001035', '000000899', '000000690', '000000175', '000000136'}   # последние три — решение 11.12.2026 (на сервере были в data/exclude_cards.json)
internal |= HANDS_OFF & set(cards)
# Ещё исключённые карточки — необязательный файл data/exclude_cards.json (в git не попадает): список кодов карточек 1С или словарь {код: пояснение}.
# Считаются как внутренние: их нет на странице, в Excel, письмах и Telegram.
_exf = os.path.join(DATA, 'exclude_cards.json')
if os.path.exists(_exf):
    _ex = json.load(open(_exf, encoding='utf-8')); _ex = _ex.get('cards', _ex) if isinstance(_ex, dict) else _ex
    EXCL = {str(c) for c in _ex} & set(cards); internal |= EXCL; print('exclude_cards.json:', len(EXCL), 'cards excluded')
# карточки тары: ящики, которые клиент должен вернуть («(Тара)», «Тара» в конце имени; у Coca-Cola — COCA COLA (Ургенч))
TARA = {c for c in cards if re.search(r'(\(Тара\)|Тара)\s*$', cards[c]['Имя'].strip(), flags=re.I)} | {'000000220'}
# срок оплаты и лимит из карточки 1С (правило группы главнее карточки); у кого не проверяем срок
NO_TERM = {'000000016', '000000892', '000000884', '000000343', '000000485', '000000220', '000001035', '000000899'}  # Coca-Cola, PET AGRO, PUREMILKY
def term_of(c):
    r = cards[c]; d = r['ГрДней'] if r.get('ГрДней') else r['Дней']; l = r['ГрЛимит'] if r.get('ГрЛимит') else r['Лимит']
    return int(d or 0), float(l or 0)

# ---------- 2. По месяцам: выручка, себестоимость, тонны, продажи, оплаты, долг ----------
MONTHS = [f'{y}-{m:02d}' for y in range(2023, ASOF.year + 1) for m in range(1, 13) if (y, m) <= (ASOF.year, ASOF.month)]
L = len(MONTHS) - 1                             # последний месяц — текущий, идёт до сегодня
FRAC = min(1.0, (ASOF.day - 1 + ASOF.hour / 24) / calendar.monthrange(ASOF.year, ASOF.month)[1])
YEARS = sorted({int(mo[:4]) for mo in MONTHS if mo < LIVE_FROM})
REV = [r for y in YEARS for r in rows(os.path.join(DATA, f'rev_{y}.json')) if r['Мес'][:7] < LIVE_FROM] + \
      [r for r in rows(os.path.join(LIVE, 'rev.json')) if r['Мес'][:7] >= LIVE_FROM]
AR = [r for y in YEARS for r in rows(os.path.join(DATA, f'ar_{y}.json')) if r['Мес'][:7] < LIVE_FROM] + \
     [r for r in rows(os.path.join(LIVE, 'ar.json')) if r['Мес'][:7] >= LIVE_FROM]
acc = collections.defaultdict(lambda: collections.defaultdict(float))
for r in REV:
    if not r['КодК']: continue
    k = (r['КодК'], r['Мес'][:7]); acc[k]['Выручка'] += r['Выручка']; acc[k]['Себест'] += r['Себест']
    if r['Кат'] in ('Преформа', 'Колпачки', 'Ручка'): acc[k]['Тонн'] += r['Тонн']
OTK = [r for r in rows(os.path.join(DATA, 'otkat.json')) if r['Мес'][:7] < LIVE_FROM] +       [r for r in rows(os.path.join(LIVE, 'otkat.json')) if r['Мес'][:7] >= LIVE_FROM]
for r in OTK:                                   # откат снабженцу (счёт 9400 «Бонус Снабженцу») — вычитаем из прибыли
    if r['КодК']: acc[(r['КодК'], r['Мес'][:7])]['Откат'] += r['Откат']
for r in AR:                                    # счёт 4000: продажи, оплаты, зачёты закупок, корректировки, переоценка
    k = (r['КодК'], r['Мес'][:7]); acc[k]['Продажи'] += r['Продажи']; acc[k]['Оплаты'] += r['Оплаты']
    acc[k]['Движение'] += r['Продажи'] - r['Оплаты'] + r['Поступл'] + r['Корр'] + r['Переоц']
m = pd.DataFrame([{'КодК': k[0], 'Мес': k[1], **v} for k, v in acc.items()])
m = m[m['Мес'].isin(MONTHS) & ~m['КодК'].isin(internal) & m['КодК'].isin(cards)]
full = pd.MultiIndex.from_product([sorted(set(m['КодК']) | {c for c in cards if c not in internal and cards[c]['Ост2024']}), MONTHS], names=['КодК', 'Мес'])
m = m.set_index(['КодК', 'Мес']).reindex(full).fillna(0).reset_index()
mv23 = m[m['Мес'] < '2024-01'].groupby('КодК')['Движение'].sum()
m['Долг'] = m.groupby('КодК')['Движение'].cumsum() + m['КодК'].map(lambda c: cards[c]['Ост2024'] - mv23.get(c, 0))
now = m[m['Мес'] == MONTHS[-1]].set_index('КодК')['Долг']      # сверка: наш долг сегодня = остаток 1С по каждой карточке
bad = [(v, cards[c].get('ОстСейчас', 0)) for c, v in now.items() if abs(v - cards[c].get('ОстСейчас', 0)) > 0.05]
RECON = dict(cards=len(bad), usd=round(sum(abs(v - b) for v, b in bad), 2))
print('reconciliation with 1C balance:', RECON, flush=True)
m['Клиент'] = m['КодК'].map(unit_of)
# Дебиторка по месяцам — вкладка «Дебиторка» (15.12.2026, просьба финансового директора). По карточкам 1С, только закрытые месяцы с января 2024:
# продажи, оплаты (касса и банк), долг (сумма остатков тех, кто должен нам), авансы, «не оплачено больше месяца» = остаток на конец месяца минус отгрузки этого месяца.
# Три набора: uz — организация SAM PLAST; kz — вторая организация базы («Казахстан Сам Пласт», её клиенты в Казахстане); all — вместе.
# Внутренние карточки (в том числе SAM PLAST KZ — иначе продажи посчитались бы дважды) и клиенты «не трогаем» (Coca-Cola, Pepsi, весь Hydrolife…) убраны везде.
def _arm(g, pre=False):
    g = g[g['Мес'] >= '2024-01'].copy()
    if not pre: g['d'] = g['Долг'].clip(lower=0); g['a'] = (-g['Долг']).clip(lower=0); g['o'] = (g['Долг'] - g['Продажи']).clip(lower=0)
    g['n'] = (g['d'] > 1).astype(int); g['no'] = (g['o'] > 1).astype(int)
    t = g.groupby('Мес')[['Продажи', 'Оплаты', 'd', 'a', 'o', 'n', 'no']].sum().reindex([x for x in MONTHS if x >= '2024-01']).fillna(0)
    if FRAC < 1: t = t.iloc[:-1]
    return dict(s=[round(x) for x in t['Продажи']], p=[round(x) for x in t['Оплаты']], d=[round(x) for x in t['d']], a=[round(x) for x in t['a']],
                o=[round(x) for x in t['o']], n=[int(x) for x in t['n']], no=[int(x) for x in t['no']])
_uz = m[['КодК', 'Мес', 'Продажи', 'Оплаты', 'Долг']]
ARM = dict(m=[x for x in MONTHS if x >= '2024-01'][:-1 if FRAC < 1 else None], uz=_arm(_uz))
_kzh = os.path.join(DATA, 'ar_kz_hist.json'); _kzl = os.path.join(LIVE, 'ar_kz.json')
if os.path.exists(_kzh) and os.path.exists(_kzl):
    _h = json.load(open(_kzh, encoding='utf-8'))
    _r = [x for x in _h['rows'] if x['Мес'][:7] < LIVE_FROM] + [x for x in rows(_kzl) if x['Мес'][:7] >= LIVE_FROM]
    _k = pd.DataFrame([x for x in _r if x['КодК'] in cards and x['КодК'] not in internal] or [dict(Мес='2024-01', КодК='-', Продажи=0, Оплаты=0, Движение=0)])
    _k['Мес'] = _k['Мес'].str[:7]
    _mm = [x for x in MONTHS if x >= '2024-01']
    _cs = sorted(set(_k['КодК']) | {c for c in _h['open'] if c in cards and c not in internal})
    _k = _k.groupby(['КодК', 'Мес'])[['Продажи', 'Оплаты', 'Движение']].sum().reindex(pd.MultiIndex.from_product([_cs, _mm], names=['КодК', 'Мес'])).fillna(0).reset_index()
    _k['Долг'] = _k.groupby('КодК')['Движение'].cumsum() + _k['КодК'].map(lambda c: _h['open'].get(c, 0))
    ARM['kz'] = _arm(_k); ARM['all'] = _arm(pd.concat([_uz, _k[['КодК', 'Мес', 'Продажи', 'Оплаты', 'Долг']]], ignore_index=True))
else: print('WARNING: no data/ar_kz_hist.json - the receivables tab shows SAM PLAST only; run pull_daydebt.py once')
# То же в ценах 2024 года (15.12.2026): каждая отгрузка = количество × средняя цена этого товара за 2024 год (сумма продаж ÷ количество по этим же клиентам).
# Товар, которого в 2024 не продавали, — по изменению цен своей группы в том же месяце. Индекс клиента за месяц = выручка ÷ выручка в ценах 2024;
# продажи и оплаты делим на него; долг собираем из последних отгрузок (каждая — по индексу своего месяца); авансы — по общему индексу месяца.
_rih = os.path.join(DATA, 'rev_items_hist.json'); _ril = os.path.join(LIVE, 'rev_items.json')
if 'kz' in ARM and os.path.exists(_rih) and os.path.exists(_ril):
    _H = json.load(open(_rih, encoding='utf-8')); _L = json.load(open(_ril, encoding='utf-8')); _it = {**_H['items'], **_L['items']}
    _R = [r for r in _H['rows'] if r[1] < LIVE_FROM] + [r for r in _L['rows'] if r[1] >= LIVE_FROM]
    _R = [r for r in _R if r[2] in cards and r[2] not in internal]
    _s24 = collections.defaultdict(lambda: [0.0, 0.0])
    for o, mo, c, it, rv, q in _R:
        if mo[:4] == '2024' and q > 0 and rv > 0: _s24[it][0] += rv; _s24[it][1] += q
    P24 = {it: v[0] / v[1] for it, v in _s24.items() if v[1] > 0}
    _g = collections.defaultdict(lambda: [0.0, 0.0]); _mi = collections.defaultdict(lambda: [0.0, 0.0])
    for o, mo, c, it, rv, q in _R:
        if it in P24 and q > 0 and rv > 0:
            for d_ in (_g[((_it.get(it) or ['Прочее'])[0], mo)], _mi[mo]): d_[0] += rv; d_[1] += q * P24[it]
    GI = {k: v[0] / v[1] for k, v in _g.items() if v[1] > 0}; MI = {k: v[0] / v[1] for k, v in _mi.items() if v[1] > 0}
    _cm = collections.defaultdict(lambda: [0.0, 0.0])
    for o, mo, c, it, rv, q in _R:
        v = _cm[(o, c, mo)]; v[0] += rv
        v[1] += q * P24[it] if it in P24 and q > 0 else rv / (GI.get(((_it.get(it) or ['Прочее'])[0], mo)) or MI.get(mo) or 1.0)
    def _idx(o, c, mo):
        v = _cm.get((o, c, mo)); x = v[0] / v[1] if v and v[0] > 0 and v[1] > 0 else None
        return x if x and 0.4 < x < 2.5 else MI.get(mo) or MI.get('2024-01') or 1.0   # нет продаж по товарам или странный индекс — общий индекс месяца
    def _defl(df, o):
        out = []
        for c, g in df.groupby('КодК'):
            g = g.sort_values('Мес'); ms = list(g['Мес']); S = list(g['Продажи']); Pm = list(g['Оплаты']); Dl = list(g['Долг'])
            ix = [_idx(o, c, mo) for mo in ms]
            for i, mo in enumerate(ms):
                if mo < '2024-01': continue
                debt = max(Dl[i], 0.0); left = debt; d24 = 0.0; cur = 0.0; j = i; last = ix[i]
                while left > 0.005 and j >= 0:
                    t = min(max(S[j], 0.0), left); d24 += t / ix[j]; left -= t; last = ix[j]
                    if j == i: cur = t / ix[j]
                    j -= 1
                d24 += left / last
                out.append(dict(Мес=mo, Продажи=S[i] / ix[i], Оплаты=Pm[i] / ix[i], d=d24, a=max(-Dl[i], 0.0) / (MI.get(mo) or 1.0), o=d24 - cur if debt > S[i] else 0.0))
        t = pd.DataFrame(out); t['n'] = (t['d'] > 1).astype(int); t['no'] = (t['o'] > 1).astype(int); return t
    _u24 = _defl(_uz, 'u'); _k24 = _defl(_k[['КодК', 'Мес', 'Продажи', 'Оплаты', 'Долг']], 'k')
    ARM['uz24'] = _arm(_u24, True); ARM['kz24'] = _arm(_k24, True); ARM['all24'] = _arm(pd.concat([_u24, _k24], ignore_index=True), True)
    print('receivables in 2024 prices: items with a 2024 price', len(P24), 'of', len(_it), '| price index Nov 2026', round(MI.get('2026-11', 0), 3), flush=True)
else: print('NOTE: no data/rev_items_hist.json - the receivables tab has no 2024-prices option; run pull_daydebt.py once')
m['ДолгТ'] = np.where(m['КодК'].isin(TARA), m['Долг'], 0.0)
# Тару считаем в штуках, а не в деньгах (решение 11.12.2026): ящик в 1С идёт по залоговой цене TARA_PRICE, поэтому
# штуки = остаток карточки «Тара» ÷ цена. В долг, продажи, оплаты и выручку клиента деньги карточек «Тара» не входят.
TARA_PRICE = 65.0
m.loc[m['КодК'].isin(TARA), ['Выручка', 'Себест', 'Продажи', 'Оплаты']] = 0.0
COLS = ['Выручка', 'Себест', 'Откат', 'Тонн', 'Продажи', 'Оплаты', 'Долг', 'ДолгТ']
um = m.groupby(['Клиент', 'Мес'])[COLS].sum()
card_rev = m.groupby('КодК')['Выручка'].sum()
unit_cards = collections.defaultdict(list)
for c in cards:
    if c not in internal: unit_cards[unit_of[c]].append(c)
def manager(u):                                 # менеджер из самой большой по выручке карточки клиента
    cs = unit_cards[u]; return (cards[max(cs, key=lambda c: card_rev.get(c, 0))]['Менеджер'] or '') if cs else ''
def main_card(u):
    cs = [c for c in unit_cards[u] if c not in TARA] or unit_cards[u]; return max(cs, key=lambda c: card_rev.get(c, 0)) if cs else None

# ---------- 3. Отгрузки по дням и «возраст» неоплаченного долга (FIFO) ----------
deb = collections.defaultdict(lambda: collections.defaultdict(float)); debT = collections.defaultdict(lambda: collections.defaultdict(float))
DEB = [r for i in range(1, 7) for r in rows(os.path.join(SC, 'limit_check', f'deb_{i}.json')) if r['День'][:7] < LIVE_FROM] + \
      [r for r in rows(os.path.join(LIVE, 'deb.json')) if r['День'][:7] >= LIVE_FROM]
for r in DEB:
    if r['Орг'] == 'SAM PLAST' and r['КодК'] in unit_of and r['КодК'] not in internal:
        (debT if r['КодК'] in TARA else deb)[unit_of[r['КодК']]][dt.date.fromisoformat(r['День'][:10])] += r['Дт']
deb = {u: sorted(d.items()) for u, d in deb.items()}; debT = {u: sorted(d.items()) for u, d in debT.items()}
DEB_START = dt.date(2023, 10, 1)
BREAKS = (30, 60, 90, 120, 180, 270, 365)

def aging(u, end, debt, src=None):
    """Оплаты закрывают самые старые отгрузки (FIFO). Возвращает: сколько дней ждёт оплаты самая старая
    неоплаченная отгрузка и сколько долга старше 30, 60, 90, 120, 180, 270, 365 дней. Долг до $100 не считаем."""
    older = [0.0] * len(BREAKS)
    if debt <= 100: return 0, older
    tol = min(100.0, 0.01 * debt); left, oldest = debt, end
    for d, a in reversed([x for x in (deb if src is None else src).get(u, []) if x[0] <= end]):
        if left > tol: oldest = d
        take = min(a, left); left -= take
        for k, b in enumerate(BREAKS):
            if (end - d).days > b: older[k] += take
        if left <= 0.005: break
    if left > 0.005:                            # старше истории отгрузок (до октября 2023)
        if left > tol: oldest = DEB_START
        for k, b in enumerate(BREAKS):
            if (end - DEB_START).days > b: older[k] += left
    return (end - oldest).days, older

# ---------- 4. Числа для страницы: по клиенту на конец каждого месяца с января 2024 и на сегодня ----------
EV = MONTHS.index('2024-01')
def month_end(i):
    y, mo = map(int, MONTHS[i].split('-')); return min(dt.date(y, mo, calendar.monthrange(y, mo)[1]), ASOF.date())
def blend(x, keep_last=False):
    """Текущий месяц не закончен: сдвигаем окна так, чтобы «12 месяцев» и «3 месяца» кончались сегодня."""
    y = FRAC * x + (1 - FRAC) * np.r_[0.0, x[:-1]]
    y[L] = x[L] if keep_last else x[L] + (1 - FRAC) * x[L - 1]
    return y
FIELDS = ['a', 'd', 'o', 'gp', 'ad', 'rv', 'x6', 'y6', 'x3', 'y3', 'ac', 'sp', 's3', 'p3', 'ok', 'tr', 'ta', 'rn', 'el', 'rs']
# a  — дней ждёт оплаты самая старая неоплаченная отгрузка   d  — долг без тары, $   o — долг старше 30/60/90/120/180/270/365 дней
# gp — валовая прибыль за 12 мес   ad — средний долг   rv — выручка за 12 мес   x6/y6 — объём за 6 мес / те же месяцы год назад
# x3/y3 — то же за 3 мес   ac — месяцев с покупками из 12   sp — сколько месяцев клиент с нами (не больше 12)   s3/p3 — куплено/оплачено за 3 мес
# ok — откат снабженцу за 12 мес (уже вычтен из gp)   tr — тара не возвращена, штук (ящиков)   ta — дней не возвращается самая старая тара
# a, d, o, ad, продажи и выручка — без тары: тара — отдельная часть балла и считается в штуках
# Базовые сроки (data/base_terms.json): пока отдел продаж не дал новые, считаем, что срок клиента — как в июне 2026 (история карточек 1С).
# Этот срок — и максимум: хорошему клиенту выше не поднимаем (расти может лимит), опоздавшему урезаем как раньше. Файла нет — срок из 1С на сегодня.
_bt = os.path.join(DATA, 'base_terms.json')
if not os.path.exists(_bt): print('WARNING: data/base_terms.json not found - terms are taken from 1C today, not June 2026; copy the file before behaviour points are used')
BASE_T = json.load(open(_bt, encoding='utf-8')) if os.path.exists(_bt) else None
# Журнал сроков (data/live/term_hist.json, решение 11.12.2026). До 11.12.2026 клиента судим по сроку на июнь 2026. Дальше — по сроку,
# который отдел продаж поставил в карточке 1С ПОСЛЕ этой даты: th — такие изменения [дата, срок] по главной карточке; отгрузку судим
# по сроку, действовавшему в день отгрузки. Срок, который программа сама предложила как наказание за опоздание (он стоит в предложении
# недели и ниже срока-базы), новым условием не считаем: pen — «в 1С сейчас стоит наше урезание» (оплатил — предлагаем вернуть базу).
_thf = os.path.join(LIVE, 'term_hist.json')
TH = json.load(open(_thf, encoding='utf-8')) if os.path.exists(_thf) else {}
if TH.get('v') != 2: TH = dict(v=2, start=str(ASOF.date()), last={}, th={}, pen={}, g0={})   # v2: ключ — клиент (группа карточек), а не главная карточка
_wkd = os.path.join(LIVE, 'weeks'); WKN = collections.defaultdict(set)
for _f in sorted(x for x in (os.listdir(_wkd) if os.path.isdir(_wkd) else []) if x.endswith('.json') and len(x) == 15)[-2:]:   # предложения этой и прошлой недели
    for _mc, _w in json.load(open(os.path.join(_wkd, _f), encoding='utf-8')).items():
        if _w.get('nT') is not None and _w['nT'] < (_w.get('T') or 30): WKN[_mc].add(int(_w['nT']))   # только урезания: новый срок ниже того, что стоял в 1С
def term_journal(u, mc, base, now1):
    """u — клиент, mc — его главная карточка, base — срок на июнь 2026 (для срока группы — срок на день, когда клиента увидели впервые),
    now1 — срок в 1С сегодня. Возвращает (изменения отдела продаж [дата, срок], наше урезание в 1С или None).
    Дата изменения — день, когда программа его увидела (обновление раз в день), а не минута правки в 1С."""
    cur = TH['th'][u][-1][1] if TH['th'].get(u) else base
    prev = TH['last'].get(u)
    if prev is None or prev[0] != mc: TH['last'][u] = [mc, now1]   # первый раз видим клиента или сменилась главная карточка: точка отсчёта, не решение
    elif now1 != prev[1]:
        TH['last'][u] = [mc, now1]
        if now1 == cur: TH['pen'].pop(u, None)                 # вернули срок-базу
        elif now1 in WKN.get(mc, ()) and now1 < (cur or 30): TH['pen'][u] = now1   # внесли урезание из нашего Excel
        else: TH['th'].setdefault(u, []).append([str(ASOF.date()), now1]); TH['pen'].pop(u, None)   # решение отдела продаж
    return TH['th'].get(u, []), TH['pen'].get(u)
# История (вкладка «История», 14.12.2026): долг по дням = остаток на конец прошлого месяца + движения счёта 4000 за дни месяца.
# До LIVE_FROM — data/dd_hist.json (pull_daydebt.py, один раз), дальше — data/live/dd.json (pull_1c.py каждый день).
D0 = DEB_START; dof = lambda d: (d - D0).days
_ddh = os.path.join(DATA, 'dd_hist.json'); HAS_DD = os.path.exists(_ddh) and os.path.exists(os.path.join(LIVE, 'dd.json'))
dmv = collections.defaultdict(lambda: collections.defaultdict(float)); dmvT = collections.defaultdict(lambda: collections.defaultdict(float))
if HAS_DD:
    for r in [x for x in rows(_ddh) if x['День'][:7] < LIVE_FROM] + [x for x in rows(os.path.join(LIVE, 'dd.json')) if x['День'][:7] >= LIVE_FROM]:
        c_ = r['КодК']
        if c_ in unit_of and c_ not in internal and c_ in cards: (dmvT if c_ in TARA else dmv)[unit_of[c_]][dof(dt.date.fromisoformat(r['День'][:10]))] += r['Дв']
else: print('WARNING: no daily debt (data/dd_hist.json) - the history tab is off; run pull_daydebt.py once')
R2 = lambda a: [round(float(x), 2) for x in a]
DDBAD = [0, 0]
clients, quiet = [], []
for u in sorted(set(um.index.get_level_values(0))):
    g = um.loc[u].reindex(MONTHS).fillna(0)
    A = {k: g[k].values.astype(float) for k in COLS}
    B = {k: blend(A[k], k == 'Долг') for k in COLS} if FRAC < 1 else A
    GD = A['Долг'] - A['ДолгТ']; GDb = blend(GD, True) if FRAC < 1 else GD   # долг без тары — для среднего долга
    sold = [k for k in range(len(MONTHS)) if A['Выручка'][k] > 0]
    first = sold[0] if sold else None
    tonnes = A['Тонн'].sum() > 0.5              # объём меряем в тоннах продукции; у кого тонн нет — в долларах выручки
    vol = 'Тонн' if tonnes else 'Выручка'
    mc = main_card(u); tm, lm = term_of(mc) if mc else (0, 0.0)
    grp = (cards[mc]['Группа'] or '') if mc and (cards[mc].get('ГрДней') or cards[mc].get('ГрЛимит')) else ''   # срок/лимит из правила группы 1С
    tm1 = tm                                      # срок в 1С сегодня
    if BASE_T and mc and not grp and mc in BASE_T['terms'] and BASE_T['terms'][mc]['t'] is not None: tm = int(BASE_T['terms'][mc]['t'])
    if tm in (1, 7): tm = 0   # 7 и 1 — коды предоплаты, а не дни (решение 18.12.2026): срок-база «не задан», опоздание судим от 30 дн.
    c = dict(n=u, m=manager(u), t=int(tonnes), tm=tm, tm1=tm1, lm=lm, ht=int(any(x in TARA for x in unit_cards[u])), mc=mc or '', mcn=(cards[mc]['Имя'].strip() if mc else ''), grp=grp, nt=int(any(x in NO_TERM for x in unit_cards[u])), **{f: [] for f in FIELDS})
    if mc and not c['nt']:
        if grp: c['tm'] = tm = int(TH['g0'].setdefault(u, tm))   # срок на группе 1С: истории версий нет — база = срок группы на день, когда клиента увидели впервые
        _th, _pn = term_journal(u, mc, tm, tm1)
        if _th: c['th'] = _th
        if _pn is not None: c['pn'] = _pn
    for i in range(EV, L + 1):
        S = B if i == L else A
        rev12 = S['Выручка'][i - 11:i + 1].sum()
        if rev12 <= 0:                          # за 12 месяцев ничего не купил — в этом месяце не оцениваем
            for f in FIELDS: c[f].append(None)
            continue
        tdebt = A['ДолгТ'][i]; debt = A['Долг'][i] - tdebt          # долг — без тары
        age, older = aging(u, month_end(i), debt)
        tage = aging(u, month_end(i), tdebt, debT)[0]
        span = 12 if first in (None, 0) else min(12, max(1, i - first + 1))
        k6, k3 = min(6, i - 11), min(3, i - 11)
        v = S[vol]
        val = dict(a=age, d=round(debt), o=[round(x) for x in older],
                   gp=round(rev12 - S['Себест'][i - 11:i + 1].sum() - S['Откат'][i - 11:i + 1].sum()), ok=round(S['Откат'][i - 11:i + 1].sum()),
                   tr=max(0, int(round(tdebt / TARA_PRICE))), ta=tage, ad=round(np.clip((GDb if i == L else GD)[i - span + 1:i + 1], 0, None).mean()), rv=round(rev12),
                   x6=round(v[i - k6 + 1:i + 1].sum(), 2), y6=round(v[i - k6 - 11:i - 11].sum(), 2),
                   x3=round(v[i - k3 + 1:i + 1].sum(), 2), y3=round(v[i - k3 - 11:i - 11].sum(), 2),
                   ac=int((S['Выручка'][i - 11:i + 1] > 0).sum()), sp=span,
                   s3=round(S['Продажи'][i - 2:i + 1].sum()), p3=round(S['Оплаты'][i - 2:i + 1].sum()))
        # Новый или вернувшийся клиент (решение 10.12.2026): после перерыва от 6 месяцев без покупок (или с первой покупки) кредит — только
        # после трёх месяцев покупок подряд. rn — сколько месяцев подряд покупает сейчас; rs — месяцев с возвращения (первой покупки);
        # el — 1, если после возвращения уже было три месяца покупок подряд.
        _p = np.asarray(S['Продажи'][:i + 1]) > 50
        _start, _gap, _run, _el, _seen = 0, 0, 0, 0, False
        for _j in range(i + 1):
            if _p[_j]:
                if not _seen or _gap >= 6: _start, _run, _el = _j, 0, 0
                _seen, _gap, _run = True, 0, _run + 1
                if _run >= 3: _el = 1
            else: _gap += 1; _run = 0
        val['rn'], val['el'], val['rs'] = _run, _el, (i - _start if _seen else 0)
        for f in FIELDS: c[f].append(val[f])
    if HAS_DD:   # сырьё для «Истории»: месячные суммы с янв. 2023 и движения по дням (смещение в днях от 01.10.2023)
        c['hx'] = dict(f0=first, R=R2(A['Выручка']), C=R2(A['Себест']), K=R2(A['Откат']), V=[round(float(x), 4) for x in A[vol]], S=R2(A['Продажи']), P=R2(A['Оплаты']),
                       G=R2(GD), T=R2(A['ДолгТ']), sh=[[dof(d), round(x, 2)] for d, x in deb.get(u, [])], st=[[dof(d), round(x, 2)] for d, x in debT.get(u, [])],
                       dm=sorted([k, round(x, 2)] for k, x in dmv[u].items() if abs(x) > 0.004), tm=sorted([k, round(x, 2)] for k, x in dmvT[u].items() if abs(x) > 0.004))
        for i in range(EV, L):   # проверка: сумма движений по дням за месяц = изменение долга за месяц
            y, mo = map(int, MONTHS[i].split('-')); a0, a1 = dof(dt.date(y, mo, 1)), dof(dt.date(y, mo, calendar.monthrange(y, mo)[1]))
            sd = sum(x for k, x in dmv[u].items() if a0 <= k <= a1)
            DDBAD[0] += 1; DDBAD[1] += abs(sd - (GD[i] - GD[i - 1])) > 0.05
    c['s6'] = round(B['Продажи'][L - 5:L + 1].sum())   # продажи за 6 мес по сегодня — для лимита в понедельничном отчёте
    _d6 = [x for d, x in deb.get(u, []) if (ASOF.date() - d).days < 183 and x > 50]   # отгрузки по дням за 6 мес (от $50)
    c['ld'] = min([(ASOF.date() - d).days for d, x in deb.get(u, []) if x > 50], default=9999)   # дней с последней отгрузки (от $50)
    c['sd'] = len(_d6); c['so'] = min(round(float(np.median(_d6))), c['s6']) if _d6 else 0   # сколько дней с отгрузками и обычная (медиана) отгрузка
    if c['a'][-1] is not None: clients.append(c); continue
    debt_now = A['Долг'][L] - A['ДолгТ'][L]
    if not sold and abs(debt_now) < 1: continue   # с 2023 ничего не покупал и ничего не должен
    k = sold[-1] if sold else None
    quiet.append(dict(n=u, m=c['m'], last=MONTHS[k] if sold else None, rev=round(A['Выручка'][max(0, k - 11):k + 1].sum()) if sold else 0,
                      d=round(debt_now)))
    if any(x is not None for x in c['a']): clients.append(c)   # раньше оценивался — история нужна для проверки прогноза
quiet.sort(key=lambda q: (-max(q['d'], 0), -q['rev']))
if HAS_DD: print('daily debt vs month change: checked', DDBAD[0], 'client-months, differences', DDBAD[1], flush=True)
print('scored today', sum(c['a'][-1] is not None for c in clients), '| with history', len(clients), '| no sales in 12 months', len(quiet), flush=True)

# ---------- 5. Дневник: сегодняшние числа по клиентам (на странице не показываются) ----------
os.makedirs(DAYS, exist_ok=True)
day = ASOF.date().isoformat()
json.dump(dict(asof=META['asof'], v={c['n']: [c[f][-1] for f in FIELDS] for c in clients if c['a'][-1] is not None}),
          open(os.path.join(DAYS, day + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
older_days = sorted(p for p in glob.glob(os.path.join(DAYS, '*.json')) if os.path.basename(p)[:10] < day)
for p in older_days[:-90]: os.remove(p)            # храним 90 дней

# ---------- 6. Страница ----------
_tmp = _thf + '.tmp'; json.dump(TH, open(_tmp, 'w', encoding='utf-8'), ensure_ascii=False); os.replace(_tmp, _thf)
data = dict(asof=META['asof'], m0=MONTHS[0], ev=EV, hx=int(HAS_DD), ar=ARM, base=BASE_T['label'] if BASE_T else None, months=MONTHS[EV:], partial=FRAC < 1, recon=RECON, fields=FIELDS, breaks=BREAKS,
            clients=clients, quiet=quiet, built=dt.datetime.now().strftime('%Y-%m-%dT%H:%M:%S'))
js = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
html = open(os.path.join(HERE, 'page.html'), encoding='utf-8').read().replace('/*DATA*/null', js)
tmp = PAGE + '.tmp'; open(tmp, 'w', encoding='utf-8').write(html); os.replace(tmp, PAGE)
print('asof', META['asof'], 'page MB', round(len(html.encode('utf-8')) / 1e6, 2), flush=True)
