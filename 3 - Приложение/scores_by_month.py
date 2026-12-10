"""Excel для директора: балл и цвет каждого клиента на конец каждого месяца (янв 2024 – последний закрытый месяц).
Правила считает сама страница (scores_by_month.js запускает её JS в Node): без прибыли (по умолчанию) и с прибылью.
Запуск: python scores_by_month.py   → «Баллы клиентов по месяцам — <период>.xlsx» в главной папке (в git не попадает)."""
import json, os, subprocess, sys, tempfile
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

APP = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(APP)
PAGE = os.path.join(ROOT, 'Профиль клиентов.html')
RU = ['янв', 'фев', 'мар', 'апр', 'май', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек']
COLW = ['красный', 'жёлтый', 'зелёный']
FILL = [PatternFill('solid', fgColor=c) for c in ('F4B6B0', 'FFE699', 'B7E1B0')]
HEAD = PatternFill('solid', fgColor='1F3864'); HF = Font(bold=True, color='FFFFFF')
THIN = Side(style='thin', color='D9D9D9'); BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def run(settings):
    out = os.path.join(tempfile.gettempdir(), f'scores_{os.getpid()}.json')
    env = dict(os.environ); env.pop('SVET_SETTINGS', None)
    if settings: env['SVET_SETTINGS'] = json.dumps(settings)
    subprocess.run(['node', os.path.join(APP, 'scores_by_month.js'), PAGE, out], check=True, env=env, stdout=subprocess.DEVNULL)
    d = json.load(open(out, encoding='utf-8')); os.remove(out); return d


def header(ws, row, names, widths):
    for j, (n, w) in enumerate(zip(names, widths), 1):
        c = ws.cell(row, j, n); c.fill = HEAD; c.font = HF; c.border = BORDER
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.row_dimensions[row].height = 32


def main():
    A, B = run(None), run({'useProfit': 1})          # A — без прибыли (по умолчанию), B — с прибылью
    M = A['months']; n = len(M) - (1 if A['partial'] else 0)   # последний месяц на странице — «сегодня», не конец месяца
    lab = [f'{RU[int(m[5:]) - 1]} {m[2:4]}' for m in M[:n]]
    period = f'{lab[0]} – {lab[-1]}'
    ca, cb = A['clients'], B['clients']
    ks = [k for k, c in enumerate(ca) if any(x is not None for x in c['sc'][:n])]
    ks.sort(key=lambda k: (-(ca[k]['sc'][n - 1] if ca[k]['sc'][n - 1] is not None else -1), ca[k]['n']))
    wb = Workbook()

    def matrix(ws, cl, title):
        ws.cell(1, 1, title).font = Font(bold=True, size=13)
        ws.cell(2, 1, 'В ячейке — балл из 100 на конец месяца (округлён вниз), заливка — цвет клиента. Пусто — клиент в тот месяц не оценивался: 12 месяцев без покупок или ещё не клиент.').font = Font(color='595959')
        header(ws, 3, ['Клиент', 'Менеджер', 'Код 1С'] + lab, [42, 20, 12] + [7.5] * n)
        for r, k in enumerate(ks, 4):
            c = cl[k]
            ws.cell(r, 1, c['n']); ws.cell(r, 2, c['m']); ws.cell(r, 3, c['mc'])
            for i in range(n):
                if c['sc'][i] is None: continue
                x = ws.cell(r, 4 + i, int(c['sc'][i])); x.fill = FILL[c['col'][i]]; x.alignment = Alignment(horizontal='center'); x.border = BORDER
        ws.freeze_panes = 'D4'; ws.auto_filter.ref = f'A3:{get_column_letter(3 + n)}{3 + len(ks)}'

    ws = wb.active; ws.title = 'Без прибыли'
    matrix(ws, ca, f'Балл клиентов по месяцам, {period}. Прибыль в балле НЕ учитывается (так считает страница сейчас)')
    matrix(wb.create_sheet('С прибылью'), cb, f'Балл клиентов по месяцам, {period}. Прибыль в балле учитывается (до 30 баллов из 100)')

    ws = wb.create_sheet('Итог по месяцам')
    ws.cell(1, 1, 'Сколько клиентов какого цвета на конец месяца').font = Font(bold=True, size=13)
    header(ws, 3, ['Месяц', 'Оценено клиентов', 'Без прибыли: зелёных', 'жёлтых', 'красных', 'средний балл',
                   'С прибылью: зелёных', 'жёлтых', 'красных', 'средний балл'], [10, 12, 13, 10, 10, 10, 13, 10, 10, 10])
    for i in range(n):
        row = [lab[i]]
        for cl in (ca, cb):
            sc = [c['sc'][i] for c in cl if c['sc'][i] is not None]; col = [c['col'][i] for c in cl if c['col'][i] is not None]
            if cl is ca: row.append(len(sc))
            row += [col.count(2), col.count(1), col.count(0), round(sum(sc) / len(sc), 1) if sc else None]
        for j, v in enumerate(row, 1): ws.cell(4 + i, j, v).border = BORDER
        for j, f in ((3, 2), (4, 1), (5, 0), (7, 2), (8, 1), (9, 0)): ws.cell(4 + i, j).fill = FILL[f]
    ws.freeze_panes = 'A4'

    ws = wb.create_sheet('Данные')
    names = ['Клиент', 'Менеджер', 'Код 1С', 'Месяц (конец)', 'Балл без прибыли', 'Цвет без прибыли', 'Балл с прибылью', 'Цвет с прибылью',
             'Платит быстро (из 50 или 57)', 'Растёт (из 28,6)', 'Покупает регулярно (из 14,3)', 'Возвращает тару (из 7,1)',
             'Балл без «всегда красный»', 'Почему всегда красный', 'Ждёт оплаты, дн.', 'Долг на конец месяца, $', 'Сигнал «пошёл не туда»',
             'С прибылью: платит (из 35 или 40)', 'прибыль (из 30)', 'растёт (из 20)', 'регулярно (из 10)', 'тара (из 5)']
    header(ws, 1, names, [42, 20, 12, 11, 9, 11, 9, 11, 11, 9, 11, 10, 11, 34, 9, 12, 30, 11, 9, 9, 9, 9])
    r = 2
    for k in ks:
        a, b = ca[k], cb[k]
        for i in range(n):
            if a['sc'][i] is None: continue
            pa, pb = a['pt'][i], b['pt'][i]
            why = '; '.join(w for f, w in ((a['stuck'][i], 'долг старше 180 дн. от $1 000'), (a['late'][i], 'ждёт дольше срока из 1С'), (a['over'][i], 'долг больше лимита из 1С')) if f)
            row = [a['n'], a['m'], a['mc'], f'{M[i]}', int(a['sc'][i]), COLW[a['col'][i]], int(b['sc'][i]), COLW[b['col'][i]],
                   pa[0], pa[2], pa[3], pa[4], a['raw'][i] if why else None, why, a['a'][i], a['d'][i], a['sig'][i],
                   pb[0], pb[1], pb[2], pb[3], pb[4]]
            for j, v in enumerate(row, 1): ws.cell(r, j, v)
            ws.cell(r, 6).fill = FILL[a['col'][i]]; ws.cell(r, 8).fill = FILL[b['col'][i]]
            r += 1
    ws.freeze_panes = 'A2'; ws.auto_filter.ref = f'A1:{get_column_letter(len(names))}{r - 1}'

    ws = wb.create_sheet('Как читать'); ws.column_dimensions['A'].width = 130
    text = [
        f'Балл клиентов САМ ПЛАСТ по месяцам, {period}. Данные 1С на {A["asof"][:10]}.',
        '',
        'Что в файле',
        '• «Без прибыли» — балл на конец каждого месяца по правилам страницы «Профиль клиентов» сейчас: оплата 50 (57 без тары), рост 28,6, регулярность 14,3, тара 7,1.',
        '• «С прибылью» — то же, но прибыль в балле учитывается: оплата 35 (40 без тары), прибыль 30, рост 20, регулярность 10, тара 5.',
        '• «Итог по месяцам» — сколько зелёных, жёлтых и красных в каждом месяце в обоих вариантах.',
        '• «Данные» — одна строка на клиента и месяц: балл, цвет, части балла, причина «всегда красный», дни ожидания оплаты, долг. Удобно для сводной таблицы.',
        '',
        'Цвет',
        '• Зелёный от 70, красный ниже 50, между ними жёлтый. Буфер 5 баллов от цвета прошлого месяца: зелёный остаётся зелёным до 65, жёлтый становится зелёным с 75.',
        '  Поэтому один и тот же балл (например 67) у одного клиента зелёный, у другого жёлтый.',
        '• Всегда красный, балл не выше 49: долг старше 180 дней больше $1 000; самая старая неоплаченная отгрузка ждёт дольше срока из 1С; долг больше лимита из 1С.',
        '',
        'Что важно знать',
        '• Все месяцы пересчитаны СЕГОДНЯШНИМИ правилами. В прошлом клиентов по этим правилам не оценивали, это взгляд назад.',
        '• Для прошлых месяцев «ждёт дольше срока» и «долг больше лимита» проверяются по сроку и лимиту, которые стоят в 1С СЕГОДНЯ.',
        '  Если срок клиента меняли (например 31 → 21 день), в прошлых месяцах он может быть красным строже или мягче, чем был бы тогда.',
        '• Последний столбец — конец последнего закрытого месяца. Сегодняшний балл — на странице «Профиль клиентов».',
        '• Клиент без покупок за 12 месяцев в этом месяце не оценивается — ячейка пустая.',
        '• Клиент = одна или несколько карточек 1С (группы, «Тара», «Давальческий» объединены). «Код 1С» — главная карточка.',
    ]
    for i, t in enumerate(text, 1):
        c = ws.cell(i, 1, t); c.alignment = Alignment(wrap_text=True, vertical='top')
        if i == 1 or t in ('Что в файле', 'Цвет', 'Что важно знать'): c.font = Font(bold=True, size=12)

    out = os.path.join(ROOT, f'Баллы клиентов по месяцам — {period}.xlsx')
    wb.save(out)
    print('клиентов', len(ks), 'месяцев', n, 'строк данных', r - 2); print(out)


if __name__ == '__main__':
    main()
