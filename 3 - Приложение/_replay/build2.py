# -*- coding: utf-8 -*-
"""Простой файл: лист «Данные» (клиент × неделя) и лист «Сводная» (настоящая сводная таблица Excel)."""
import pickle, sys, os, datetime as dt
sys.stdout.reconfigure(encoding='utf-8'); sys.argv = sys.argv[:1]
import sim
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
R = pickle.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sim.pkl'), 'rb'))
OUT = os.environ.get('OUTX') or os.path.join(sim.SC, 'Баллы поведения — прогон с 1 сентября 2026.xlsx')
wb = Workbook(); cmp_ws = wb.active; cmp_ws.title = 'Сравнение'; ws = wb.create_sheet('Данные')
POLN = {'A': 'сейчас (лимит от долга 2025)', 'B': 'вариант Б (диапазоны балла)',
        'C': 'вариант В (место для заказа)', 'D': 'вариант Г (коридор 15%)'}
COLS = [  # (заголовок, ширина, формат)
 ('Правила', 16, None), ('Блокировка 1С с 31 авг.', 10, None), ('Баллы поведения', 10, None),
 ('Клиент', 30, None), ('Менеджер', 18, None), ('Неделя', 7, None),
 ('Баллы поведения (0–20)', 8, '0'), ('Балл (0–100)', 7, '0'), ('Срок, дн.', 6, '0'), ('Лимит, $', 9, '#,##0'), ('Покупки за неделю, $', 10, '#,##0'),
 ('Цвет', 9, None), ('Сигнал «пошёл не туда»', 16, None),
 ('Ждёт оплаты, дн. (самая старая неоплаченная отгрузка)', 9, '0'), ('Неиспользованные дни срока', 9, '0'), ('Долг в понедельник, $', 10, '#,##0'),
 ('Покупки за 30 дн. до понедельника, $', 10, '#,##0'), ('Покупки в месяц (6 мес.), $', 10, '#,##0'), ('Одна обычная закупка, $', 10, '#,##0'),
 ('Продажи 12 мес. к 12 мес. годом раньше, %', 9, '0%'),
 ('Средний долг 2025 г. (база лимита), $', 10, '#,##0'),
 ('Срок было, дн.', 6, '0'), ('Почему срок такой', 44, None), ('Лимит было, $', 9, '#,##0'), ('Почему лимит такой', 44, None),
 ('Покупки в жизни, $', 10, '#,##0'), ('Из покупок прогона — предполагаемые (по тренду), $', 11, '#,##0'),
 ('Заказы, которые бот не пропустил (без блокировки — не пропустил бы): настоящие, $', 11, '#,##0'), ('То же: всего, $', 11, '#,##0'), ('Почему', 18, None),
 ('Баллы получены', 7, '0'), ('Баллы потрачены — на что', 40, None),
 ('Срок в 1С на 31 авг., дн.', 7, '0'), ('Лимит в 1С на 31 авг., $', 9, '#,##0'), ('Срок в 1С сейчас, дн.', 7, '0'), ('Лимит в 1С сейчас, $', 9, '#,##0'),
 ('Откуда срок и лимит на 31 авг.', 36, None),
 ('Диапазон балла', 8, None), ('Б: оплачено к договорной дате (90…7 дн.), %', 9, '0%'), ('Б: оплата', 6, '0.0'), ('Б: рост', 6, '0.0'), ('Б: регулярность', 6, '0.0'), ('Б: тара', 6, '0.0'),
 ('Расчётный лимит, $', 10, '#,##0'), ('Б: база — средний долг год назад, $', 10, '#,##0'), ('Б/В/Г: недавняя база долга, $', 10, '#,##0'), ('Б/В/Г: рост продаж после ограничения, %', 9, '0%'),
 ('Б: просрочка 30+ / долг 180+ (как красный)', 9, None), ('Плательщик в срок в жизни (все понедельники в сроке 1С)', 10, None),
]
ws.append([c[0] for c in COLS])
for j, (h, w, f) in enumerate(COLS, 1):
    ws.column_dimensions[ws.cell(1, j).column_letter].width = w
    c = ws.cell(1, j); c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='1F3864'); c.alignment = Alignment(wrap_text=True, vertical='top')
ws.row_dimensions[1].height = 60
SIG = {'pay': 'платит дольше', 'buy': 'покупает меньше', 'fall': 'балл упал'}
n = 0
for (pol, blk, pts_on) in [(p_, b_, q_) for p_ in sim.POLICIES for b_ in (True, False) for q_ in (True, False)]:
  for k, sc in sorted(R.items(), key=lambda kv: sim.CL[kv[0]]['n']):
    a = sc[(blk, pts_on, pol)]; c = sim.CL[k]
    if a is None: continue
    for w in a['weeks']:
        if w['mon'] > dt.date(2026, 11, 30): continue          # последняя неделя — 30 ноября – 6 декабря
        bi = w.get('binfo') or {}; pr = w.get('parts') or (None,) * 4
        ws.append([POLN[pol], 'да' if blk else 'нет', 'с баллами' if pts_on else 'без баллов', c['n'], c['m'], f"{w['mon']:%d.%m}", w['pts_mon'], int(w['s']), w['T'], w['L'], round(w['sim']),
                   {2: 'зелёный', 1: 'жёлтый', 0: 'красный'}.get(w['col'], ''), ', '.join(SIG.get(x, str(x)) for x in w['sig']),
                   w['a'], max(0, w['T0w'] - w['a']), w['D'], w['s3'], w['U'], w['one'],
                   w.get('g'), w.get('gD'),
                   w['T_was'], w['tw'], w['L_was'], w['lw'],
                   round(w['real']), round(w['ass']), round(w['blk_real']), round(w['blk_sum']), ', '.join(sorted(w['why'])),
                   w['earned'], '; '.join(w['spent']), a.get('T31'), a.get('L31'), c['tm'], c['lm'], a.get('src'),
                   (sim.BAND_NAME[bi['band']] if bi.get('band') is not None else None), w.get('q'), *[None if x is None else round(x, 1) for x in pr],
                   bi.get('R'), bi.get('Bp'), bi.get('B6'), bi.get('g'), ('да' if w.get('severe') else ('нет' if pol == 'B' else None)), 'да' if a.get('ontime') else 'нет']); n += 1
for j, (h, w, f) in enumerate(COLS, 1):
    if f:
        for (x,) in ws.iter_rows(min_row=2, min_col=j, max_col=j): x.number_format = f
ws.auto_filter.ref = ws.dimensions; ws.freeze_panes = 'G2'
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'compare.py'), encoding='utf-8').read())
tmp = os.path.splitext(OUT)[0] + '.tmp.xlsx'
wb.save(tmp); os.replace(tmp, OUT); print('rows', n)
