# -*- coding: utf-8 -*-
# Лист «Сравнение» (выполняется внутри build2.py: R, sim, cmp_ws, POLN, Font, PatternFill, Alignment уже есть)
import statistics as _st
cs = cmp_ws
H = Font(bold=True, color='FFFFFF'); HF = PatternFill('solid', fgColor='1F3864'); B_ = Font(bold=True)
cs['A1'] = f'Сравнение правил — прогон с 31 августа по 6 декабря 2026, {len(R)} клиентов'; cs['A1'].font = Font(bold=True, size=13)
cs['A2'] = ('Вариант Б: балл = оплата к договорной дате 50 (57 без тары) + рост с поправкой на малую базу 29 + регулярность 14 + тара по сумме 7. '
            'Раз в месяц (неделя 1-го числа) диапазон балла задаёт срок и лимит: 0–49 → −7 дн., 70% R; 50–69 → −3 дн., 90% R; 70–79 → +3 дн., R; 80–100 → +7 дн., 120% R. '
            'Повышение — только зелёным, купившим за 30 дн., без сигнала, без просрочки и превышения, оплатившим в срок ≥ 90% (≥ 3 даты оплаты). '
            'R = средний долг прошлого года × (1 + рост продаж ÷ 2), в коридоре 75–125% среднего долга за 6 мес. За месяц срок меняется не больше чем на 7 дн., лимит — на 10%, не ниже обычной закупки и долга. '
            'Один день просрочки не делает красным (бот 1С всё равно не отгружает); красный — долг 180+ от $1 000 или просрочка 30+ от $1 000 и 10% долга. '
            'Баллы поведения: 10 — отложить урезание жёлтому на месяц; бронь заказа под предоплату в прогоне не моделируется. Новые клиенты (меньше года) — срок и лимит без автоматических изменений.')
cs['A2'].alignment = Alignment(wrap_text=True, vertical='top'); cs.merge_cells('A2:J2'); cs.row_dimensions[2].height = 120
cs['A3'] = ('В и Г: средний товарный долг за 3 закрытых месяца × (1 + половина роста продаж). При нулевой базе используем покупки за месяц × срок ÷ 30. '
            'В: балл 70–79 даёт до +3 дней, 80+ до +7, лимит ±25%, при оплате в срок вмещает долг и обычный заказ. '
            'Г: для клиентов от 80 баллов без просрочки за 90 дней действует коридор ±15%. При просрочке за 90 дней лимит сверху ограничен большей из сумм: текущий долг и обычный заказ.')
cs['A3'].alignment = Alignment(wrap_text=True, vertical='top'); cs.merge_cells('A3:J3'); cs.row_dimensions[3].height = 64
SCN = [(True, True), (True, False), (False, True), (False, False)]
SCNN = {(True, True): 'блокировка, с баллами', (True, False): 'блокировка, без баллов', (False, True): 'без блокировки, с баллами', (False, False): 'без блокировки, без баллов'}
row = 4
pairs = [(s, p) for s in SCN for p in sim.POLICIES]
hdr = ['Показатель'] + [f'{POLN[p]}\n{SCNN[s]}' for s, p in pairs]
for j, h in enumerate(hdr, 1):
    c = cs.cell(row, j, h); c.font = H; c.fill = HF; c.alignment = Alignment(wrap_text=True, vertical='top')
cs.row_dimensions[row].height = 60
def runs(p, s): return [v[(s[0], s[1], p)] for v in R.values() if v[(s[0], s[1], p)] is not None]
def kept(W):
    real = sum(w['real'] for w in W)
    rejected = sum(x['blk_real'] for w in W for x in w['weeks'])
    return (real - rejected) / real if real else None
def met(p, s):
    W = runs(p, s); ot = [w for w in W if w['ontime']]
    wk = lambda w, f: sum(x[f] for x in w['weeks'])
    nweeks = len(W[0]['weeks'])
    port = [sum(w['weeks'][i]['D'] for w in W if i < len(w['weeks'])) for i in range(nweeks)]
    last = [w['end'] for w in W]
    up_t = sum(1 for w in W for x in w['weeks'] if x['T'] > x['T_was']); dn_t = sum(1 for w in W for x in w['weeks'] if x['T'] < x['T_was'])
    up_l = sum(1 for w in W for x in w['weeks'] if x['L'] > x['L_was'] > 1); dn_l = sum(1 for w in W for x in w['weeks'] if 1 < x['L'] < x['L_was'])
    return [
        ('Доля реальных заказов в срок, которые бот пропустил', kept(ot)),
        ('Доля реальных заказов опаздывавших, которые бот пропустил', kept([w for w in W if not w['ontime']])),
        ('Клиентов с превышением итогового лимита на снимке страницы', sum(
            1 for w in W if w['end']['L'] > 1 and not sim.CL[w['k']]['nt']
            and sim.CL[w['k']]['a'][-1] is not None
            and sim.CL[w['k']]['d'][-1] - sim.CL[w['k']]['tr'][-1] > w['end']['L'])),
        ('Покупки в прогоне, $', sum(w['sim'] for w in W)),
        ('  из них предполагаемые (по тренду), $', sum(w['assumed'] for w in W)),
        ('Настоящие заказы, которые бот не пропустил (без блокировки — не пропустил бы), $', sum(wk(w, 'blk_real') for w in W)),
        ('  из них у клиентов, плативших в срок в жизни, $', sum(wk(w, 'blk_real') for w in ot)),
        ('Клиентов, плативших в срок в жизни', len(ot)),
        ('Долг в конце (6 дек.), $', sum(w['end']['D'] for w in W)),
        ('Долг старше 60 дн. от отгрузки в конце, $', sum(w['o60'] for w in W)),
        ('Долг старше 90 дн. от отгрузки в конце, $', sum(w['o90'] for w in W)),
        ('Наибольший общий долг в понедельник, $', max(port)),
        ('Клиентов на предоплате в конце', sum(1 for x in last if x['L'] == 1 or x['T'] == 0)),
        ('Сумма заданных лимитов в конце, $', sum(x['L'] for x in last if x['L'] > 1)),
        ('Средний срок в конце, дн.', _st.mean(x['T'] or 30 for x in last)),
        ('Зелёных / жёлтых / красных в конце', ' / '.join(str(sum(1 for x in last if x['col'] == cc)) for cc in (2, 1, 0))),
        ('Повышений срока / урезаний за период', f'{up_t} / {dn_t}'),
        ('Повышений заданного лимита / урезаний за период', f'{up_l} / {dn_l}'),
    ]
M_ = {(p, s): met(p, s) for s, p in pairs}
for i, (name, _) in enumerate(M_[('A', SCN[0])]):
    row += 1; cs.cell(row, 1, name).font = B_ if not name.startswith('  ') else Font()
    for j, (s, p) in enumerate(pairs, 2):
        v = M_[(p, s)][i][1]; c = cs.cell(row, j, v)
        if isinstance(v, (int, float)): c.number_format = '0.0%' if i < 2 else '#,##0'
cs.column_dimensions['A'].width = 52
for j in range(2, 10): cs.column_dimensions[cs.cell(4, j).column_letter].width = 16
# по клиентам: блокировка + баллы
row += 2; cs.cell(row, 1, 'По клиентам — блокировка с 31 авг., с баллами поведения: где правила расходятся (сортировка — по разнице покупок)').font = Font(bold=True, size=12)
row += 1
hdr = ['Клиент', 'Менеджер', 'Платил в срок в жизни', 'Покупки в жизни, $',
       'Сейчас: балл', 'Сейчас: цвет', 'Сейчас: срок', 'Сейчас: лимит, $', 'Сейчас: покупки, $', 'Сейчас: не пропущено, $',
       'Б: балл', 'Б: диапазон', 'Б: оплачено в срок, %', 'Б: цвет', 'Б: срок', 'Б: лимит, $', 'Б: покупки, $', 'Б: не пропущено, $', 'Разница покупок Б − сейчас, $']
for j, h in enumerate(hdr, 1):
    c = cs.cell(row, j, h); c.font = H; c.fill = HF; c.alignment = Alignment(wrap_text=True, vertical='top')
cs.row_dimensions[row].height = 45
COL = {2: 'зелёный', 1: 'жёлтый', 0: 'красный'}
rows = []
for k, v in R.items():
    a, b = v[(True, True, 'A')], v[(True, True, 'B')]
    if a is None or b is None: continue
    xa, xb = a['weeks'][-1], b['weeks'][-1]
    rows.append([sim.CL[k]['n'], sim.CL[k]['m'], 'да' if b['ontime'] else 'нет', round(b['real']),
                 int(xa['s']), COL.get(xa['col']), xa['T'], xa['L'], round(a['sim']), round(sum(x['blk_real'] for x in a['weeks'])),
                 int(xb['s']), sim.BAND_NAME[sim.band_of(xb['s'])], xb.get('q'), COL.get(xb['col']), xb['T'], xb['L'], round(b['sim']), round(sum(x['blk_real'] for x in b['weeks'])),
                 round(b['sim'] - a['sim'])])
rows.sort(key=lambda r: -abs(r[-1]))
for r in rows:
    row += 1
    for j, v in enumerate(r, 1):
        c = cs.cell(row, j, v)
        if j == 13: c.number_format = '0%'
        elif isinstance(v, (int, float)) and j not in (5, 7, 11, 15): c.number_format = '#,##0'
cs.column_dimensions['B'].width = 16
for j in range(10, 20): cs.column_dimensions[cs.cell(4, j).column_letter].width = 11
for j in range(20, len(pairs) + 2): cs.column_dimensions[cs.cell(4, j).column_letter].width = 16
cs.freeze_panes = 'B5'
