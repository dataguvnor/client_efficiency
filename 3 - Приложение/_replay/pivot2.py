# -*- coding: utf-8 -*-
import sys, win32com.client as W
sys.stdout.reconfigure(encoding='utf-8')
import os
path = os.environ.get('OUTX') or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'Баллы поведения — прогон с 1 сентября 2026.xlsx')
xl = W.gencache.EnsureDispatch(W.DispatchEx('Excel.Application')); xl.Visible = False; xl.DisplayAlerts = False
try:
    wb = xl.Workbooks.Open(path); src = wb.Worksheets('Данные')
    last = src.Cells(src.Rows.Count, 1).End(-4162).Row
    cache = wb.PivotCaches().Create(1, src.Range(src.Cells(1, 1), src.Cells(last, src.Cells(1, src.Columns.Count).End(-4159).Column)))
    ws = wb.Worksheets.Add(Before=wb.Worksheets(1)); ws.Name = 'Сводная'
    pt = cache.CreatePivotTable(ws.Range('A13'), 'Сводная')   # фильтры — строки 9–11, A1–A8 свободны
    for nm, val in (('Правила', 'вариант Б (диапазоны балла)'), ('Блокировка 1С с 31 авг.', 'да'), ('Баллы поведения', 'с баллами')):   # переключатели сверху
        f = pt.PivotFields(nm); f.Orientation = 3; f.EnableMultiplePageItems = False; f.CurrentPage = val
    pt.PivotFields('Клиент').Orientation = 1
    wf = pt.PivotFields('Неделя'); wf.Orientation = 2
    import datetime as dt
    for i in range(14):
        wf.PivotItems(f"{dt.date(2026, 8, 31) + dt.timedelta(7 * i):%d.%m}").Position = i + 1   # недели по порядку
    for f, cap, fmt in (('Баллы поведения (0–20)', 'Пов. ', '0'), ('Балл (0–100)', 'Балл ', '0'), ('Срок, дн.', 'Срок ', '0'), ('Лимит, $', 'Лимит ', '#,##0'), ('Покупки за неделю, $', 'Покупки ', '#,##0'), ('Покупки в жизни, $', 'В жизни ', '#,##0')):
        pt.AddDataField(pt.PivotFields(f), cap, -4157).NumberFormat = fmt
    pt.DataPivotField.Orientation = 2; pt.DataPivotField.Position = 2      # под каждой неделей: баллы, срок, лимит, покупки
    pt.ColumnGrand = False; pt.RowGrand = False; pt.RowAxisLayout(1)
    rules = pt.PivotFields('Правила')
    if rules.PivotItems().Count != 4:
        raise ValueError('Фильтр «Правила» должен содержать четыре варианта')
    ws.Range('A1').Value = 'Прогон с 31 августа по 6 декабря 2026. Срок и лимит на старте — из 1С. Все четыре правила — в фильтре; описание — на листе «Сравнение».'
    ws.Range('A2').Value = 'Пов. — баллы поведения 0–20 · Балл — 0–100 · Срок — дней · Лимит — $ (1 = только предоплата, 0 = не задан) · Покупки — $ за неделю'
    ws.Range('A1').Font.Bold = True
    pt.TableRange1.Font.Size = 9
    ws.Columns('A').ColumnWidth = 30
    last_col = pt.TableRange1.Column + pt.TableRange1.Columns.Count - 1
    for j in range(2, last_col + 1):
        cap = ws.Cells(pt.TableRange1.Row + 2, j).Value or ''
        ws.Columns(j).ColumnWidth = 7.5 if 'Лимит' in cap or 'Покупки' in cap or 'В жизни' in cap else 4.5
    # стрелки и цвета: каждое значение против той же колонки прошлой недели (6 колонок левее)
    r0 = pt.DataBodyRange.Row; r1 = r0 + pt.DataBodyRange.Rows.Count - 1
    rng = ws.Range(ws.Cells(r0, 8), ws.Cells(r1, last_col))
    rng.FormatConditions.Delete()
    a, b = ws.Cells(r0, 8).GetAddress(False, False), ws.Cells(r0, 2).GetAddress(False, False)
    for op, fmt, font, fill in (('>', '▲ #,##0', 0x106C00, 0xDDF5E0), ('<', '▼ #,##0', 0x2C2CC0, 0xDDDDFA)):   # BGR
        fc = rng.FormatConditions.Add(Type=2, Formula1=f'=({a}-{b})*({a}<>"")*({b}<>""){op}0')
        fc.NumberFormat = fmt; fc.Font.Color = font; fc.Interior.Color = fill
    for j in range(2, last_col + 1):
        cap = ws.Cells(pt.TableRange1.Row + 2, j).Value or ''
        ws.Columns(j).ColumnWidth = 9 if 'Лимит' in cap or 'Покупки' in cap or 'В жизни' in cap else 5.5
    ws.Range('A2').Value = ws.Range('A2').Value + ' · ▲ зелёный — больше, чем на прошлой неделе, ▼ красный — меньше'
    pt.HasAutoFormat = False                                   # не растягивать колонки при обновлении
    # покупки прогона и в жизни: ПРОМЕЖУТОЧНЫЕ.ИТОГИ(9) над каждой неделей (строка 4); суммы — A4, A6, разница — A8 (скрытые строки не считаются)
    cap_of = lambda j: str(ws.Cells(pt.TableRange1.Row + 2, j).Value or '')
    sim_c = [j for j in range(2, last_col + 1) if cap_of(j).startswith('Покупки')]
    real_c = [j for j in range(2, last_col + 1) if cap_of(j).startswith('В жизни')]
    for j in sim_c + real_c:
        c = ws.Cells(4, j); c.Formula = f'=SUBTOTAL(9,{ws.Cells(r0, j).GetAddress(False, False)}:{ws.Cells(r1, j).GetAddress(False, False)})'
        c.NumberFormat = '#,##0'; c.Font.Bold = True; c.Font.Size = 9; c.Interior.Color = 0xF2E6DD if j in sim_c else 0xDDEBF7
    for j in real_c:                                       # разница за неделю: прогон − жизнь (строка 5)
        c = ws.Cells(5, j); c.Formula = f'={ws.Cells(4, j - 1).GetAddress(False, False)}-{ws.Cells(4, j).GetAddress(False, False)}'
        c.NumberFormat = '+#,##0;-#,##0;0'; c.Font.Size = 9; c.Font.Italic = True
    ws.Cells(3, real_c[0]).Value = 'строка 4 — итог недели · строка 5 — прогон − жизнь'; ws.Cells(3, real_c[0]).Font.Size = 9
    S_ = lambda cs: '=SUM(' + ','.join(ws.Cells(4, j).GetAddress(False, False) for j in cs) + ')'
    for r_lbl, r_val, lbl, f in ((3, 4, 'Покупки прогона за период, $ (сумма итогов недель; без скрытых строк):', S_(sim_c)),
                                 (5, 6, 'Покупки в жизни за те же недели, $:', S_(real_c)),
                                 (7, 8, 'Разница: прогон − жизнь, $:', '=A4-A6')):
        ws.Cells(r_lbl, 1).Value = lbl; ws.Cells(r_lbl, 1).Font.Bold = True
        c = ws.Cells(r_val, 1); c.Formula = f; c.NumberFormat = '+#,##0;-#,##0;0' if r_val == 8 else '#,##0'; c.Font.Bold = True; c.Font.Size = 12
        c.Interior.Color = 0xF2E6DD if r_val == 4 else 0xDDEBF7 if r_val == 6 else 0xDDDDFA
    cols = sim_c
    print('sim cols', len(sim_c), 'real cols', len(real_c), 'A4', ws.Range('A4').Value, 'A6', ws.Range('A6').Value, 'A8', ws.Range('A8').Value)
    ws.Range('B4').Select(); xl.ActiveWindow.FreezePanes = False
    wb.Worksheets('Сводная').Activate(); wb.Save(); wb.Close(); print('pivot ok')
finally:
    xl.Quit()
