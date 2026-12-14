# -*- coding: utf-8 -*-
"""Долг клиентов по дням — для вкладки «История» (любой день с января 2024).

Читает из 1С (OData, только GET) движения счёта 4000 по дням и карточкам и пишет data/dd_hist.json:
строки {День, КодК, Дв} — дебет минус кредит счёта 4000 за день. Вместе с остатком на 01.01.2024 (cards.json, Ост2024)
это даёт долг клиента на любой день. Окна по полмесяца, прочитанные окна лежат в data/live/dd_win (повторный запуск их не читает).
Нужен один раз: история до LIVE_FROM не меняется. Дальше дни берёт ежедневная выгрузка pull_1c.py (поле dmv окон).
    python pull_daydebt.py            — дочитать недостающие окна и собрать файл
    python pull_daydebt.py --rebuild  — только собрать файл из прочитанных окон"""
import os, sys, json, time, calendar, collections, datetime as dt
import pull_1c as P

DATA = P.DATA; WIN = os.path.join(P.LIVE, 'dd_win'); OUT = os.path.join(DATA, 'dd_hist.json')
FROM = dt.date(2024, 1, 1); TO = P.LIVE_FROM - dt.timedelta(days=1)

def windows():
    d = FROM
    while d <= TO:
        last = calendar.monthrange(d.year, d.month)[1]
        e = dt.date(d.year, d.month, 15 if d.day == 1 else last)
        yield d, min(e, TO); d = e + dt.timedelta(days=1)

def pull(d1, d2, org):
    mv = collections.defaultdict(float); n = 0
    e = (f"{P.REG}/RecordsWithExtDimensions(StartPeriod=datetime'{d1}T00:00:00',EndPeriod=datetime'{d2}T23:59:59',"
         f"Condition='AccountDr_Key eq guid''{P.A4}'' or AccountCr_Key eq guid''{P.A4}''')")
    for x in P.get(e, {}, timeout=900):
        n += 1
        if x.get('Active') is False or x.get('Организация_Key') != org: continue
        day, s = x['Period'][:10], x['Сумма'] or 0
        if x['AccountDr_Key'] == P.A4 and 'Контрагенты' in (x.get('ExtDimensionDr1_Type') or ''): mv[(day, x['ExtDimensionDr1'])] += s
        if x['AccountCr_Key'] == P.A4 and 'Контрагенты' in (x.get('ExtDimensionCr1_Type') or ''): mv[(day, x['ExtDimensionCr1'])] -= s
    return dict(dmv=[[*k, v] for k, v in mv.items()], n=n, to=str(d2))

def main():
    os.makedirs(WIN, exist_ok=True); t0 = time.time()
    if '--rebuild' not in sys.argv:
        org = next(k for k, v in P.cat('Catalog_Организации').items() if v['Description'] == 'SAM PLAST')
        for d1, d2 in windows():
            f = os.path.join(WIN, f'{d1}.json')
            if os.path.exists(f): continue
            w = pull(d1, d2, org); json.dump(w, open(f, 'w', encoding='utf-8'))
            print(f'  {d1}..{d2}: {w["n"]} records, {time.time() - t0:.0f} s', flush=True)
    K = P.cat('Catalog_Контрагенты'); code = lambda ref: (K.get(ref) or {}).get('Code')
    mv = collections.defaultdict(float)
    for d1, d2 in windows():
        f = os.path.join(WIN, f'{d1}.json')
        if not os.path.exists(f): sys.exit(f'СТОП: нет окна {d1} — запустите без --rebuild')
        for day, cl, s in json.load(open(f, encoding='utf-8'))['dmv']: mv[(day, code(cl))] += s
    rows = [dict(День=d, КодК=c, Дв=round(s, 2)) for (d, c), s in sorted(mv.items(), key=str) if c and abs(s) > 0.004]
    json.dump(dict(rows=rows, row_count=len(rows), to=str(TO)), open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    print('dd_hist.json:', len(rows), 'rows', f'{time.time() - t0:.0f} s', flush=True)

if __name__ == '__main__':
    main()
