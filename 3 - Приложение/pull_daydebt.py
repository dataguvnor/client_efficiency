# -*- coding: utf-8 -*-
"""Долг клиентов по дням — для вкладки «История» (любой день с января 2024).

Читает из 1С (OData, только GET) движения счёта 4000 по дням и карточкам и пишет data/dd_hist.json:
строки {День, КодК, Дв} — дебет минус кредит счёта 4000 за день. Вместе с остатком на 01.01.2024 (cards.json, Ост2024)
это даёт долг клиента на любой день. Окна по полмесяца, прочитанные окна лежат в data/live/dd_win (повторный запуск их не читает).
Заодно пишет data/ar_kz_hist.json — продажи, оплаты и движение по месяцам у второй организации базы («Казахстан Сам Пласт») и её остатки на 01.01.2024.
Нужен один раз: история до LIVE_FROM не меняется. Дальше дни берёт ежедневная выгрузка pull_1c.py (поле dmv окон).
    python pull_daydebt.py            — дочитать недостающие окна и собрать файл
    python pull_daydebt.py --rebuild  — только собрать файл из прочитанных окон"""
import os, sys, json, time, calendar, collections, datetime as dt
import pull_1c as P

DATA = P.DATA; WIN = os.path.join(P.LIVE, 'dd_win'); OUT = os.path.join(DATA, 'dd_hist.json'); OUT2 = os.path.join(DATA, 'ar_kz_hist.json')
FROM = dt.date(2024, 1, 1); TO = P.LIVE_FROM - dt.timedelta(days=1)

def windows():
    d = FROM
    while d <= TO:
        last = calendar.monthrange(d.year, d.month)[1]
        e = dt.date(d.year, d.month, 15 if d.day == 1 else last)
        yield d, min(e, TO); d = e + dt.timedelta(days=1)

def pull(d1, d2, org):
    mv = collections.defaultdict(float); n = 0
    ar2 = collections.defaultdict(float)   # другие организации базы (Казахстан): (месяц, карточка, вид) -> Дт − Кт счёта 4000
    e = (f"{P.REG}/RecordsWithExtDimensions(StartPeriod=datetime'{d1}T00:00:00',EndPeriod=datetime'{d2}T23:59:59',"
         f"Condition='AccountDr_Key eq guid''{P.A4}'' or AccountCr_Key eq guid''{P.A4}''')")
    for x in P.get(e, {}, timeout=900):
        n += 1
        if x.get('Active') is False: continue
        day, s = x['Period'][:10], x['Сумма'] or 0
        if x.get('Организация_Key') != org:
            k = P.kind(P.rtype(x)); mo = day[:7]
            if x['AccountDr_Key'] == P.A4 and 'Контрагенты' in (x.get('ExtDimensionDr1_Type') or ''): ar2[(mo, x['ExtDimensionDr1'], k)] += s
            if x['AccountCr_Key'] == P.A4 and 'Контрагенты' in (x.get('ExtDimensionCr1_Type') or ''): ar2[(mo, x['ExtDimensionCr1'], k)] -= s
            continue
        if x['AccountDr_Key'] == P.A4 and 'Контрагенты' in (x.get('ExtDimensionDr1_Type') or ''): mv[(day, x['ExtDimensionDr1'])] += s
        if x['AccountCr_Key'] == P.A4 and 'Контрагенты' in (x.get('ExtDimensionCr1_Type') or ''): mv[(day, x['ExtDimensionCr1'])] -= s
    return dict(dmv=[[*k, v] for k, v in mv.items()], ar2=[[*k, v] for k, v in ar2.items()], n=n, to=str(d2))

def main():
    os.makedirs(WIN, exist_ok=True); t0 = time.time()
    org0 = org = next(k for k, v in P.cat('Catalog_Организации').items() if v['Description'] == 'SAM PLAST')
    if '--rebuild' not in sys.argv:
        for d1, d2 in windows():
            f = os.path.join(WIN, f'{d1}.json')
            if os.path.exists(f) and 'ar2' in json.load(open(f, encoding='utf-8')): continue
            w = pull(d1, d2, org); json.dump(w, open(f, 'w', encoding='utf-8'))
            print(f'  {d1}..{d2}: {w["n"]} records, {time.time() - t0:.0f} s', flush=True)
    K = P.cat('Catalog_Контрагенты'); code = lambda ref: (K.get(ref) or {}).get('Code')
    mv = collections.defaultdict(float); kz = collections.defaultdict(lambda: collections.defaultdict(float))
    for d1, d2 in windows():
        f = os.path.join(WIN, f'{d1}.json')
        if not os.path.exists(f): sys.exit(f'СТОП: нет окна {d1} — запустите без --rebuild')
        w = json.load(open(f, encoding='utf-8'))
        for day, cl, s in w['dmv']: mv[(day, code(cl))] += s
        for mo, cl, k, s in w.get('ar2', []): kz[(mo, code(cl))][k] += s
    rows = [dict(День=d, КодК=c, Дв=round(s, 2)) for (d, c), s in sorted(mv.items(), key=str) if c and abs(s) > 0.004]
    json.dump(dict(rows=rows, row_count=len(rows), to=str(TO)), open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    print('dd_hist.json:', len(rows), 'rows', f'{time.time() - t0:.0f} s', flush=True)
    # вторая организация: остаток на 01.01.2024 по карточкам + месяцы до LIVE_FROM (вкладка «Дебиторка», переключатель «Казахстан»)
    opn = collections.defaultdict(float)
    if '--rebuild' not in sys.argv or not os.path.exists(OUT2):
        for x in P.get(f"{P.REG}/Balance(Period=datetime'{FROM}T00:00:00',AccountCondition='Account_Key eq guid''{P.A4}''')", {}, timeout=900):
            if x.get('Организация_Key') != org0 and code(x['ExtDimension1']): opn[code(x['ExtDimension1'])] += x['СуммаBalance'] or 0
    else: opn.update(json.load(open(OUT2, encoding='utf-8'))['open'])
    r2 = [dict(Мес=mo, КодК=c, Продажи=round(v['П'], 2), Оплаты=round(-v['О'], 2), Движение=round(sum(v.values()), 2)) for (mo, c), v in sorted(kz.items(), key=str) if c]
    json.dump(dict(rows=r2, row_count=len(r2), open={c: round(v, 2) for c, v in opn.items() if abs(v) > 0.004}), open(OUT2, 'w', encoding='utf-8'), ensure_ascii=False)
    print('ar_kz_hist.json:', len(r2), 'rows, opening balances', len(opn), flush=True)

if __name__ == '__main__':
    main()
