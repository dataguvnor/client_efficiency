# -*- coding: utf-8 -*-
"""Сроки и лимиты + понедельничный отчёт «Профиля клиентов».
Берёт готовую страницу «Профиль клиентов.html», запускает её правила в Node (export_week.js).
Каждый день: Excel «Профиль клиентов — сроки и лимиты DATE.xlsx» (все клиенты: срок и лимит в 1С → новые, что не так и что сделать)
  встраивается в страницу — кнопка «Скачать Excel: сроки и лимиты».
По понедельникам (или --force) ещё и в папку «Понедельник»:
  1. этот же Excel;
  2. Word: короткие письма менеджерам — что сделать с клиентом;
  3. Telegram: бот отправляет этот Excel со сводкой в группу менеджеров (настройка — _tg_bot.env, см. ниже).
Срок: опаздывает — минус 20% лишних дней; лимит: превысил или опаздывает — минус 5% в неделю; зелёный без сигнала — лимит +5% каждую неделю, срок +20% запаса раз в месяц (правила — в page.html, limits()).
Запуск: python weekly.py (каждый день; отчёт — по понедельникам)  ·  python weekly.py --force (отчёт в любой день)."""
import os, sys, json, subprocess, tempfile, collections, urllib.parse, datetime as dt
from openpyxl import Workbook
import io
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_BREAK

HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(HERE)
PAGE = os.path.join(SC, 'Профиль клиентов.html'); OUT = os.path.join(SC, 'Понедельник')
today = dt.date.today()
WEEKLY = today.weekday() == 0 or '--force' in sys.argv   # в другие дни — только файл сроков и лимитов для кнопки на странице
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

# ---------------- Excel: сроки и лимиты по всем клиентам (кнопка на странице и файл для группы) ----------------
# Один файл: сейчас в 1С → предлагаем, что не так и что сделать. Строится каждый день (встраивается в страницу),
# по понедельникам кладётся в «Понедельник» и уходит в Telegram.
INK = '1F2937'; MUTE = '6B7280'; LINE = 'E5E7EB'
FILL = {c: PatternFill('solid', fgColor=h) for c, h in enumerate(['FDE2E1', 'FEF3C7', 'DCFCE7'])}
INKC = ['B42318', '92400E', '15803D']
HEADF = PatternFill('solid', fgColor='F3F4F6'); WHITE = PatternFill('solid', fgColor='FFFFFF')
DOWN = Font(color='B42318', bold=True); UP = Font(color='15803D', bold=True); SAME = Font(color=MUTE)
hair = Side(style='thin', color=LINE); ROWB = Border(bottom=hair); HEADB = Border(bottom=Side(style='medium', color='9CA3AF'))
TOP = Alignment(vertical='top', wrap_text=True); CEN = Alignment(horizontal='center', vertical='top', wrap_text=True)
RGT = Alignment(horizontal='right', vertical='top')

def t_change(l):
    if l['nt']: return 'не проверяем'
    if l['pre']: return 'предоплата — оставляем'
    if not l['T']: return f"внести {l['nT']} дн." if l['nT'] else '↓ только предоплата'
    d = l['nT'] - l['T']
    return 'без изменений' if not d else (f'↓ короче на {-d} дн.' if l['nT'] else '↓ только предоплата') if d < 0 else f'↑ длиннее на {d} дн.'
def l_change(l):
    if l['nt']: return 'не проверяем'
    if l['pre']: return 'предоплата — оставляем'
    if l['nL'] is None: return 'не считаем'
    if l['nL'] == 1: return '↓ только предоплата'
    if not l['cur']: return f"внести {usd(l['nL'])}" + (' — долг уже больше' if l['D'] > l['nL'] else '')
    d = l['nL'] - l['cur']
    return 'без изменений' if not d else f'↓ ниже на {usd(-d)}' if d < 0 else f'↑ выше на {usd(d)}'
def tone(t): return DOWN if t.startswith('↓') or 'долг уже больше' in t else UP if t.startswith('↑') else SAME if t in ('без изменений', 'не проверяем', 'не считаем') or t.startswith('предоплата') else None
GROUPS = ['⚠ Зелёный, пошёл не туда', '✂ Урезать', '⬆ Повысить', '• Без изменений']
GFILL = [PatternFill('solid', fgColor=h) for h in ('FEF3C7', 'FDE2E1', 'DCFCE7', 'FFFFFF')]
GINK = ['92400E', 'B42318', '15803D', MUTE]
def group(x): return 0 if x['col'] == 2 and x['sig'] else 1 if cut(x) else 2 if raised(x) else 3

def limits_wb():
    wb = Workbook(); ws = wb.active; ws.title = 'Сроки и лимиты'; ws.sheet_view.showGridLines = False; ws.sheet_view.zoomScale = 90
    head = ['Клиент', 'Менеджер', 'Что с клиентом', 'Цвет и балл', 'Срок в 1С, дн.', 'Новый срок, дн.', 'Срок: что меняем',
            'Лимит в 1С', 'Новый лимит', 'Лимит: что меняем', 'Долг сегодня', 'Что не так и что сделать', 'Как посчитали', 'Код карточки 1С', 'Карточка 1С', 'Группа 1С (срок и лимит на группе)']
    widths = [34, 20, 27, 15, 10, 12, 20, 13, 14, 22, 21, 70, 52, 12, 30, 20]
    last = get_column_letter(len(head))
    for k, w in enumerate(widths, 1): ws.column_dimensions[get_column_letter(k)].width = w
    rows = sorted(R, key=lambda x: (group(x), x['m'] or 'я', -x['lim']['D'] if x['lim'] else 0))
    gc = collections.Counter(group(x) for x in rows)
    ws['A1'] = 'Профиль клиентов — сроки оплаты и лимиты долга'; ws['A1'].font = Font(size=18, bold=True, color=INK)
    ws['A2'] = (f'{DAY} · данные 1С на {E["asof"][:10].split("-")[2]}.{E["asof"][5:7]}.{E["asof"][:4]} {E["asof"][11:16]} · '
                f'✓ зелёных {cnt[2]} · ! жёлтых {cnt[1]} · ✕ красных {cnt[0]}')
    ws['A2'].font = Font(size=11, color=MUTE)
    tiles = [(f'{GROUPS[g]}: {gc.get(g, 0)}', g) for g in range(4)]
    for k, (t, g) in enumerate(tiles):
        c0 = 1 + k * 3; ws.merge_cells(start_row=4, start_column=c0, end_row=4, end_column=c0 + 2)
        c = ws.cell(4, c0, t); c.font = Font(size=13, bold=True, color=GINK[g]); c.fill = GFILL[g] if g < 3 else HEADF
        c.alignment = Alignment(horizontal='center', vertical='center')
        for cc in range(c0, c0 + 3): ws.cell(4, cc).fill = GFILL[g] if g < 3 else HEADF
    ws.row_dimensions[4].height = 30
    ws['A5'] = ('Как читать: слева — сейчас в карточке 1С, справа — что предлагаем. «не задан» — в 1С стоит 0. Найдите своих клиентов фильтром по столбцу «Менеджер». '
                f'Правило: опаздывает — срок минус {E["cut"]}% лишних дней; превысил лимит или опаздывает — лимит минус {E["cutL"]}% в неделю; '
                f'хороший зелёный — лимит плюс {E["raiseL"]}% в неделю, срок плюс {E["raiseT"]}% неиспользованных дней раз в месяц '
                + ('(эта неделя — неделя сроков).' if E['tday'] else f'(следующий раз {E["tnext"]}).')
                + ' Новые числа начнут действовать, когда их внесут в 1С.')
    ws.merge_cells(f'A5:{get_column_letter(12)}5'); ws['A5'].alignment = TOP; ws['A5'].font = Font(size=10, color=MUTE); ws.row_dimensions[5].height = 44
    H0 = 7
    for k, h in enumerate(head, 1):
        c = ws.cell(H0, k, h); c.font = Font(bold=True, color=INK if k <= 13 else MUTE); c.fill = HEADF; c.border = HEADB
        c.alignment = CEN if k in (4, 5, 6, 8, 9, 11, 14) else Alignment(vertical='center', wrap_text=True)
    ws.row_dimensions[H0].height = 34
    for n, x in enumerate(rows):
        r = H0 + 1 + n; l = x['lim']; g = group(x)
        tN = 'предоплата' if l['pre'] else '—' if l['nt'] else l['nT']
        lN = 'предоплата' if l['pre'] or l['nL'] == 1 else '—' if l['nt'] or l['nL'] is None else l['nL']
        tc, lc = t_change(l), l_change(l)
        vals = [x['n'], x['m'] or '—', GROUPS[g], f"{GL[x['col']]} {COLW[x['col']]} · {x['sc']}",
                term_now(l), tN, tc, lim_now(l), lN, lc, x['d'], msg(x), (l['tw'] + ' ' + l['lw']).strip(), x['mc'], x['mcn'], x['grp'] or '']
        for k, v in enumerate(vals, 1):
            c = ws.cell(r, k, v); c.border = ROWB; c.alignment = TOP
            if k in (4, 5, 6, 14): c.alignment = CEN
            if k in (8, 9, 11): c.alignment = Alignment(horizontal='right', vertical='top')
            if k in (8, 9, 11) and isinstance(v, (int, float)): c.number_format = '"$"#,##0;"предоплата $"#,##0;"$0"'
            if k >= 13: c.font = Font(size=9, color=MUTE)
        ws.cell(r, 1).font = Font(bold=True, color=INK)
        ws.cell(r, 3).font = Font(bold=True, color=GINK[g]); ws.cell(r, 3).fill = GFILL[g]
        ws.cell(r, 4).fill = FILL[x['col']]; ws.cell(r, 4).font = Font(bold=True, color=INKC[x['col']])
        for k in (6, 9): ws.cell(r, k).font = Font(bold=True, size=12, color=INK)
        for k, t in ((7, tc), (10, lc)):
            f = tone(t)
            if f: ws.cell(r, k).font = f
        for k in (5, 8): ws.cell(r, k).font = Font(color=MUTE)
    end = H0 + len(rows)
    ws.freeze_panes = ws.cell(H0 + 1, 2); ws.auto_filter.ref = f'A{H0}:{last}{end}'
    ws.page_setup.orientation = 'landscape'; ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True; ws.print_title_rows = f'{H0}:{H0}'

    w3 = wb.create_sheet('Как считали'); w3.sheet_view.showGridLines = False
    notes = [
        ('Цвет и балл', 'Балл 0–100 из пяти частей: платит быстро 35, прибыль 30, растёт 20, покупает регулярно 10, возвращает тару 5 (нет тары — оплата 40). '
                        'Зелёный от 70, красный ниже 50. Всегда красный: долг старше 180 дней больше $1 000, просрочен срок из 1С, долг больше лимита из 1С.'),
        ('Что с клиентом', '⚠ Зелёный, пошёл не туда — платит медленнее обычного, покупает меньше половины от прошлого года или балл упал на 10+ за 3 мес. '
                           '✂ Урезать — опаздывает или превысил лимит. ⬆ Повысить — зелёный без сигнала, в сроке и в лимите.'),
        ('Срок в 1С', 'Из карточки клиента (правило группы главнее). Галочку «Не проверять лимит» не учитываем. Coca-Cola, PET AGRO, PUREMILKY — срок не проверяем. '
                      'Опаздывает — самая старая неоплаченная отгрузка (FIFO, без тары) ждёт дольше срока хотя бы на день. Срок не задан — считаем от 30 дней.'),
        ('Новый срок', f'Опаздывает — минус {E["cut"]}% лишних дней (срок 30, ждёт 40 → 28). Хороший зелёный — раз в {E["tMonths"]} мес., в первый понедельник месяца, '
                       f'плюс {E["raiseT"]}% неиспользованных дней (срок 30, платит за 20 дней → 32), не больше {E["maxTerm"]} дн. Новый срок 0 — только предоплата.'),
        ('Новый лимит', f'Лимит задан в 1С: превысил или опаздывает — каждый понедельник минус {E["cutL"]}% (лимит $10 000 → $9 500, через неделю → $9 000); '
                        f'хороший зелёный — каждый понедельник плюс {E["raiseL"]}%, не больше {E["capM"]} месячных покупок. '
                        'Лимит в 1С не задан — средние покупки в месяц за 6 мес. × новый срок ÷ 30; платит в срок — не ниже сегодняшнего долга. '
                        'Лимит 1 в 1С — только предоплата. Долг для лимита — без тары. Округляем: от $10 000 — до $1 000, меньше — до $100.'),
        ('Тара', 'Ящики под возврат (карточки «Тара» в 1С). В оплате и лимите не считаются; это отдельная часть балла.'),
        ('Откат', 'Счёт 9400 «Бонус Снабженцу» в документах продажи — вычитаем из прибыли клиента.'),
        ('Ввод в 1С', 'Справа — код и название карточки 1С (у клиента с несколькими карточками — главная). Если срок и лимит стоят на группе — меняйте группу.'),
    ]
    w3['A1'] = 'Как считали'; w3['A1'].font = Font(size=16, bold=True, color=INK)
    for n, (a, b) in enumerate(notes, 3):
        w3.cell(n, 1, a).font = Font(bold=True, color=INK); w3.cell(n, 2, b).alignment = TOP; w3.cell(n, 1).alignment = TOP
        for k in (1, 2): w3.cell(n, k).border = ROWB
    w3.column_dimensions['A'].width = 20; w3.column_dimensions['B'].width = 130
    return wb, len(rows)

LNAME = f'Профиль клиентов — сроки и лимиты {today}.xlsx'
wbL, nL_rows = limits_wb()
import io, base64, re as _re
buf = io.BytesIO(); wbL.save(buf)
html = open(PAGE, encoding='utf-8').read()
blob = json.dumps({'name': LNAME, 'b64': base64.b64encode(buf.getvalue()).decode()})
html, k = _re.subn(r'const LIMX = [^\n]*?;(?=[ \t]*//)', lambda m: f'const LIMX = {blob};', html, count=1)
if k:
    tmpp = PAGE + '.tmp'; open(tmpp, 'w', encoding='utf-8').write(html); os.replace(tmpp, PAGE)
print('limits file embedded in the page:', bool(k), LNAME)
if not WEEKLY: sys.exit(0)
xl = save(wbL, os.path.join(OUT, LNAME))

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

print('weekly report:', os.path.basename(xl), '| clients', nL_rows, '| greens going wrong', len(green_bad), '| cuts', len(cuts), '| letters', len(green_bad) + len(cuts))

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
             f'⬆ Можно повысить срок или лимит: {len(ups)}.', '',
             'Клиенты, с которыми надо работать, по менеджерам:',
             *[f'• {m} — {n}' for m, n in act.most_common()], '',
             'Менеджеры, откройте Excel и найдите своих клиентов (фильтр по столбцу «Менеджер»): '
             'срок и лимит сейчас → новые, в столбце «Что не так и что сделать» — что сделать с клиентом. До пятницы ответьте, что сделано.']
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
