# -*- coding: utf-8 -*-
"""Сверка: limits() страницы против limits() прогона на одних и тех же входах (12 прошлых концов месяцев, все клиенты).
   python cmp_lim.py  → два раза «differences 0». Запускать после любого изменения правила срока или лимита."""
import datetime as dt, json, os, subprocess, sys, tempfile
import sim
ROOT = os.path.dirname(os.path.dirname(sim.HERE))
page = os.path.join(ROOT, 'Профиль клиентов.html')
tmp = os.path.join(tempfile.gettempdir(), 'cmp_lim_page.json')
total = 0
for tday in ('', '1'):   # обычный понедельник и понедельник недели 1-го числа (раз в месяц меняются срок и лимит)
    subprocess.run(['node', os.path.join(sim.HERE, 'cmp_lim.js'), page, tmp], check=True, env=dict(os.environ, TDAY=tday))
    P = json.load(open(tmp, encoding='utf-8')); os.remove(tmp)
    d = dt.date(2026, 11, 30) if P['tday'] else dt.date(2026, 12, 7)   # понедельник недели 1-го числа или обычный
    assert sim.first_mon(d) == P['tday']
    bad = []
    for x in P['rows']:
        T0 = x['tm'] or sim.S['baseDays']
        nT, nL, tw, lw = sim.limits({'nt': x['nt']}, x['tm'], x['lm'], x['a'], x['D'], x['U'], x['one'], x['col'], x['sig'], d, x['s3'],
                                    tuple(x['g']) if x['g'] else None, grace=x['grace'], loyal=x['loyal'], G=x['G'], nc=x['nc'], back=x['back'])
        if P['base'] and not x['nt'] and nT > T0: nT = T0     # базовый срок — максимум (в прогоне это делает вызывающий код)
        if (nT, nL) != (x['nT'], x['nL']): bad.append((x, nT, nL, tw, lw))
    print('cases', len(P['rows']), 'differences', len(bad))
    for x, nT, nL, tw, lw in bad[:15]: print(' page', x['nT'], x['nL'], '| replay', nT, nL, '|', tw, '|', lw, '|', {k: x[k] for k in ('tm', 'lm', 'a', 'D', 'col', 'G', 'grace', 'nc')})
    total += len(bad)
sys.exit(1 if total else 0)
