# -*- coding: utf-8 -*-
"""Понедельничный отчёт «Профиля клиентов».
Берёт готовую страницу «Профиль клиентов.html», запускает её правила в Node (export_week.js) и пишет в папку «Понедельник»:
  1. Excel: главное, зелёные, которые идут не туда, и новые сроки и лимиты по всем клиентам (сейчас в 1С → предлагаем);
  2. Word: короткие письма менеджерам — что сделать с клиентом;
  Сообщение по каждому клиенту (что не так и что сделать) — в последнем столбце Excel; отдельного текста нет (8 дек 2026).
  3. Telegram: бот отправляет Excel со сводкой в группу менеджеров (настройка — _tg_bot.env, см. ниже).
Срок: опаздывает — минус 20% лишних дней; лимит: превысил или опаздывает — минус 5% в неделю; зелёный без сигнала — лимит +5% каждую неделю, срок +20% запаса раз в месяц (правила — в page.html, limits()).
Запуск: python weekly.py (только по понедельникам)  ·  python weekly.py --force (в любой день)."""
import os, sys, json, subprocess, tempfile, collections, urllib.parse, datetime as dt
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_BREAK

HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(HERE)
PAGE = os.path.join(SC, 'Профиль клиентов.html'); OUT = os.path.join(SC, 'Понедельник')
today = dt.date.today()
if today.weekday() != 0 and '--force' not in sys.argv:
    print('not Monday — weekly report skipped'); sys.exit(0)
os.makedirs(OUT, exist_ok=True)
def save(obj, path):
    """Файл открыт в Excel/Word — сохраняем рядом с номером (2), (3)…"""
    base, ext = os.path.splitext(path)
    for n in range(1, 20):
        p = path if n == 1 else f'{base} ({n}){ext}'
        try: obj.save(p); return p
        except PermissionError: continue
    raise PermissionError(path)
tmp = os.path.join(tempfile.gettempdir(), 'svetofor_week.json')
r = subprocess.run(['node', os.path.join(HERE, 'export_week.js'), PAGE, tmp], capture_output=True, text=True, encoding='utf-8')
if r.returncode: sys.exit('node failed: ' + r.stderr[-800:])
E = json.load(open(tmp, encoding='utf-8')); R = E['rows']; H = E['H']
RUG = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
DAY = f'{today.day} {RUG[today.month - 1]} {today.year}'
COLW = ['красный', 'жёлтый', 'зелёный']; GL = ['✕', '!', '✓']
usd = lambda x: '—' if x is None else ('−$' if x < 0 else '$') + f'{abs(round(x)):,}'.replace(',', ' ')
cap = lambda s: s[:1].upper() + s[1:] if s else s
dot = lambda s: s if s.endswith('.') else s + '.'
msg = lambda x: (dot(cap('; '.join(x['why']))) + ' ' if x['why'] else '') + 'Что сделать: ' + dot(x['todo'])   # сообщение по клиенту — последний столбец

def term_now(l): return 'не проверяем' if l['nt'] else 'предоплата' if l['pre'] else 'не задан' if not l['T'] else l['T']
def lim_now(l): return 'не проверяем' if l['nt'] else 'предоплата' if l['pre'] else l['cur'] if l['cur'] else 'не задан'
def lim_new(l): return 'не проверяем' if l['nt'] else 'предоплата' if l['pre'] or l['nL'] == 1 else l['nL'] if l['nL'] is not None else 'не считаем'
def term_new(l): return 'не проверяем' if l['nt'] else 'предоплата' if l['pre'] else l['nT']
def cut(x):
    l = x['lim']
    if l['pre'] or l['nt']: return False
    return l['nT'] < l['T0'] or (l['cur'] > 1 and l['nL'] is not None and l['nL'] < l['cur']) or (l['cur'] == 0 and l['nL'] is not None and l['D'] > l['nL'] and x['a'] > l['T0'])
def raised(x):
    l = x['lim']
    return (l['T'] and l['nT'] > l['T']) or (l['cur'] > 1 and l['nL'] is not None and l['nL'] > l['cur'])
def arrow(a, b, money=False):
    f = (lambda v: usd(v) if isinstance(v, (int, float)) else v) if money else (lambda v: v)
    return str(f(a)) if a == b else f'{f(a)} → {f(b)}'

green_bad = sorted([x for x in R if x['col'] == 2 and x['sig']], key=lambda x: (x['sc'], -x['d']))
cuts = sorted([x for x in R if cut(x) and not (x['col'] == 2 and x['sig'])], key=lambda x: -x['lim']['D'])
cnt = [sum(x['col'] == c for x in R) for c in range(3)]

# ---------------- Excel ----------------
F = {c: PatternFill('solid', fgColor=h) for c, h in enumerate(['F8D3D0', 'FCEBB6', 'D5EDD8'])}
HEAD = PatternFill('solid', fgColor='1F3A5F'); BAND = PatternFill('solid', fgColor='F3F5F8')
DOWN = Font(color='B42318', bold=True); UP = Font(color='1A7F37', bold=True)
thin = Side(style='thin', color='D0D5DD'); BOX = Border(top=thin, bottom=thin, left=thin, right=thin)
WRAP = Alignment(wrap_text=True, vertical='top'); MID = Alignment(horizontal='center', vertical='top', wrap_text=True)

def table(ws, row, head, rows, widths, money=(), center=(), colour_col=None):
    for j, (h, w) in enumerate(zip(head, widths), 1):
        c = ws.cell(row, j, h); c.fill = HEAD; c.font = Font(color='FFFFFF', bold=True); c.alignment = MID; c.border = BOX
        ws.column_dimensions[get_column_letter(j)].width = max(ws.column_dimensions[get_column_letter(j)].width or 0, w)
    ws.row_dimensions[row].height = 32
    for n, (vals, col, marks) in enumerate(rows):
        rr = row + 1 + n
        for j, v in enumerate(vals, 1):
            c = ws.cell(rr, j, v); c.border = BOX; c.alignment = MID if j in center else WRAP
            if j in money and isinstance(v, (int, float)): c.number_format = '"$"#,##0'
            if n % 2: c.fill = BAND
            if j in marks: c.font = marks[j]
        if colour_col: ws.cell(rr, colour_col).fill = F[col]
    return row + 1 + len(rows)

wb = Workbook(); ws = wb.active; ws.title = 'Главное'
ws['A1'] = f'Профиль клиентов — понедельник, {DAY}'; ws['A1'].font = Font(size=16, bold=True, color='1F3A5F')
ws['A2'] = f'Данные 1С на {E["month"]}. Сейчас: ✓ зелёных {cnt[2]} · ! жёлтых {cnt[1]} · ✕ красных {cnt[0]}.'
ws['A3'] = (f'Ниже — зелёные клиенты, которые уже идут не туда ({len(green_bad)}), и что с каждым сделать. Новые сроки и лимиты по всем клиентам — на листе «Сроки и лимиты». '
            f'Правило: опаздывает — срок минус {E["cut"]}% лишних дней; превысил лимит или опаздывает — лимит минус {E["cutL"]}% в неделю; хороший зелёный — лимит плюс {E["raiseL"]}% каждую неделю, срок плюс {E["raiseT"]}% запаса раз в месяц '
            + ('(сегодня — день сроков).' if E['tday'] else f'(следующий раз {E["tnext"]}).'))
for a in ('A2', 'A3'): ws[a].alignment = Alignment(wrap_text=True, vertical='top')
ws.merge_cells('A3:I3'); ws.row_dimensions[3].height = 34
ws['A5'] = f'1. Зелёные, но уже идут не туда — {len(green_bad)}'; ws['A5'].font = Font(size=13, bold=True)
rows = []
for x in green_bad:
    l = x['lim']; fc = x['fc']
    rows.append(([x['n'], x['m'] or '—', f"{x['sc3'] if x['sc3'] is not None else '—'} → {x['sc']}",
                  arrow(term_now(l), term_new(l)), arrow(lim_now(l), lim_new(l), True),
                  usd(x['d']), f"{fc['txt']}, {round(100 * fc['p'])}%" if fc else '—', msg(x)], 2, {}))
end = table(ws, 6, ['Клиент', 'Менеджер', 'Балл: 3 мес. назад → сейчас', 'Срок оплаты в 1С, дн.: сейчас → новый',
                    'Лимит долга в 1С: сейчас → новый', 'Долг сегодня', f'Прогноз на {H} мес.', 'Сообщение: что не так и что сделать'], rows, [34, 22, 13, 16, 22, 13, 22, 80], center=(3, 4, 5, 6))
ws.cell(end + 1, 1, f'2. Сократить срок или лимит — остальные клиенты, кто превысил ({len(cuts)})').font = Font(size=13, bold=True)
rows = []
for x in cuts:
    l = x['lim']
    rows.append(([x['n'], x['m'] or '—', f"{GL[x['col']]} {COLW[x['col']]}, {x['sc']}",
                  arrow(term_now(l), term_new(l)), arrow(lim_now(l), lim_new(l), True),
                  usd(x['d']), f"{x['fc']['txt']}, {round(100 * x['fc']['p'])}%" if x['fc'] else '—', msg(x)], x['col'], {}))
table(ws, end + 2, ['Клиент', 'Менеджер', 'Цвет и балл', 'Срок оплаты в 1С, дн.: сейчас → новый', 'Лимит долга в 1С: сейчас → новый', 'Долг сегодня',
                    f'Прогноз на {H} мес.', 'Сообщение: что не так и что сделать'],
      rows, [34, 22, 13, 16, 22, 13, 22, 80], center=(3, 4, 5, 6), colour_col=3)
ws.freeze_panes = 'B7'; ws.sheet_view.zoomScale = 90

ws2 = wb.create_sheet('Сроки и лимиты')
ws2['A1'] = f'Сроки оплаты и лимиты долга: что сейчас в карточке 1С → что предлагаем внести ({DAY})'; ws2['A1'].font = Font(size=14, bold=True, color='1F3A5F')
ws2['A2'] = ('Сверху — у кого урезаем, потом — у кого можно поднять, потом — остальные. «не задан» — в 1С стоит 0. '
             'Профиль клиентов судит по тому, что в 1С: новые числа начнут действовать, только когда их внесут в 1С. Готовый файл для ввода — «Новые сроки и лимиты для 1С».')
ws2.merge_cells('A2:Q2'); ws2['A2'].alignment = WRAP; ws2.row_dimensions[2].height = 30
order = lambda x: (0 if cut(x) else 1 if raised(x) else 2, -x['lim']['D'])
rows = []
for x in sorted(R, key=order):
    l = x['lim']; tn, tN, ln, lN = term_now(l), term_new(l), lim_now(l), lim_new(l)
    dT = tN - tn if isinstance(tn, int) and isinstance(tN, int) else None
    dL = lN - ln if isinstance(ln, (int, float)) and isinstance(lN, (int, float)) and ln > 1 else None
    mk = {}
    if dT: mk[9] = DOWN if dT < 0 else UP
    if dL: mk[15] = DOWN if dL < 0 else UP
    rows.append(([x['n'], x['m'] or '—', f"{GL[x['col']]} {COLW[x['col']]}", x['sc'], x['a'], round(x['usual']) if x['usual'] is not None else '—', tn, tN,
                  (f'{dT:+d}' if dT else '0') if dT is not None else '—', l['tw'], ln, round(l['U']), round(l['D']), lN, (dL if dL else 0) if dL is not None else '—', l['lw'], msg(x)], x['col'], mk))
table(ws2, 4, ['Клиент', 'Менеджер', 'Цвет', 'Балл', 'Ждёт оплаты, дн.', 'Обычно, дн.', 'Срок в 1С, дн.', 'Новый срок, дн.', 'Изменение, дн.', 'Почему (срок)',
               'Лимит в 1С', 'Покупки в месяц (6 мес.)', 'Долг без тары', 'Новый лимит', 'Изменение', 'Почему (лимит)', 'Сообщение: что не так и что сделать'],
      rows, [32, 20, 12, 7, 9, 9, 9, 9, 10, 34, 13, 13, 13, 13, 12, 40, 44], money=(11, 12, 13, 14, 15), center=(3, 4, 5, 6, 7, 8, 9), colour_col=3)
ws2.freeze_panes = 'B5'; ws2.auto_filter.ref = f'A4:Q{4 + len(rows)}'; ws2.sheet_view.zoomScale = 90

ws3 = wb.create_sheet('Как считали')
notes = [
    ('Цвет и балл', 'Как на странице «Профиль клиентов»: балл 0–100 из пяти частей (платит быстро 35, прибыль 30, растёт 20, покупает регулярно 10, возвращает тару 5). '
                    'Зелёный от 70, красный ниже 50. Красный всегда, если долг старше 180 дней больше $1 000 или если просрочен срок оплаты из 1С.'),
    ('Срок оплаты из 1С', 'Из карточки клиента (правило группы главнее). Галочку «Не проверять лимит» не учитываем. Coca-Cola, PET AGRO, PUREMILKY — срок не проверяем. '
                          'Просрочен — когда самая старая неоплаченная отгрузка (FIFO, без тары) ждёт дольше срока хотя бы на день.'),
    ('Новый срок', f'Ждёт дольше срока — срок минус {E["cut"]}% лишних дней (срок 30, ждёт 40 → 28). Зелёный без сигнала и в сроке — раз в {E["tMonths"]} мес., в первый понедельник месяца, плюс {E["raiseT"]}% неиспользованных дней (срок 30, платит за 20 дней → 32), но не больше {E["maxTerm"]} дн. Остальным — без изменений.'),
    ('Лимит в 1С', 'Лимит долга из карточки 1С (правило группы главнее). 0 — не задан, 1 — только предоплата. Если лимит задан и долг без тары больше — клиент красный.'),
    ('Новый лимит, если в 1С не задан', 'Средние покупки в месяц за последние 6 мес. × новый срок ÷ 30 (покупает на $80 000 в месяц, срок 60 дн. → $160 000). Если долг уже больше — минус 20% превышения. '
                                       'Округляем: от $10 000 — до $1 000, меньше — до $100. Не покупал 6 мес. — не считаем.'),
    ('Новый срок, если в 1С не задан', 'Считаем от 30 дней по тому же правилу.'),
    ('Новый лимит', f'Долг (без тары) больше лимита или опаздывает — каждый понедельник лимит минус {E["cutL"]}% (лимит $10 000 → $9 500, через неделю → $9 000). Зелёный без сигнала, в сроке и в лимите — каждый понедельник плюс {E["raiseL"]}% (лимит $10 000 → $10 500), '
                    f'но не больше {E["capM"]} месячных покупок. '),
    ('Тара', 'Ящики под возврат (карточки «Тара» в 1С, у Coca-Cola — COCA COLA (Ургенч)). В оплате и лимите не считаются; это отдельная часть балла: сколько дней не возвращается самая старая тара.'),
    ('Откат', 'Счёт 9400 «Бонус Снабженцу» в документах продажи — вычитаем из прибыли клиента.'),
    ('Сигнал «пошёл не туда»', 'Платит медленнее обычного (30+ дней и на 15+ дольше обычного), покупает меньше половины от прошлого года за 3 мес., или балл упал на 10+ за 3 мес.'),
]
ws3['A1'] = 'Как считали'; ws3['A1'].font = Font(size=14, bold=True, color='1F3A5F')
for n, (a, b) in enumerate(notes, 3):
    ws3.cell(n, 1, a).font = Font(bold=True); ws3.cell(n, 2, b).alignment = WRAP; ws3.cell(n, 1).alignment = WRAP
ws3.column_dimensions['A'].width = 24; ws3.column_dimensions['B'].width = 120
xl = os.path.join(OUT, f'Профиль клиентов — понедельник {today}.xlsx'); xl = save(wb, xl)

# ---------------- Excel для ввода в 1С ----------------
wb2 = Workbook(); w = wb2.active; w.title = 'Для 1С'
w['A1'] = f'Новые сроки оплаты и лимиты долга — внести в карточки 1С ({DAY})'; w['A1'].font = Font(size=14, bold=True, color='1F3A5F')
w['A2'] = ('Одна строка — одна карточка 1С (у клиента с несколькими карточками — главная). Если срок и лимит в 1С стоят на группе — меняйте группу (столбец «Группа 1С»). '
           'Лимит: 1 — только предоплата. Профиль клиентов начнёт судить по новым числам, когда они появятся в 1С.')
w.merge_cells('A2:M2'); w['A2'].alignment = WRAP; w.row_dimensions[2].height = 30
def t_change(l):
    if l['pre']: return 'предоплата — оставляем'
    if not l['T']: return f"внести {l['nT']} дн." if l['nT'] else 'только предоплата'
    d = l['nT'] - l['T']
    return 'без изменений' if not d else (f'короче на {-d} дн.' if l['nT'] else 'только предоплата') if d < 0 else f'длиннее на {d} дн.'
def l_change(l):
    if l['pre']: return 'предоплата — оставляем'
    if l['nL'] is None: return 'не считаем'
    if l['nL'] == 1: return 'только предоплата'
    if not l['cur']: return f"внести {usd(l['nL'])}" + (' (меньше долга)' if l['D'] > l['nL'] else '')
    d = l['nL'] - l['cur']
    return 'без изменений' if not d else f'ниже на {usd(-d)}' if d < 0 else f'выше на {usd(d)}'
def tone(t): return DOWN if t.startswith(('короче', 'ниже', 'только')) or 'долг уже больше' in t else UP if t.startswith(('длиннее', 'выше')) else None
rows = []
for x in sorted(R, key=lambda x: (0 if cut(x) else 1 if raised(x) else 2, x['n'])):
    l = x['lim']
    if l['nt']: continue
    tc, lc = t_change(l), l_change(l)
    mk = {k: f for k, f in ((9, tone(tc)), (13, tone(lc))) if f}
    newL = 1 if l['pre'] or l['nL'] == 1 else l['nL'] if l['nL'] is not None else '—'
    rows.append(([x['mc'], x['mcn'], x['grp'] or '', x['m'] or '—', f"{GL[x['col']]} {COLW[x['col']]}",
                  term_now(l), 0 if l['pre'] else l['nT'], l['tw'], tc,
                  lim_now(l), newL, l['lw'], lc], x['col'], mk))
table(w, 4, ['Код карточки 1С', 'Карточка 1С', 'Группа 1С (если срок/лимит на группе)', 'Менеджер', 'Цвет',
             'Срок сейчас, дн.', 'НОВЫЙ СРОК, дн.', 'Почему такой срок', 'Срок: что меняем',
             'Лимит сейчас', 'НОВЫЙ ЛИМИТ', 'Почему такой лимит', 'Лимит: что меняем'],
      rows, [12, 32, 18, 18, 12, 9, 10, 44, 16, 12, 12, 44, 18], money=(10, 11), center=(1, 5, 6, 7), colour_col=5)
for rr in range(5, 5 + len(rows)):
    for cc in (7, 11): w.cell(rr, cc).font = Font(bold=True, size=12)
    if w.cell(rr, 11).value == 1: w.cell(rr, 11).number_format = '0" (предоплата)"'
w.freeze_panes = 'C5'; w.auto_filter.ref = f'A4:M{4 + len(rows)}'; w.sheet_view.zoomScale = 90
x1c = os.path.join(OUT, f'Новые сроки и лимиты для 1С — {today}.xlsx'); x1c = save(wb2, x1c)

# ---------------- Word: письма менеджерам ----------------
doc = Document(); st = doc.styles['Normal']; st.font.name = 'Calibri'; st.font.size = Pt(11)
doc.add_heading(f'Письма менеджерам — {DAY}', 1)
doc.add_paragraph(f'Зелёные клиенты, которые идут не туда ({len(green_bad)}), и клиенты, кому предлагаем урезать срок или лимит ({len(cuts)}). По менеджерам.')
by = {}
for x in green_bad + cuts: by.setdefault(x['m'] or 'Менеджер не указан', []).append(x)
first = True
for m in sorted(by):
    for x in by[m]:
        if not first: doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
        first = False
        p = doc.add_paragraph(); run = p.add_run(f'Кому: {m}\nОт: отдел аудита\nДата: {DAY}'); run.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
        doc.add_heading(f"{x['n']}: {COLW[x['col']]}, {x['sc']} из 100", 2)
        if x['why']:
            doc.add_paragraph().add_run('Что не так:').bold = True
            for t in x['why']: doc.add_paragraph(dot(cap(t)), style='List Bullet')
        doc.add_paragraph().add_run('Что сделать:').bold = True
        for t in x['todo'].split('; '): doc.add_paragraph(dot(cap(t)), style='List Number')
        l = x['lim']; t = doc.add_table(rows=0, cols=2); t.style = 'Light Grid Accent 1'
        for a, b in [('Долг сегодня', usd(x['d']) + (f" (из него тара {usd(x['tr'])})" if x['tr'] > 100 else '')),
                     ('Самая старая неоплаченная отгрузка ждёт', f"{x['a']} дн." + (f" (обычно {round(x['usual'])})" if x['usual'] is not None else '')),
                     ('Срок оплаты в 1С: сейчас → предлагаем', str(arrow(term_now(l), term_new(l))) + (' дн.' if isinstance(term_new(l), int) else '')),
                     ('Лимит долга в 1С: сейчас → предлагаем', str(arrow(lim_now(l), lim_new(l), True))),
                     ('Прибыль за последние 12 мес.', usd(x['ep']) + (f" (после отката {usd(x['ok'])})" if x['ok'] else '')),
                     ('Покупки за 3 мес. к тем же месяцам год назад', 'год назад не покупал' if x['g3'] is None else f"{round(x['g3'])}%"),
                     (f'Прогноз на {H} мес.', f"{x['fc']['txt']}, уверенность {round(100 * x['fc']['p'])}%" if x['fc'] else '—')]:
            c = t.add_row().cells; c[0].text = a; c[1].text = b
        doc.add_paragraph('Прошу ответить, что сделано, до конца недели.')
wd = os.path.join(OUT, f'Письма менеджерам — {today}.docx'); wd = save(doc, wd)

print('weekly report:', os.path.basename(xl), '| for 1C', len(rows), 'cards', '| greens going wrong', len(green_bad), '| cuts', len(cuts), '| letters', len(green_bad) + len(cuts))

# ===== Telegram: бот отправляет Excel с короткой сводкой =====
# Настройка — файл _tg_bot.env рядом (в git не попадает): TG_BOT_TOKEN=... и TG_CHAT_ID=... (группа менеджеров).
# Нет файла — не отправляем. По понедельникам отправляет сам; в другой день — только с --send. --dry — показать текст, не отправляя.
def caption():
    ups = [x for x in R if raised(x)]
    act = collections.Counter(x['m'] or 'без менеджера' for x in green_bad + cuts)
    lines = [f'Профиль клиентов — понедельник, {DAY}',
             f'Сейчас: ✓ зелёных {cnt[2]} · ! жёлтых {cnt[1]} · ✕ красных {cnt[0]}.', '',
             f'⚠ Зелёные, которые пошли не туда: {len(green_bad)}.',
             f'✂ Сократить срок или лимит: {len(cuts)}.',
             f'⬆ Можно повысить срок или лимит: {len(ups)} (лист «Сроки и лимиты»).', '',
             'Клиенты, с которыми надо работать, по менеджерам:',
             *[f'• {m} — {n}' for m, n in act.most_common()], '',
             'Менеджеры, откройте Excel: на листе «Главное» найдите своих клиентов (столбец «Менеджер»). '
             'В последнем столбце — что не так и что сделать. До пятницы ответьте, что сделано.']
    t = '\n'.join(lines)
    return t if len(t) <= 1024 else t[:1000].rsplit('\n', 1)[0] + '\n…'

def tg_send(path, text):
    env = os.path.join(HERE, '_tg_bot.env')
    if not os.path.exists(env): print('telegram: no _tg_bot.env — not sent'); return
    kv = dict(l.strip().split('=', 1) for l in open(env, encoding='utf-8-sig') if '=' in l and not l.strip().startswith('#'))
    tok, chat = kv.get('TG_BOT_TOKEN', '').strip(), kv.get('TG_CHAT_ID', '').strip()
    if not tok or not chat: print('telegram: TG_BOT_TOKEN / TG_CHAT_ID empty — not sent'); return
    import urllib.request, uuid
    b = uuid.uuid4().hex; name = os.path.basename(path)
    def part(k, v): return f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode('utf-8')
    body = part('chat_id', chat) + part('caption', text) + \
        f'--{b}\r\nContent-Disposition: form-data; name="document"; filename*=UTF-8\'\'{urllib.parse.quote(name)}\r\n' \
        f'Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n'.encode('utf-8') + \
        open(path, 'rb').read() + f'\r\n--{b}--\r\n'.encode('utf-8')
    req = urllib.request.Request(f'https://api.telegram.org/bot{tok}/sendDocument', data=body,
                                 headers={'Content-Type': f'multipart/form-data; boundary={b}'})
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=60).read())
        print('telegram: sent' if r.get('ok') else f'telegram: error {r}')
    except Exception as e:
        print('telegram: error', str(e).replace(tok, '***')); sys.exit(1)

if '--dry' in sys.argv: print(caption())
elif today.weekday() == 0 or '--send' in sys.argv: tg_send(xl, caption())
