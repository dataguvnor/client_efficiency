# -*- coding: utf-8 -*-
"""Файл «Баллы поведения — прогон с 1 сентября 2026.xlsx» только по правилам, которые сейчас на странице:
листы «Итог» и «Данные» (клиент × неделя × блокировка да/нет × баллы с/без). «Сводную» добавляет pivot_live.py."""
import pickle, sys, os, datetime as dt
sys.stdout.reconfigure(encoding='utf-8'); sys.argv = sys.argv[:1]
import sim
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
R = pickle.load(open(os.path.join(sim.HERE, 'sim_live.pkl'), 'rb'))
OUT = os.environ.get('OUTX') or os.path.join(sim.SC, 'Баллы поведения — прогон с 1 сентября 2026.xlsx')
LAST = dt.date(2026, 11, 30)                       # последняя неделя — 30 ноября – 6 декабря
wb = Workbook(); it = wb.active; it.title = 'Итог'; ws = wb.create_sheet('Данные')
COLS = [
 ('Блокировка 1С с 31 авг.', 10, None), ('Баллы поведения', 10, None), ('Клиент', 30, None), ('Менеджер', 18, None), ('Неделя', 7, None),
 ('Баллы поведения (0–20)', 8, '0'), ('Балл (0–100)', 7, '0'), ('Срок, дн.', 6, '0'), ('Лимит, $', 9, '#,##0'), ('Покупки за неделю, $', 10, '#,##0'),
 ('Цвет', 9, None), ('Сигнал «пошёл не туда»', 16, None),
 ('Ждёт оплаты, дн. (самая старая неоплаченная отгрузка)', 9, '0'), ('Неиспользованные дни срока', 9, '0'), ('Долг в понедельник, $', 10, '#,##0'),
 ('Покупки за 30 дн. до понедельника, $', 10, '#,##0'), ('Покупки в месяц (6 мес.), $', 10, '#,##0'), ('Одна обычная закупка, $', 10, '#,##0'),
 ('Продажи 12 мес. к 12 мес. годом раньше, %', 9, '0%'), ('Средний долг 2025 г. (база лимита), $', 10, '#,##0'),
 ('Срок было, дн.', 6, '0'), ('Почему срок такой', 44, None), ('Лимит было, $', 9, '#,##0'), ('Почему лимит такой', 44, None),
 ('Покупки в жизни, $', 10, '#,##0'), ('Заказы, которые бот не пропустил (без блокировки — не пропустил бы), $', 11, '#,##0'), ('Почему не пропустил', 18, None),
 ('Баллы получены', 7, '0'), ('Баллы потрачены — на что', 40, None),
 ('Срок на старте (как в 1С в июне 2026), дн.', 8, '0'), ('Лимит в 1С на 31 авг., $', 9, '#,##0'), ('Срок в 1С сейчас, дн.', 7, '0'), ('Лимит в 1С сейчас, $', 9, '#,##0'),
 ('Откуда срок на старте', 36, None), ('Плательщик в срок в жизни (все понедельники в сроке 1С)', 10, None),
]
ws.append([c[0] for c in COLS])
for j, (h, w, f) in enumerate(COLS, 1):
    ws.column_dimensions[ws.cell(1, j).column_letter].width = w
    c = ws.cell(1, j); c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='1F3864'); c.alignment = Alignment(wrap_text=True, vertical='top')
ws.row_dimensions[1].height = 60
n = 0; tot = {}
for blk in (True, False):
  for pts_on in (True, False):
    t = tot[(blk, pts_on)] = dict(sim=0.0, real=0.0, blk=0.0, blk_cl=set(), pre=0, spent_cl=set(), spent=0, s10=0, s20t=0, s20l=0, n=0)
    for k, sc in sorted(R.items(), key=lambda kv: sim.CL[kv[0]]['n']):
        a = sc[(blk, pts_on)]; c = sim.CL[k]
        if a is None: continue
        t['n'] += 1; e = a['end']
        if e['L'] == 1 or e['T'] == 0: t['pre'] += 1
        for w in a['weeks']:
            if w['mon'] > LAST: continue
            ws.append(['да' if blk else 'нет', 'с баллами' if pts_on else 'без баллов', c['n'], c['m'], f"{w['mon']:%d.%m}", w['pts_mon'], int(w['s']), w['T'], w['L'], round(w['sim']),
                       {2: 'зелёный', 1: 'жёлтый', 0: 'красный'}.get(w['col'], ''), ', '.join(str(x) for x in w['sig']),
                       w['a'], max(0, w['T0w'] - w['a']), w['D'], w['s3'], w['U'], w['one'], w.get('g'), w.get('gD'),
                       w['T_was'], w['tw'], w['L_was'], w['lw'],
                       round(w['real']), round(w['blk_real']), ', '.join(sorted(w['why'])),
                       w['earned'], '; '.join(w['spent']), a['weeks'][0]['T_was'], a.get('L31'), c['tm'], c['lm'], a.get('src'), 'да' if a.get('ontime') else 'нет']); n += 1
            t['sim'] += w['sim']; t['real'] += w['real']; t['blk'] += w['blk_real']
            if w['blk_real'] > 0: t['blk_cl'].add(k)
            for s_ in w['spent']:
                t['spent_cl'].add(k); t['spent'] += 10 if s_.startswith('−10') else 20
                t['s10'] += s_.startswith('−10'); t['s20t'] += s_.startswith('−20: срок'); t['s20l'] += s_.startswith('−20: лимит')
for j, (h, w, f) in enumerate(COLS, 1):
    if f:
        for (x,) in ws.iter_rows(min_row=2, min_col=j, max_col=j): x.number_format = f
ws.auto_filter.ref = ws.dimensions; ws.freeze_panes = 'F2'

# ---------- Итог ----------
it.column_dimensions['A'].width = 62
for j in 'BCDEFGH': it.column_dimensions[j].width = 17
it['A1'] = 'Прогон действующих правил с 31 августа по 6 декабря 2026 (14 недель, 300 клиентов)'; it['A1'].font = Font(bold=True, size=13)
txt = ['Вопрос: что было бы, если бы сегодняшние правила срока и лимита работали с 31 августа.',
       'Покупки, оплаты и долги — только настоящие, из 1С. Покупок, которых в жизни не было, здесь нет.',
       'Два варианта: «блокировка — нет» (заказ опоздавшего проходит, как было в жизни) и «блокировка — да» (бот 1С не пропускает заказ,',
       'если клиент опаздывает по сроку или заказ не помещается в лимит; остановленный заказ и его оплаты из прогона убираются).']
for i, t_ in enumerate(txt, 2): it.cell(i, 1, t_)
hdr = ['Вариант', 'Покупки в прогоне, $', 'Покупки в жизни, $', 'Заказы, которые бот не пропустил, $', 'Клиентов с остановленным заказом', 'На предоплате в конце',
       'Клиентов потратили баллы', 'Потрачено баллов']
for j, h in enumerate(hdr, 1):
    c = it.cell(7, j, h); c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='1F3864'); c.alignment = Alignment(wrap_text=True, vertical='top')
it.row_dimensions[7].height = 48
rows = [('Блокировка — да, с баллами поведения', (True, True)), ('Блокировка — да, без баллов', (True, False)), ('Блокировка — нет (опоздавший покупает, как в жизни)', (False, False))]
for i, (name, key) in enumerate(rows, 8):
    t = tot[key]; blocked = key[0]
    vals = [name, round(t['sim']), round(t['real']), round(t['blk']) if blocked else None, len(t['blk_cl']) if blocked else None, t['pre'], len(t['spent_cl']) if key[1] else None, t['spent'] if key[1] else None]
    for j, v in enumerate(vals, 1):
        c = it.cell(i, j, v)
        if isinstance(v, int) and j in (2, 3, 4): c.number_format = '#,##0'
nb = tot[(False, False)]
it.cell(11, 1, f'Без блокировки бот не пропустил бы заказов на ${round(nb["blk"]):,}'.replace(',', ' ') + f' у {len(nb["blk_cl"])} клиентов — они прошли, как в жизни.')
t = tot[(True, True)]
rules = ['', 'Правила (как на странице «Профиль клиентов» сейчас)',
         '• Балл 0–100 без прибыли: оплата 50 (57 без тары), рост 29, регулярность 14, тара 7. Зелёный от 70, красный ниже 50.',
         '• Срок на старте — как в карточке 1С в июне 2026; это максимум. Опаздывает — каждый понедельник минус 20% лишних дней. Платит хорошо — раз в месяц плюс 20% неиспользованных дней, но не выше максимума.',
         '• Лимит: раз в месяц (неделя 1-го числа) = средний долг 2025 г. × (1 + рост продаж за 12 мес. ÷ 2), не меньше одной обычной закупки.',
         '• Баллы поведения (0–20): +5 за каждый конец месяца с баллом от 80.',
         '',
         'Баллы поведения — новое правило (10.12.2026)',
         'Баллы тратятся только в день заказа, когда клиент хочет купить, а бот его не пускает: опаздывает по сроку или заказ не помещается в лимит.',
         '• 10 баллов — опаздывает не больше чем на 10 дней: заказы проходят до конца недели.',
         '• 20 баллов — опаздывает больше чем на 10 дней, но срок +20% это покрывает: срок +20%, заказ проходит.',
         '• 20 баллов — заказ не помещается в лимит, а в лимит +20% помещается: лимит +20%, заказ проходит.',
         'Если клиент ничего не заказывает, баллы не тратятся. По понедельникам срок опоздавшему урезается независимо от баллов.',
         f'В прогоне: «извинение» за 10 баллов — {t["s10"]} раз, срок +20% — {t["s20t"]} раз, лимит +20% — {t["s20l"]} раз.',
         '',
         'Лист «Сводная»: клиенты по неделям; сверху два фильтра — «Блокировка» и «Баллы поведения». Лист «Данные»: все числа и причины.',
         'Срок на старте — из истории карточек 1С на июнь 2026, лимит — на 31 августа. Этот файл — отдельный расчёт: страницу и 1С он не меняет.']
for i, t_ in enumerate(rules, 12):
    c = it.cell(i, 1, t_)
    if t_.startswith('Правила') or t_.startswith('Баллы поведения — новое'): c.font = Font(bold=True)
tmp = os.path.splitext(OUT)[0] + '.tmp.xlsx'
wb.save(tmp); os.replace(tmp, OUT); print('rows', n)
for key, t in tot.items(): print(key, 'n', t['n'], 'sim', round(t['sim']), 'real', round(t['real']), 'blk', round(t['blk']), len(t['blk_cl']), 'pre', t['pre'], 'spent', len(t['spent_cl']), t['spent'], t['s10'], t['s20t'], t['s20l'])
