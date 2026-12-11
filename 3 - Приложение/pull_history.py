# -*- coding: utf-8 -*-
"""История до ноября 2026 из 1С (OData, только чтение) — вместо архива «Профиль клиентов — данные для сервера.zip».
Пишет те же файлы, которые раньше приходили в архиве:
    data/rev_2023..2026.json, data/ar_2023..2026.json, data/otkat.json   — выручка, себестоимость, тонны; движения счёта 4000; откат
    data/cards.json                                                        — остаток счёта 4000 по карточкам на 01.01.2024 и 01.01.2026
    limit_check/deb_1.json (deb_2..6 пустые)                               — отгрузки по дням с октября 2023
Запуск:  python pull_history.py            — только если файлов истории ещё нет (готовые не трогает)
         python pull_history.py --out ПАПКА — записать в другую папку (для сверки с готовыми файлами)
         python pull_history.py --force     — прочитать 1С заново и перезаписать готовые файлы
         python pull_history.py --rebuild   — перезаписать готовые файлы из уже прочитанных окон (1С читается только для справочников)
Занимает около получаса: 46 месяцев по полмесяца. Прочитанные окна лежат в data/live/hist_win — повторный запуск продолжает с места остановки.
Логин 1С — тот же, что у ежедневной выгрузки (pull_1c.py)."""
import os, sys, json, time, calendar, collections, datetime as dt
import pull_1c as P
HIST_FROM = dt.date(2023, 1, 1); DEB_FROM = '2023-10-01'      # отгрузки по дням нужны с октября 2023 (score.py: DEB_START)
END = P.LIVE_FROM - dt.timedelta(days=1)
WIN = os.path.join(P.LIVE, 'hist_win'); os.makedirs(WIN, exist_ok=True)
args = sys.argv[1:]
OUT = os.path.abspath(args[args.index('--out') + 1]) if '--out' in args else P.SC
D_OUT = os.path.join(OUT, 'data'); L_OUT = os.path.join(OUT, 'limit_check')
need = [os.path.join(D_OUT, 'cards.json'), os.path.join(L_OUT, 'deb_1.json')]

def windows():
    d = HIST_FROM
    while d <= END:
        last = calendar.monthrange(d.year, d.month)[1]
        e = dt.date(d.year, d.month, 15 if d.day == 1 else last)
        yield d, min(e, END)
        d = e + dt.timedelta(days=1)

def balance(org, day):
    """Остаток счёта 4000 по карточкам на начало дня day."""
    out = collections.defaultdict(float)
    for x in P.get(f"{P.REG}/Balance(Period=datetime'{day}T00:00:00',AccountCondition='Account_Key eq guid''{P.A4}''')", {}, timeout=900):
        if x.get('Организация_Key') == org: out[x['ExtDimension1']] += x['СуммаBalance'] or 0
    return out

def main():
    if all(os.path.exists(p) for p in need) and '--force' not in args and '--rebuild' not in args:
        print('history files are already there - nothing to do (--rebuild: write them again from the saved windows; --force: read 1C again)'); return
    t0 = time.time()
    orgs = P.cat('Catalog_Организации'); org = next(k for k, v in orgs.items() if v['Description'] == 'SAM PLAST')
    W = []; todo = list(windows())
    for n, (d1, d2) in enumerate(todo, 1):
        f = os.path.join(WIN, f'{d1}.json')
        if os.path.exists(f) and '--force' not in args: W.append(json.load(open(f, encoding='utf-8'))); continue
        w = P.pull_window(d1, d2, org); w['to'] = str(d2)
        tmp = f + '.tmp'; json.dump(w, open(tmp, 'w', encoding='utf-8')); os.replace(tmp, f); W.append(w)
        print(f'  {n}/{len(todo)}  {d1}..{d2}: {w["n"]} records, {round(time.time() - t0)} s', flush=True)
    K = P.cat('Catalog_Контрагенты'); N = P.cat('Catalog_Номенклатура')
    VN = P.cat('Catalog_ВидыНоменклатуры'); GN = P.cat('Catalog_ГруппыНоменклатуры'); ED = P.cat('Catalog_ЕдиницаИзмерения')
    people = {}
    for nm in ('Catalog_Сотрудники', 'Catalog_Пользователи'):
        try: people.update({k: v['Description'] for k, v in P.cat(nm).items()})
        except Exception as ex: print('  no', nm, str(ex)[:60])
    name = lambda d, k: (d.get(k) or {}).get('Description', '') if k and k != P.NULL else ''
    def category(item):                                    # то же деление, что в ежедневной выгрузке
        it = N.get(item)
        if not it: return 'Прочее', 0.0, ''
        g, v, u = name(GN, it.get('ГруппаНоменклатуры_Key')), name(VN, it.get('ВидНоменклатуры_Key')), name(ED, it.get('ЕдиницаИзмерения_Key'))
        c = ('Преформа' if v == 'Преформа' else 'Ручка' if v == 'Ручка' else 'Колпачки') if g == 'Продукция' else 'Сырье' if g == 'Сырье' else 'Прочее'
        return c, float(it.get('Вес') or 0), u
    code = lambda ref: (K.get(ref) or {}).get('Code')
    rev = collections.defaultdict(lambda: [0.0, 0.0, 0.0]); ar = collections.defaultdict(lambda: collections.defaultdict(float))
    deb = collections.defaultdict(float); otk = collections.defaultdict(float)
    for w in W:
        for mo, cl, item, r, c, qty in w['rev']:
            ct, wt, u = category(item); v = rev[(mo, code(cl), ct)]
            v[0] += r; v[1] += c; v[2] += qty * wt / 1e6 if u == 'шт' else qty / 1000 if u == 'кг' else 0
        for mo, cl, k, s in w['ar']: ar[(mo, code(cl))][k] += s
        for day, cl, s in w['deb']:
            if day >= DEB_FROM: deb[(day, code(cl))] += s
        for mo, cl, s in w.get('otk', []): otk[(mo, code(cl) or '')] += s
    R = lambda x: round(x, 2)
    rows = lambda x, **kw: dict(rows=x, row_count=len(x), source='OData w1c.siyob.uz/samplast, pull_history.py', **kw)
    os.makedirs(D_OUT, exist_ok=True); os.makedirs(L_OUT, exist_ok=True)
    def dump(path, obj):
        tmp = path + '.tmp'; json.dump(obj, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False); os.replace(tmp, path)
    for y in range(HIST_FROM.year, END.year + 1):
        ys = str(y)
        dump(os.path.join(D_OUT, f'rev_{y}.json'), rows([dict(Мес=mo + '-01T00:00:00', КодК=c, Кат=ct, Выручка=R(v[0]), Себест=R(v[1]), Тонн=round(v[2], 6))
                                                         for (mo, c, ct), v in sorted(rev.items(), key=str) if mo[:4] == ys]))
        dump(os.path.join(D_OUT, f'ar_{y}.json'), rows([dict(Мес=mo + '-01T00:00:00', КодК=c, Продажи=R(v['П']), Оплаты=R(-v['О']), Поступл=R(v['В']), Корр=R(v['К']), Переоц=R(v['З']))
                                                        for (mo, c), v in sorted(ar.items(), key=str) if c and mo[:4] == ys]))
    dump(os.path.join(D_OUT, 'otkat.json'), rows([dict(Мес=mo + '-01T00:00:00', КодК=c, Откат=R(s)) for (mo, c), s in sorted(otk.items()) if s]))
    dump(os.path.join(L_OUT, 'deb_1.json'), rows([dict(Орг='SAM PLAST', КодК=c, День=day + 'T00:00:00', Дт=R(s)) for (day, c), s in sorted(deb.items(), key=str) if c and s > 0]))
    for i in range(2, 7): dump(os.path.join(L_OUT, f'deb_{i}.json'), rows([]))      # score.py читает deb_1..6; всё лежит в первом
    b24 = balance(org, '2024-01-01'); b26 = balance(org, '2026-01-01')
    dump(os.path.join(D_OUT, 'cards.json'), rows([dict(КодК=k['Code'], Имя=k['Description'], Менеджер=people.get(k.get('Менеджер_Key'), '') or name(K, k.get('Менеджер_Key')),   # менеджер в 1С — тоже карточка «Контрагенты»
                                                       Ост2024=R(b24.get(ref, 0)), Ост2026=R(b26.get(ref, 0))) for ref, k in K.items()]))
    print('history pulled:', dict(windows=len(W), records=sum(w['n'] for w in W), cards=len(K), seconds=round(time.time() - t0), out=OUT), flush=True)

if __name__ == '__main__':
    main()
