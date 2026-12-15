# -*- coding: utf-8 -*-
"""Reads 1C (base samplast) through OData and writes the live part of the scorecard data:
    data/live/rev.json, ar.json, deb.json  - the same rows as rev_YYYY / ar_YYYY / deb_N, from LIVE_FROM to now
    data/live/dd.json                      - net movement of account 4000 by day and card (history tab; before LIVE_FROM: data/dd_hist.json)
    data/live/cards.json                   - client cards as they are now (+ balance now, + frozen Ост2024/Ост2026)
    data/live/meta.json                    - when the data was read
Read-only: only GET requests through _odata.q. The login is in _1c_secret.env next to _odata.py (never in git).
History before LIVE_FROM stays in the saved yearly files."""
import os, sys, json, time, calendar, collections, datetime as dt
if os.name != 'nt': os.environ['TZ'] = 'Asia/Tashkent'; time.tzset()   # сервер может жить по UTC: даты и время — по Ташкенту
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(HERE)
DATA = os.path.join(SC, 'data'); LIVE = os.path.join(DATA, 'live'); WIN = os.path.join(LIVE, 'win')
os.makedirs(WIN, exist_ok=True)
# _odata.py лежит рядом; логин — в _1c_secret.env рядом с ним (в репозиторий не входит).
# На этом ПК логин лежит в другом проекте — тогда берём оттуда.
_OLD = r'D:\SIYOB\SamPlast\Proactive\last task'
_OWN = os.path.exists(os.path.join(HERE, '_1c_secret.env')) or os.path.exists(os.path.join(HERE, '_1c_env_path.txt')) or os.environ.get('ONEC_ENV_FILE') or os.environ.get('ONEC_PASSWORD')
sys.path.insert(0, HERE if _OWN or not os.path.exists(_OLD) else _OLD)
from _odata import q

LIVE_FROM = dt.date(2026, 11, 1)
ACC = json.load(open(os.path.join(DATA, 'accounts.json')))
A4, A90, A91, A99, A94 = ACC['4000'], ACC['9000'], ACC['9100'], ACC['9900'], ACC['9400']
BONUS = '40281cd4-3709-11ec-8cbe-d89d671a9922'   # субконто 2 счёта 9400 «Бонус Снабженцу» = откат
REG = 'AccountingRegister_РегистрБухгалтерии'
NULL = '00000000-0000-0000-0000-000000000000'

def get(entity, params=None, timeout=600):
    for att in range(4):
        try: return q(entity, params or {}, timeout=timeout)
        except Exception as ex:
            if att == 3: raise
            print('  retry', entity[:60], str(ex)[:80], flush=True); time.sleep(10 * (att + 1))

def cat(name, fields=None):
    out, skip = {}, 0
    while True:
        p = {'$top': '5000', '$skip': str(skip), '$orderby': 'Ref_Key'}
        r = get(name, p)
        for x in r: out[x['Ref_Key']] = x
        if len(r) < 5000: return out
        skip += 5000

def rtype(x): return (x.get('Recorder_Type') or '').replace('StandardODATA.Document_', '')
PAY = ('ДДС_ДвиженияКассы', 'ДДС_ВыпискаБанка')
def kind(rt):
    return 'П' if rt == 'Номенклатура_Реализация' else 'О' if rt in PAY else 'В' if rt == 'Номенклатура_Поступление' \
        else 'З' if rt == 'Регламент_ЗакрытиеМесяца' else 'К'

def pull_window(d1, d2, org):
    """One window -> aggregated movements keyed by 1C references."""
    rev = collections.defaultdict(lambda: [0.0, 0.0, 0.0])      # (month, client, item) -> revenue, cost, qty credited
    ar = collections.defaultdict(float)                         # (month, client, kind) -> Dr - Cr
    deb = collections.defaultdict(float)                        # (day, client) -> Dr 4000 not from 4000
    dmv = collections.defaultdict(float)                        # (day, client) -> Dr - Cr 4000 (долг по дням — вкладка «История»)
    bon = collections.defaultdict(float); buyer = {}             # sale document -> otkat; sale document -> client
    ar2 = collections.defaultdict(float)                        # другая организация базы (Казахстан): (month, client, kind) -> Dr - Cr 4000
    ri = collections.defaultdict(lambda: [0.0, 0.0])            # продажи по товарам, обе организации: (u|k, month, client, item) -> revenue, qty (цены 2024 во вкладке «Дебиторка»)
    n = 0
    for acc in (A4, A90, A91, A94):
        e = (f"{REG}/RecordsWithExtDimensions(StartPeriod=datetime'{d1}T00:00:00',EndPeriod=datetime'{d2}T23:59:59',"
             f"Condition='AccountDr_Key eq guid''{acc}'' or AccountCr_Key eq guid''{acc}''')")
        r = get(e, {}, timeout=900); n += len(r)
        for x in r:
            if x.get('Active') is False: continue
            if acc == A90:   # счёт 9000 по товарам — для обеих организаций
                _o = 'u' if x.get('Организация_Key') == org else 'k'; _s = x['Сумма'] or 0; _m = x['Period'][:7]
                if x['AccountCr_Key'] == A90 and x['AccountDr_Key'] != A99:
                    _v = ri[(_o, _m, x.get('ExtDimensionCr2') or '', x.get('ExtDimensionCr3') or '')]; _v[0] += _s; _v[1] += x.get('КоличествоCr') or 0
                if x['AccountDr_Key'] == A90 and x['AccountCr_Key'] != A99: ri[(_o, _m, x.get('ExtDimensionDr2') or '', x.get('ExtDimensionDr3') or '')][0] -= _s
            if x.get('Организация_Key') != org:
                if acc == A4:   # вкладка «Дебиторка»: клиенты второй организации
                    k2, s2, mo2 = kind(rtype(x)), x['Сумма'] or 0, x['Period'][:7]
                    if x['AccountDr_Key'] == A4 and 'Контрагенты' in (x.get('ExtDimensionDr1_Type') or ''): ar2[(mo2, x['ExtDimensionDr1'], k2)] += s2
                    if x['AccountCr_Key'] == A4 and 'Контрагенты' in (x.get('ExtDimensionCr1_Type') or ''): ar2[(mo2, x['ExtDimensionCr1'], k2)] -= s2
                continue
            mo, day, s = x['Period'][:7], x['Period'][:10], x['Сумма'] or 0
            dr, cr = x['AccountDr_Key'], x['AccountCr_Key']
            if acc == A4:
                k = kind(rtype(x))
                if dr == A4 and 'Контрагенты' in (x.get('ExtDimensionDr1_Type') or ''):
                    ar[(mo, x['ExtDimensionDr1'], k)] += s; dmv[(day, x['ExtDimensionDr1'])] += s
                    if cr != A4: deb[(day, x['ExtDimensionDr1'])] += s
                    if k == 'П': buyer[x['Recorder']] = x['ExtDimensionDr1']
                if cr == A4 and 'Контрагенты' in (x.get('ExtDimensionCr1_Type') or ''):
                    ar[(mo, x['ExtDimensionCr1'], k)] -= s; dmv[(day, x['ExtDimensionCr1'])] -= s
            elif acc == A90:
                if cr == A90 and dr != A99:
                    v = rev[(mo, x.get('ExtDimensionCr2') or '', x.get('ExtDimensionCr3') or '')]; v[0] += s; v[2] += x.get('КоличествоCr') or 0
                if dr == A90 and cr != A99:
                    rev[(mo, x.get('ExtDimensionDr2') or '', x.get('ExtDimensionDr3') or '')][0] -= s
            elif acc == A94:
                if dr == A94 and rtype(x) == 'Номенклатура_Реализация' and x.get('ExtDimensionDr2') == BONUS:
                    bon[(mo, x['Recorder'])] += s
            else:
                if dr == A91 and cr != A99: rev[(mo, x.get('ExtDimensionDr2') or '', x.get('ExtDimensionDr3') or '')][1] += s
                if cr == A91 and dr != A99: rev[(mo, x.get('ExtDimensionCr2') or '', x.get('ExtDimensionCr3') or '')][1] -= s
    otk = collections.defaultdict(float)
    for (mo, rec), s in bon.items(): otk[(mo, buyer.get(rec, ''))] += s
    return dict(rev=[[*k, *v] for k, v in rev.items()], ar=[[*k, v] for k, v in ar.items()], deb=[[*k, v] for k, v in deb.items()],
                otk=[[*k, v] for k, v in otk.items()], dmv=[[*k, v] for k, v in dmv.items()], ar2=[[*k, v] for k, v in ar2.items()], ri=[[*k, *v] for k, v in ri.items()], n=n)

def windows(today):
    d = LIVE_FROM
    while d <= today:
        last = calendar.monthrange(d.year, d.month)[1]
        e = dt.date(d.year, d.month, 15 if d.day == 1 else last)
        yield d, min(e, today)
        d = e + dt.timedelta(days=1)

def main():
    now = dt.datetime.now(); today = now.date(); t0 = time.time()
    orgs = cat('Catalog_Организации'); org = next(k for k, v in orgs.items() if v['Description'] == 'SAM PLAST')
    # movements: closed windows older than the previous month come from the cache, the rest is read again
    keep_before = (today.replace(day=1) - dt.timedelta(days=1)).replace(day=1)
    W = []
    for d1, d2 in windows(today):
        f = os.path.join(WIN, f'{d1}.json')
        if d2 < keep_before and os.path.exists(f):
            w = json.load(open(f, encoding='utf-8'))
            if 'dmv' in w and 'ar2' in w and 'ri' in w: W.append(w); continue
        w = pull_window(d1, d2, org); w['to'] = str(d2)
        json.dump(w, open(f, 'w', encoding='utf-8')); W.append(w)
        print(f'  {d1}..{d2}: {w["n"]} records', flush=True)
    # catalogs
    K = cat('Catalog_Контрагенты'); G = cat('Catalog_ГруппаКонтрагентов'); N = cat('Catalog_Номенклатура')
    VN = cat('Catalog_ВидыНоменклатуры'); GN = cat('Catalog_ГруппыНоменклатуры'); ED = cat('Catalog_ЕдиницаИзмерения')
    people = {}
    for nm in ('Catalog_Сотрудники', 'Catalog_Пользователи'):
        try: people.update({k: v['Description'] for k, v in cat(nm).items()})
        except Exception as ex: print('  no', nm, str(ex)[:60])
    name = lambda d, k: (d.get(k) or {}).get('Description', '') if k and k != NULL else ''
    def category(item):
        it = N.get(item)
        if not it: return 'Прочее', 0.0, ''
        g, v, u = name(GN, it.get('ГруппаНоменклатуры_Key')), name(VN, it.get('ВидНоменклатуры_Key')), name(ED, it.get('ЕдиницаИзмерения_Key'))
        c = ('Преформа' if v == 'Преформа' else 'Ручка' if v == 'Ручка' else 'Колпачки') if g == 'Продукция' else 'Сырье' if g == 'Сырье' else 'Прочее'
        return c, float(it.get('Вес') or 0), u
    code = lambda ref: (K.get(ref) or {}).get('Code')
    rev = collections.defaultdict(lambda: [0.0, 0.0, 0.0]); ar = collections.defaultdict(lambda: collections.defaultdict(float)); deb = collections.defaultdict(float); otk = collections.defaultdict(float); dmv = collections.defaultdict(float); kz = collections.defaultdict(lambda: collections.defaultdict(float))
    for w in W:
        for mo, cl, item, r, c, qty in w['rev']:
            ct, wt, u = category(item); v = rev[(mo, code(cl), ct)]
            v[0] += r; v[1] += c; v[2] += qty * wt / 1e6 if u == 'шт' else qty / 1000 if u == 'кг' else 0
        for mo, cl, k, s in w['ar']: ar[(mo, code(cl))][k] += s
        for day, cl, s in w['deb']: deb[(day, code(cl))] += s
        for mo, cl, s in w.get('otk', []): otk[(mo, code(cl) or '')] += s
        for day, cl, s in w.get('dmv', []): dmv[(day, code(cl))] += s
        for mo, cl, k, s in w.get('ar2', []): kz[(mo, code(cl))][k] += s
    R = lambda x: round(x, 2)
    rows = lambda x: dict(rows=x, row_count=len(x))
    json.dump(rows([dict(Мес=mo + '-01T00:00:00', КодК=c, Кат=ct, Выручка=R(v[0]), Себест=R(v[1]), Тонн=round(v[2], 6)) for (mo, c, ct), v in sorted(rev.items(), key=str)]),
              open(os.path.join(LIVE, 'rev.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(rows([dict(Мес=mo + '-01T00:00:00', КодК=c, Продажи=R(v['П']), Оплаты=R(-v['О']), Поступл=R(v['В']), Корр=R(v['К']), Переоц=R(v['З']))
                    for (mo, c), v in sorted(ar.items(), key=str) if c]), open(os.path.join(LIVE, 'ar.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(rows([dict(Орг='SAM PLAST', КодК=c, День=day + 'T00:00:00', Дт=R(s)) for (day, c), s in sorted(deb.items(), key=str) if c and s > 0]),
              open(os.path.join(LIVE, 'deb.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(rows([dict(Мес=mo + '-01T00:00:00', КодК=c, Откат=R(s)) for (mo, c), s in sorted(otk.items()) if s]),
              open(os.path.join(LIVE, 'otkat.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(rows([dict(День=day, КодК=c, Дв=R(s)) for (day, c), s in sorted(dmv.items(), key=str) if c and abs(s) > 0.004]),
              open(os.path.join(LIVE, 'dd.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(rows([dict(Мес=mo, КодК=c, Продажи=R(v['П']), Оплаты=R(-v['О']), Движение=R(sum(v.values()))) for (mo, c), v in sorted(kz.items(), key=str) if c]),
              open(os.path.join(LIVE, 'ar_kz.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    ri = collections.defaultdict(lambda: [0.0, 0.0])
    for w in W:
        for o, mo, cl, item, r, qty in w.get('ri', []):
            if code(cl): v = ri[(o, mo, code(cl), item)]; v[0] += r; v[1] += qty
    json.dump(dict(rows=[[*k, R(v[0]), round(v[1], 3)] for k, v in sorted(ri.items()) if abs(v[0]) > 0.004 or v[1]],
                   items={it: [category(it)[0], (N.get(it) or {}).get('Description', '')] for it in sorted({k[3] for k in ri})}),
              open(os.path.join(LIVE, 'rev_items.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    # balance now and client cards
    bal = collections.defaultdict(float)
    end = (today + dt.timedelta(days=1)).isoformat()
    for x in get(f"{REG}/Balance(Period=datetime'{end}T00:00:00',AccountCondition='Account_Key eq guid''{A4}''')", {}, timeout=600):
        if x.get('Организация_Key') == org: bal[x['ExtDimension1']] += x['СуммаBalance'] or 0
    frozen = {r['КодК']: r for r in json.load(open(os.path.join(DATA, 'cards.json'), encoding='utf-8'))['rows']}
    num = lambda v: float(v or 0)
    cards = []
    for ref, k in K.items():
        g = G.get(k.get('ГруппаКонтрагента_Key')); fz = frozen.get(k['Code'], {})
        cards.append(dict(КодК=k['Code'], Имя=k['Description'], Папка=name(K, k.get('Parent_Key')), ТипК=k.get('ТипКонтрагента') or '',
                          ГрКод=g['Code'] if g else None, Группа=g['Description'] if g else None,
                          ГрДней=num(g.get('ДолгДней')) if g else None, ГрЛимит=num(g.get('ЛимитДолга')) if g else None,
                          Дней=num(k.get('ДолгДней')), Лимит=num(k.get('ЛимитДолга')), НеПров=bool(k.get('НеПроверятьЛимит')),
                          Менеджер=people.get(k.get('Менеджер_Key'), '') or name(K, k.get('Менеджер_Key')) or fz.get('Менеджер') or '',   # менеджер в 1С — тоже карточка «Контрагенты» ЭтоГр=bool(k.get('IsFolder')),
                          Ост2024=fz.get('Ост2024', 0), Ост2026=fz.get('Ост2026', 0), ОстСейчас=R(bal.get(ref, 0))))
    json.dump(rows(cards), open(os.path.join(LIVE, 'cards.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    meta = dict(asof=now.strftime('%Y-%m-%dT%H:%M:%S'), live_from=str(LIVE_FROM), records=sum(w['n'] for w in W), cards=len(cards),
                seconds=round(time.time() - t0, 1), source='OData w1c.siyob.uz/samplast')
    json.dump(meta, open(os.path.join(LIVE, 'meta.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('pulled', meta, flush=True)

if __name__ == '__main__':
    main()
