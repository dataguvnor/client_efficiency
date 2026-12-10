# -*- coding: utf-8 -*-
"""Срок и лимит на 31 августа 2026 из истории версий карточек 1С (samplast_terms_limits_31aug2026.xlsx, сессия Chalix)
и настоящий срок по дням (лист «Изменения после 31.08»). Пишет start_tl.json: {клиент: [срок, лимит, откуда]} и real_term.json."""
import sys, os, json, datetime as dt, collections, openpyxl, pickle
sys.stdout.reconfigure(encoding='utf-8'); sys.argv = sys.argv[:1]
import sim
F = os.environ.get('START_XLSX') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'samplast_terms_limits_31aug2026.xlsx')   # выгрузка истории версий карточек 1С
wb = openpyxl.load_workbook(F, read_only=True, data_only=True)
A = {r[0]: r for r in list(wb['Условия на 31.08.2026'].iter_rows(values_only=True))[1:] if r[0]}
CH = collections.defaultdict(list)
for r in list(wb['Изменения после 31.08'].iter_rows(values_only=True))[1:]:
    if r[0] and r[3] == 'Срок, дней': CH[r[1]].append((str(r[0])[:10], r[5] or 0))
cards = {r['КодК']: r for r in json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'live', 'cards.json'), encoding='utf-8'))['rows']}
R = [k for k, c in enumerate(sim.CL) if c['a'][sim.iAug] is not None]   # все клиенты прогона
out, rt, st = {}, {}, collections.Counter()
for k in R:
    c = sim.CL[k]; mc = c.get('mc'); r = A.get(mc); cr = cards.get(mc, {})
    if not mc: out[k] = (c['tm'], c['lm'], 'нет главной карточки — как сейчас'); st['no card'] += 1; continue
    if cr.get('ГрДней') or cr.get('ГрЛимит'):
        out[k] = (c['tm'], c['lm'], f"правило группы «{cr.get('Группа')}» — как сейчас (история групп не выгружена)"); st['group'] += 1; continue
    if not r or r[3] is None:
        out[k] = (c['tm'], c['lm'], 'карточка создана после 31 авг. — как сейчас'); st['new'] += 1; continue
    out[k] = (int(r[3] or 0), float(r[4] or 0), r[11] or 'история версий 1С'); st['history'] += 1
    rt[c['n']] = [['2026-08-31', int(r[3] or 0)]] + sorted([list(x) for x in CH.get(mc, [])])
print(st, '| start differs from today:', sum(1 for k, v in out.items() if (v[0], v[1]) != (sim.CL[k]['tm'], sim.CL[k]['lm'])))
print(collections.Counter(v[0] for v in out.values()).most_common(6), collections.Counter('лимит 0' if not v[1] else 'лимит 1' if v[1] == 1 else 'лимит $' for v in out.values()))
json.dump({sim.CL[k]['n']: v for k, v in out.items()}, open('start_tl.json',   # ключ — имя клиента, а не место в списке (место сдвигается, когда появляется новый клиент)
           'w', encoding='utf-8'), ensure_ascii=False)
json.dump(rt, open('real_term.json', 'w', encoding='utf-8'))
