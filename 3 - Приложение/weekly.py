# -*- coding: utf-8 -*-
"""Сроки и лимиты + понедельничный отчёт «Профиля клиентов».
Берёт готовую страницу «Профиль клиентов.html», запускает её правила в Node (export_week.js).
Каждый день: Excel «Новые сроки и лимиты для 1С — <понедельник>.xlsx» (главная карточка 1С: срок и лимит сейчас → новые, почему)
  встраивается в страницу — кнопка «⬇ Скачать Excel».
  Предложение считается раз в неделю (первый запуск недели) и хранится в data/live/weeks/<понедельник>.json;
  что уже внесли в 1С на этой неделе — помечено «✓ внесено», повторно не урезается.
По понедельникам (или --force) ещё и в папку «Понедельник»:
  1. этот же Excel;
  2. Word: короткие письма менеджерам — что сделать с клиентом;
  3. Telegram: бот отправляет этот Excel со сводкой в группу менеджеров (настройка — _tg_bot.env, см. ниже).
Срок: от срока в 1С на июнь 2026 (он же максимум); опаздывает без защиты баллами — сразу минус 20% срока и ещё 20% каждые 10 дней, кроме тех, у кого есть дни на оплату за баллы поведения (1 балл = 1 день). Лимит: раз в месяц — средний долг 2025 г. × (1 + рост продаж ÷ 2), не меньше обычной закупки (правила — в page.html, limits()).
Запуск: python weekly.py (каждый день; отчёт — по понедельникам)  ·  python weekly.py --force (отчёт в любой день)."""
import os, sys, json, subprocess, tempfile, collections, urllib.parse, datetime as dt, time
if os.name != 'nt': os.environ['TZ'] = 'Asia/Tashkent'; time.tzset()   # сервер может жить по UTC: даты и время — по Ташкенту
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
WEEKLY = today.weekday() == 0 or any(a in sys.argv for a in ('--force', '--send', '--dry'))   # в другие дни — только файл сроков и лимитов для кнопки на странице
os.makedirs(OUT, exist_ok=True)
def save(obj, path):
    """Файл открыт в Excel/Word — сохраняем рядом с номером (2), (3)…"""
    base, ext = os.path.splitext(path)
    for n in range(1, 20):
        p = path if n == 1 else f'{base} ({n}){ext}'
        try: obj.save(p); return p
        except PermissionError: continue
    raise PermissionError(path)
import re as _re
def embed(name, value):
    """Вписывает в страницу const NAME = значение; (LIMX — Excel для кнопки, WEEKP — предложение недели)."""
    html = open(PAGE, encoding='utf-8').read()
    html, k = _re.subn(r'const ' + name + r' = [^\n]*?;(?=[ \t]*//)', lambda m: f'const {name} = {value};', html, count=1)
    if not k: sys.exit(f'page has no const {name}')
    tmpp = PAGE + '.tmp'; open(tmpp, 'w', encoding='utf-8').write(html); os.replace(tmpp, PAGE)
def export():
    tmp = os.path.join(tempfile.gettempdir(), 'svetofor_week.json')
    r = subprocess.run(['node', os.path.join(HERE, 'export_week.js'), PAGE, tmp], capture_output=True, text=True, encoding='utf-8')
    if r.returncode: sys.exit('node failed: ' + r.stderr[-800:])
    return json.load(open(tmp, encoding='utf-8'))

# Предложение недели. Считаем один раз — при первом запуске недели (обычно понедельник, 06:00) от того, что тогда стояло в 1С,
# и держим до следующего понедельника. Если за неделю новые срок или лимит внесли в 1С — страница видит это и не урезает снова.
MON = today - dt.timedelta(days=today.weekday())
WKDIR = os.path.join(SC, 'data', 'live', 'weeks'); os.makedirs(WKDIR, exist_ok=True)
WK = os.path.join(WKDIR, f'{MON}.json')
embed('WEEKP', 'null')
# Баллы поведения (0–20) по главной карточке 1С: data/live/points.json.
# Копятся: +5 за каждый закрытый конец месяца с баллом от 80 (не больше 20). Первый раз — по концам месяцев 2026 года.
# Тратятся (решение встречи 10.12.2026): 1 балл = 1 день на оплату просрочки. Каждый день опоздания списывает 1 балл, пока баллов хватает
# («шанс»: клиент жёлтый, срок не трогаем). Баллы закончились или их не было — «чёрный список»: сразу минус 20% срока, потом ещё 20% каждые 10 дней.
# Отгрузку баллы не открывают.
PTF = os.path.join(SC, 'data', 'live', 'points.json')
PL = json.load(open(PTF, encoding='utf-8')) if os.path.exists(PTF) else None
SNAPK = ('T', 'cur', 'nT', 'nL', 'tw', 'lw')
def pts_earn(rows, E_):
    """Начислить за закрытые концы месяцев, которых ещё нет в журнале. Возвращает журнал."""
    pl = PL or {'me': {}, 'pts': {}, 'log': {}}
    for x in rows:
        mc = x['mc']
        if not mc: continue
        done = pl['me'].get(mc)
        p = pl['pts'].get(mc, 0)
        for m, sc in x['mes']:
            if done and m <= done: continue
            spent_m = any(e[1] < 0 and e[0][:7] == m for e in pl['log'].get(mc, []))   # в этом месяце тратил баллы — за него +5 не даём
            if sc >= E_['ptsMin'] and p < E_['ptsCap'] and not spent_m:
                add = min(E_['ptsAdd'], E_['ptsCap'] - p); p += add
                pl['log'].setdefault(mc, []).append([m, add, f'конец месяца: балл {sc}'])
            done = max(done or m, m)
        pl['pts'][mc] = p
        if done: pl['me'][mc] = done
    return pl
def late_days(x):
    """Дней опоздания против срока, от которого считает страница (июнь 2026; не задан — 30). Предоплата и «не проверяем» — 0."""
    l = x['lim']
    if not l or l['nt'] or l['pre']: return 0
    return l['late'] if 'late' in l else max(0, x['a'] - l['T0'])   # как на странице: срок на день отгрузки, запас дней
def pts_settle(pl, rows):
    """1 балл = 1 день на оплату без наказания: каждый день опоздания списывает 1 балл, пока баллы есть. Возвращает, скольким списали.
    pl['gr'] — сколько баллов уже ушло на текущее опоздание (защита = gr + остаток); pl['out'] — месяцы, когда защита кончилась."""
    gr = pl.setdefault('gr', {}); out = pl.setdefault('out', {}); n = 0
    pl.pop('offers', None); pl.pop('exc', None)                                # правила до 10.12.2026 (баллы при покупке, «извинение»)
    by = {x['mc']: x for x in rows if x['mc'] and x['lim']}
    for mc in [m for m in gr if m in by and not late_days(by[m])]: del gr[mc]      # оплатил — опоздание закончилось (клиента сегодня нет в данных — не трогаем)
    for mc, x in by.items():
        late = late_days(x)
        if not late: continue
        used = gr.get(mc, 0); p = pl['pts'].get(mc, 0)
        if late < used: used = gr[mc] = late                                   # опоздание сократилось (оплатил часть): новые дни опоздания снова стоят баллов
        take = min(p, late - used)
        if take > 0:
            pl['pts'][mc] = p - take; used = gr[mc] = used + take; n += 1
            pl['log'].setdefault(mc, []).append([str(today), -take, f'опаздывает на {late} дн.: дни на оплату'])
        if late > used and used:                                               # защита кончилась: месяцы этого опоздания — «не покрыто»
            d0 = str(today - dt.timedelta(days=late))
            ms = {str(today)[:7]} | {e[0][:7] for e in pl['log'].get(mc, []) if e[1] < 0 and e[0] >= d0}
            out[mc] = sorted(set(out.get(mc, [])) | ms)
    return n
def pts_save(pl):
    tmpf = PTF + '.tmp'; json.dump(pl, open(tmpf, 'w', encoding='utf-8'), ensure_ascii=False); os.replace(tmpf, PTF)
# Баллы поведения — один расчёт (решение 15.12.2026): страница сама прогоняет их по дням с января 2024 (simPoints в page.html) —
# один и тот же результат на любом компьютере и для любого дня «Истории». Сюда приходит готовый результат на сегодня, вписываем его в страницу.
# Журнал data/live/points.json больше не ведётся (файл не трогаем; функции pts_earn / pts_settle выше оставлены для справки).
for _n in ('PTS', 'PGR', 'PUSED'): embed(_n, 'null')   # чтобы страница посчитала заново, а не взяла вписанное в прошлый раз
E0 = export()
embed('PTS', json.dumps(E0['pts'], ensure_ascii=False, separators=(',', ':')))
embed('PGR', json.dumps(E0['gr'], ensure_ascii=False, separators=(',', ':')))
embed('PUSED', json.dumps(E0['used'], ensure_ascii=False, separators=(',', ':')))   # месяцы, когда баллов хватило на опоздание: после них нет испытательного месяца
print('behaviour points (replay from Jan 2024):', sum(1 for v in E0['pts'].values() if v), 'cards with points;', len(E0['gr']), 'charged for the current lateness')
if not os.path.exists(WK):
    E0 = export()
    snap = {x['mc']: {k: x['lim'][k] for k in SNAPK}
            for x in E0['rows'] if x['mc'] and x['lim'] and not x['lim']['nt']}
    json.dump(snap, open(WK, 'w', encoding='utf-8'), ensure_ascii=False)
    print('week proposal saved:', os.path.basename(WK), len(snap), 'cards')
embed('WEEKP', json.dumps(json.load(open(WK, encoding='utf-8')), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/'))
E = export(); R = E['rows']; H = E['H']
_snap = json.load(open(WK, encoding='utf-8'))
_new = {x['mc']: {k: x['lim'][k] for k in SNAPK}
        for x in R if x['mc'] and x['lim'] and not x['lim']['nt'] and x['mc'] not in _snap}
if _new:   # клиент, которого не было в понедельник (новый или сменилась главная карточка), — фиксируем с первого дня, где он появился
    _snap.update(_new); json.dump(_snap, open(WK, 'w', encoding='utf-8'), ensure_ascii=False)
    embed('WEEKP', json.dumps(_snap, ensure_ascii=False, separators=(',', ':')).replace('</', '<' + chr(92) + '/'))
    print('week proposal: added', len(_new), 'cards'); E = export(); R = E['rows']
RUG = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
DAY = f'{today.day} {RUG[today.month - 1]} {today.year}'
COLW = ['красный', 'жёлтый', 'зелёный']; GL = ['✕', '!', '✓']
usd = lambda x: '—' if x is None else ('−$' if x < 0 else '$') + f'{abs(round(x)):,}'.replace(',', ' ')
cap = lambda s: s[:1].upper() + s[1:] if s else s
dot = lambda s: s if s.endswith('.') else s + '.'

def term_now(l): return 'не проверяем' if l['nt'] else 'предоплата' if l['pre'] else 'не задан' if not l['T'] else l['T']
def lim_now(l): return 'не проверяем' if l['nt'] else 'предоплата' if l['pre'] else l['cur'] if l['cur'] else 'не задан'
def lim_new(l): return 'не проверяем' if l['nt'] else 'предоплата' if (l['pre'] and not l.get('back')) or l['nL'] == 1 else l['nL'] if l['nL'] is not None else 'не считаем'
def term_new(l): return 'не проверяем' if l['nt'] else 'предоплата' if l['pre'] and not l.get('back') else l['nT']
def cut(x):
    l = x['lim']
    if l['pre'] or l['nt']: return False
    return (l['nT'] < l['T'] if l['T'] else l['nT'] == 0) or (l['cur'] > 1 and l['nL'] is not None and l['nL'] < l['cur']) or (l['cur'] == 0 and l['nL'] is not None and l['D'] > l['nL'] and x['a'] > l['T0'])
def raised(x):
    l = x['lim']
    return l.get('back') or (l['T'] and l['nT'] > l['T']) or (l['cur'] > 1 and l['nL'] is not None and l['nL'] > l['cur'])
def arrow(a, b, money=False):
    f = (lambda v: usd(v) if isinstance(v, (int, float)) else v) if money else (lambda v: v)
    return str(f(a)) if a == b else f'{f(a)} → {f(b)}'

green_bad = sorted([x for x in R if x['col'] == 2 and x['sig']], key=lambda x: (x['sc'], -x['d']))
cuts = sorted([x for x in R if cut(x) and not (x['col'] == 2 and x['sig'])], key=lambda x: -x['lim']['D'])
cnt = [sum(x['col'] == c for x in R) for c in range(3)]
kind = lambda x: ((x['lim'] or {}).get('can') or {}).get('kind')
chance = [x for x in R if kind(x) == 'grace']; black = [x for x in R if kind(x) == 'black']   # опаздывают: есть дни на оплату / дней нет

# ---------------- Excel «Новые сроки и лимиты для 1С» (кнопка на странице и файл для группы) ----------------
# Одна строка — главная карточка 1С. Строится каждый день от предложения недели; уже внесённое в 1С помечено «✓ внесено».
F = {c: PatternFill('solid', fgColor=h) for c, h in enumerate(['F8D3D0', 'FCEBB6', 'D5EDD8'])}
HEAD = PatternFill('solid', fgColor='1F3A5F'); BAND = PatternFill('solid', fgColor='F3F5F8')
DOWN = Font(color='B42318', bold=True); UP = Font(color='1A7F37', bold=True); DONE = Font(color='1A7F37')
thin = Side(style='thin', color='D0D5DD'); BOX = Border(top=thin, bottom=thin, left=thin, right=thin)
WRAP = Alignment(wrap_text=True, vertical='top'); MID = Alignment(horizontal='center', vertical='top', wrap_text=True)

def t_change(l):
    if l['tDone']: return '✓ внесено'
    if l.get('back'): return f"вернуть на кредит: {l['nT']} дн."
    if l['pre']: return 'предоплата — оставляем'
    if l.get('code'): return ('отгрузки остановлены' if l['code'] == 'stop' else 'предоплата') + f" (срок {l['T']}) — оставляем"   # срок 7 и 1 в 1С — коды, не дни
    if not l['T']: return f"внести {l['nT']} дн." if l['nT'] else 'только предоплата'
    d = l['nT'] - l['T']
    return 'без изменений' if not d else (f'короче на {-d} дн.' if l['nT'] else 'только предоплата') if d < 0 else f'вернуть {l["nT"]} дн. (длиннее на {d})'
def l_change(l):
    if l['lDone']: return '✓ внесено'
    if l.get('back'): return f"вернуть на кредит: {usd(l['nL'])}"
    if l['pre']: return 'предоплата — оставляем'
    if l['nL'] is None: return 'не считаем'
    if l['nL'] == 1: return 'только предоплата'
    if not l['cur']: return f"внести {usd(l['nL'])}" + (' — долг уже больше' if l['D'] > l['nL'] else '')
    d = l['nL'] - l['cur']
    return 'без изменений' if not d else f'ниже на {usd(-d)}' if d < 0 else f'выше на {usd(d)}'
def tone(t): return DONE if t.startswith('✓') else DOWN if t.startswith(('короче', 'ниже', 'только')) or 'долг уже больше' in t else UP if t.startswith(('длиннее', 'выше', 'вернуть')) else None

def limits_wb():
    wb = Workbook(); w = wb.active; w.title = 'Для 1С'
    w['A1'] = f'Новые сроки оплаты и лимиты долга — внести в карточки 1С (неделя с {MON.day} {RUG[MON.month - 1]} {MON.year})'
    w['A1'].font = Font(size=14, bold=True, color='1F3A5F')
    head = ['Код карточки 1С', 'Карточка 1С', 'Группа 1С (если срок/лимит на группе)', 'Менеджер', 'Цвет',
            'Срок-база, дн. (июнь 2026 или новый срок от отдела продаж)', 'Срок сейчас в 1С, дн.', 'НОВЫЙ СРОК, дн.', 'Почему такой срок', 'Срок: что меняем',
            'Лимит сейчас', 'НОВЫЙ ЛИМИТ', 'Почему такой лимит', 'Лимит: что меняем', 'Баллы поведения (0–20): 1 балл = 1 день на оплату при опоздании']
    widths = [12, 32, 18, 18, 12, 13, 10, 10, 44, 16, 13, 16, 44, 18, 44]
    for j, (h, wd) in enumerate(zip(head, widths), 1):
        c = w.cell(2, j, h); c.fill = HEAD; c.font = Font(color='FFFFFF', bold=True); c.alignment = MID; c.border = BOX
        w.column_dimensions[get_column_letter(j)].width = wd
    w.row_dimensions[2].height = 32
    sel = [x for x in R if x['lim'] and not x['lim']['nt'] and x['mc']]
    done = lambda x: x['lim']['tDone'] or x['lim']['lDone']
    sel.sort(key=lambda x: (0 if cut(x) else 1 if raised(x) else 2 if done(x) else 3, x['n']))
    for n, x in enumerate(sel):
        l = x['lim']; rr = 3 + n; tc, lc = t_change(l), l_change(l)
        newL = 1 if (l['pre'] and not l.get('back')) or l['nL'] == 1 else l['nL'] if l['nL'] is not None else '—'
        vals = [x['mc'], x['mcn'], x['grp'] or '', x['m'] or '—', f"{GL[x['col']]} {COLW[x['col']]}",
                l.get('TB') or 'не задан', term_now(l), 0 if l['pre'] and not l.get('back') else l['nT'], l['tw'], tc, lim_now(l), newL, l['lw'], lc,
                '' if l.get('P') is None else f"{l['P']}. {l['can']['t']}" if l.get('can') else l['P']]
        for j, v in enumerate(vals, 1):
            c = w.cell(rr, j, v); c.border = BOX; c.alignment = MID if j in (1, 5, 6, 7, 8) else WRAP
            if j in (11, 12) and isinstance(v, (int, float)): c.number_format = '"$"#,##0'
            if n % 2: c.fill = BAND
        w.cell(rr, 5).fill = F[x['col']]
        for j in (8, 12): w.cell(rr, j).font = Font(bold=True, size=12)
        if newL == 1: w.cell(rr, 12).number_format = '0" (предоплата)"'
        for j, t in ((10, tc), (14, lc)):
            f = tone(t)
            if f: w.cell(rr, j).font = f
    w.auto_filter.ref = f'A2:O{2 + len(sel)}'; w.sheet_view.zoomScale = 90
    return wb, len(sel)

LNAME = f'Новые сроки и лимиты для 1С — {MON}.xlsx'
wbL, nL_rows = limits_wb()
import base64
buf = io.BytesIO(); wbL.save(buf)
embed('LIMX', json.dumps({'name': LNAME, 'b64': base64.b64encode(buf.getvalue()).decode()}))
print('1C file embedded in the page:', LNAME, nL_rows, 'cards')
if not WEEKLY: sys.exit(0)
xl = save(wbL, os.path.join(OUT, LNAME))

# ---------------- Word: письма менеджерам ----------------
doc = Document(); st = doc.styles['Normal']; st.font.name = 'Calibri'; st.font.size = Pt(11)
doc.add_heading(f'Письма менеджерам — {DAY}', 1)
_seen = set(); letters = [x for x in green_bad + chance + cuts if not (x['n'] in _seen or _seen.add(x['n']))]
doc.add_paragraph(f'Зелёные клиенты, которые идут не туда ({len(green_bad)}); клиенты в просрочке, у которых есть дни на оплату за баллы поведения ({len(chance)}); клиенты, кому предлагаем урезать срок или лимит ({len(cuts)}). По менеджерам.')
by = {}
for x in letters: by.setdefault(x['m'] or 'Менеджер не указан', []).append(x)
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
        for a, b in [('Долг сегодня', usd(x['d'])), *([('Тара не возвращена', f"{x['tr']} шт.")] if x['tr'] > 1 else []),
                     ('Самая старая неоплаченная отгрузка ждёт', f"{x['a']} дн." + (f" (обычно {round(x['usual'])})" if x['usual'] is not None else '')),
                     ('Срок оплаты в 1С: сейчас → предлагаем', str(arrow(term_now(l), term_new(l))) + (' дн.' if isinstance(term_new(l), int) else '')),
                     ('Лимит долга в 1С: сейчас → предлагаем', str(arrow(lim_now(l), lim_new(l), True))),
                     *([('Прибыль за последние 12 мес.', usd(x['ep']) + (f" (после отката {usd(x['ok'])})" if x['ok'] else ''))] if E.get('useProfit') else []),
                     ('Покупки за 3 мес. к тем же месяцам год назад', 'год назад не покупал' if x['g3'] is None else f"{round(x['g3'])}%"),
                     (f'Прогноз на {H} мес.', f"{x['fc']['txt']}, уверенность {round(100 * x['fc']['p'])}%" if x['fc'] else '—')]:
            c = t.add_row().cells; c[0].text = a; c[1].text = b
        doc.add_paragraph('Прошу ответить, что сделано, до конца недели.')
wd = os.path.join(OUT, f'Письма менеджерам — {today}.docx'); wd = save(doc, wd)

print('weekly report:', os.path.basename(xl), '| cards', nL_rows, '| greens going wrong', len(green_bad), '| cuts', len(cuts), '| chance', len(chance), '| letters', len(letters))

# ===== Telegram: бот отправляет Excel с короткой сводкой =====
# Настройка — файл _tg_bot.env рядом (в git не попадает): TG_BOT_TOKEN=... и TG_CHAT_ID=... (группа менеджеров).
# Нет файла — не отправляем. По понедельникам отправляет сам; в другой день — только с --send. --dry — показать текст, не отправляя.
def caption():
    ups = [x for x in R if raised(x)]
    act = collections.Counter(x['m'] or 'без менеджера' for x in letters)
    lines = [f'Профиль клиентов — неделя с {MON.day} {RUG[MON.month - 1]} {MON.year}',
             f'Сейчас: ✓ зелёных {cnt[2]} · ! жёлтых {cnt[1]} · ✕ красных {cnt[0]}.', '',
             f'⚠ Зелёные, которые пошли не туда: {len(green_bad)}.',
             f'⏳ Шанс — в просрочке, но есть дни на оплату (баллы поведения): {len(chance)}. Чёрный список — дней нет: {len(black)}.',
             (f'✂ Срок или лимит ниже, чем сейчас в 1С: {sum(bool(cut(x)) for x in R)}.' if E.get('base') else f'✂ Сократить срок или лимит: {sum(bool(cut(x)) for x in R)}.'),
             (f'⬆ Срок или лимит выше, чем сейчас в 1С: {len(ups)}.' if E.get('base') else f'⬆ Можно повысить срок или лимит: {len(ups)}.'), '',
             'Клиенты, с которыми надо работать, по менеджерам:',
             *[f'• {m} — {n}' for m, n in act.most_common()], '',
             'Менеджеры, откройте Excel и найдите своих клиентов (фильтр по столбцу «Менеджер»): '
             'срок и лимит сейчас → НОВЫЕ и почему. Согласуйте с клиентом и внесите в 1С; до пятницы ответьте, что сделано.']
    t = '\n'.join(lines)
    return t if len(t) <= 1024 else t[:1000].rsplit('\n', 1)[0] + '\n…'

def tg_send(path, text):
    env = os.path.join(HERE, '_tg_bot.env')
    if not os.path.exists(env): print('telegram: no _tg_bot.env — not sent'); return
    kv = dict(l.strip().split('=', 1) for l in open(env, encoding='utf-8-sig') if '=' in l and not l.strip().startswith('#'))
    tok, chat = kv.get('TG_BOT_TOKEN', '').strip(), kv.get('TG_CHAT_ID', '').strip()
    if not tok or not chat: print('telegram: TG_BOT_TOKEN / TG_CHAT_ID empty — not sent'); return
    import urllib.request, uuid
    b = uuid.uuid4().hex; name = os.path.basename(path); ascii_name = f'Novye_sroki_i_limity_1C_{MON}.xlsx'
    def part(k, v): return f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode('utf-8')
    body = part('chat_id', chat) + part('caption', text) + \
        f'--{b}\r\nContent-Disposition: form-data; name="document"; filename="{ascii_name}"; filename*=UTF-8\'\'{urllib.parse.quote(name)}\r\n' \
        f'Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n'.encode('utf-8') + \
        open(path, 'rb').read() + f'\r\n--{b}--\r\n'.encode('utf-8')
    req = urllib.request.Request(f'https://api.telegram.org/bot{tok}/sendDocument', data=body,
                                 headers={'Content-Type': f'multipart/form-data; boundary={b}'})
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=60).read())
        if r.get('ok'):
            open(SENT, 'w').write(dt.datetime.now().isoformat(timespec='seconds')); print('telegram: sent')
        else: print(f'telegram: error {r}')
    except Exception as e:   # не отправилось — страница и файлы уже собраны, обновление не роняем
        print('telegram: error', str(e).replace(tok, '***'))

# Один раз за неделю: отметка data/live/weeks/<понедельник>.sent — повторный запуск в понедельник второй раз не шлёт.
# --send — отправить всё равно (проверка); --nosend — не отправлять (так запускает setup.py).
SENT = os.path.join(WKDIR, f'{MON}.sent')
if '--dry' in sys.argv: print(caption())
elif '--send' in sys.argv or (today.weekday() == 0 and '--nosend' not in sys.argv and not os.path.exists(SENT)): tg_send(xl, caption())
