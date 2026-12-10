"""Read-only: daily Dr-Cr on account 4000 per client card, 1 Sep .. today (GET via the app's _odata)."""
import sys, os, json, collections, datetime as dt
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP); os.chdir(APP)
import pull_1c as P
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'daily4000.json')
orgs = P.cat('Catalog_Организации'); org = next(k for k, v in orgs.items() if v['Description'] == 'SAM PLAST')
K = P.cat('Catalog_Контрагенты'); code = lambda r: (K.get(r) or {}).get('Code')
wins = [('2026-09-01','2026-09-15'),('2026-09-16','2026-09-30'),('2026-10-01','2026-10-15'),('2026-10-16','2026-10-31'),
        ('2026-11-01','2026-11-15'),('2026-11-16','2026-11-30'),('2026-12-01','2026-12-15')]
net = collections.defaultdict(float); dbt = collections.defaultdict(float); pay = collections.defaultdict(float); sale = collections.defaultdict(float)
for d1, d2 in wins:
    e = (f"{P.REG}/RecordsWithExtDimensions(StartPeriod=datetime'{d1}T00:00:00',EndPeriod=datetime'{d2}T23:59:59',"
         f"Condition='AccountDr_Key eq guid''{P.A4}'' or AccountCr_Key eq guid''{P.A4}''')")
    r = P.get(e, {}, timeout=900); n = 0
    for x in r:
        if x.get('Active') is False or x.get('Организация_Key') != org: continue
        day, s = x['Period'][:10], x['Сумма'] or 0; dr, cr = x['AccountDr_Key'], x['AccountCr_Key']; k = P.kind(P.rtype(x))
        if dr == P.A4 and 'Контрагенты' in (x.get('ExtDimensionDr1_Type') or ''):
            c = code(x['ExtDimensionDr1']); net[(day, c)] += s; n += 1
            if cr != P.A4: dbt[(day, c)] += s
            if k == 'П': sale[(day, c)] += s
        if cr == P.A4 and 'Контрагенты' in (x.get('ExtDimensionCr1_Type') or ''):
            c = code(x['ExtDimensionCr1']); net[(day, c)] -= s; n += 1
            if k == 'О': pay[(day, c)] += s
    print(d1, d2, len(r), 'records', n, 'client lines', flush=True)
json.dump(dict(net=[[d, c, round(v, 2)] for (d, c), v in net.items()], deb=[[d, c, round(v, 2)] for (d, c), v in dbt.items()],
               pay=[[d, c, round(v, 2)] for (d, c), v in pay.items()], sale=[[d, c, round(v, 2)] for (d, c), v in sale.items()]), open(OUT, 'w', encoding='utf-8'))
print('saved', OUT)
