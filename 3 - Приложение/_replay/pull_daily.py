"""Собирает дневные движения счёта 4000 и сверяет закрытые месяцы."""
import argparse
import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
APP = HERE.parent
ROOT = APP.parent
START = date(2025, 1, 1)
KEYS = ('net', 'deb', 'pay', 'sale')

# Chalix, параметры D (включительно), E (исключительно).
CHALIX_QUERY = '''ВЫБРАТЬ
  НАЧАЛОПЕРИОДА(Р.Период, ДЕНЬ) КАК Day,
  ВЫРАЗИТЬ(Р.СубконтоДт1 КАК Справочник.Контрагенты).Код КАК Card,
  СУММА(Р.Сумма) КАК Net,
  СУММА(ВЫБОР КОГДА Р.СчетКт.Код <> "4000" ТОГДА Р.Сумма ИНАЧЕ 0 КОНЕЦ) КАК Deb,
  0 КАК Pay,
  СУММА(ВЫБОР КОГДА Р.Регистратор ССЫЛКА Документ.Номенклатура_Реализация ТОГДА Р.Сумма ИНАЧЕ 0 КОНЕЦ) КАК Sale
ИЗ РегистрБухгалтерии.РегистрБухгалтерии.ДвиженияССубконто(&D, &E, , , ) КАК Р
ГДЕ Р.Активность И Р.Период < &E И Р.Организация.Наименование = "SAM PLAST"
  И Р.СчетДт.Код = "4000" И Р.СубконтоДт1 ССЫЛКА Справочник.Контрагенты
СГРУППИРОВАТЬ ПО НАЧАЛОПЕРИОДА(Р.Период, ДЕНЬ), ВЫРАЗИТЬ(Р.СубконтоДт1 КАК Справочник.Контрагенты).Код
ОБЪЕДИНИТЬ ВСЕ
ВЫБРАТЬ
  НАЧАЛОПЕРИОДА(Р.Период, ДЕНЬ),
  ВЫРАЗИТЬ(Р.СубконтоКт1 КАК Справочник.Контрагенты).Код,
  -СУММА(Р.Сумма),
  0,
  СУММА(ВЫБОР КОГДА Р.Регистратор ССЫЛКА Документ.ДДС_ДвиженияКассы
    ИЛИ Р.Регистратор ССЫЛКА Документ.ДДС_ВыпискаБанка ТОГДА Р.Сумма ИНАЧЕ 0 КОНЕЦ),
  0
ИЗ РегистрБухгалтерии.РегистрБухгалтерии.ДвиженияССубконто(&D, &E, , , ) КАК Р
ГДЕ Р.Активность И Р.Период < &E И Р.Организация.Наименование = "SAM PLAST"
  И Р.СчетКт.Код = "4000" И Р.СубконтоКт1 ССЫЛКА Справочник.Контрагенты
СГРУППИРОВАТЬ ПО НАЧАЛОПЕРИОДА(Р.Период, ДЕНЬ), ВЫРАЗИТЬ(Р.СубконтоКт1 КАК Справочник.Контрагенты).Код'''


def months(start, stop):
    day = start
    while day <= stop:
        end = min(stop, day.replace(day=calendar.monthrange(day.year, day.month)[1]))
        yield day, end
        day = end + timedelta(days=1)


def from_chalix(directory, stop):
    for start, end in months(START, stop):
        path = directory / f'4000-{start:%Y-%m}.json'
        for row in json.loads(path.read_text(encoding='utf-8')):
            if not start <= date.fromisoformat(row[0]) <= end:
                raise ValueError(f'Дата за пределами выгрузки: {path.name}, {row[0]}')
            yield row


def from_odata(stop):
    sys.path.insert(0, str(APP))
    import pull_1c as p

    org = next(k for k, v in p.cat('Catalog_Организации').items() if v['Description'] == 'SAM PLAST')
    cards = p.cat('Catalog_Контрагенты')
    for start, end in months(START, stop):
        half = start.replace(day=15)
        windows = [(start, half), (half + timedelta(days=1), end)] if half < end else [(start, end)]
        for first, last in windows:
            endpoint = (
                f"{p.REG}/RecordsWithExtDimensions(StartPeriod=datetime'{first}T00:00:00',"
                f"EndPeriod=datetime'{last}T23:59:59',Condition='AccountDr_Key eq guid''{p.A4}''"
                f" or AccountCr_Key eq guid''{p.A4}''')"
            )
            for x in p.get(endpoint, {}, timeout=900):
                if x.get('Active') is False or x.get('Организация_Key') != org:
                    continue
                day, amount = x['Period'][:10], x['Сумма'] or 0
                dr, cr, kind = x['AccountDr_Key'], x['AccountCr_Key'], p.kind(p.rtype(x))
                if dr == p.A4 and 'Контрагенты' in (x.get('ExtDimensionDr1_Type') or ''):
                    card = cards.get(x['ExtDimensionDr1'], {}).get('Code')
                    yield day, card, amount, amount if cr != p.A4 else 0, 0, amount if kind == 'П' else 0
                if cr == p.A4 and 'Контрагенты' in (x.get('ExtDimensionCr1_Type') or ''):
                    card = cards.get(x['ExtDimensionCr1'], {}).get('Code')
                    yield day, card, -amount, 0, amount if kind == 'О' else 0, 0
            print(f'1C: {first} — {last}', flush=True)


def aggregate(rows):
    totals = defaultdict(lambda: [Decimal(0)] * 4)
    for day, card, *amounts in rows:
        if not card:
            continue
        for i, amount in enumerate(amounts):
            totals[day, card][i] += Decimal(str(amount))
    out = {key: [] for key in KEYS}
    for (day, card), sums in sorted(totals.items()):
        for key, amount in zip(KEYS, sums):
            if cents := round(amount, 2):
                out[key].append([day, card, float(cents)])
    return out


def reconcile(daily):
    score_file = APP / 'score.py'
    source = score_file.read_text(encoding='utf-8')
    score = {'__file__': str(score_file), '__name__': 'score_exec'}
    exec(compile(source[:source.index('# ---------- 4.')], str(score_file), 'exec'), score)
    by_card = score['m'].pivot(index='КодК', columns='Мес', values='Долг')
    opening = by_card['2024-12'].to_dict()
    movements = defaultdict(lambda: defaultdict(float))
    for day, card, value in daily['net']:
        movements[day[:7]][card] += value
    stop = date.fromisoformat(daily['through'])
    asof = score['ASOF'].date()
    html = (ROOT / 'Профиль клиентов.html').read_text(encoding='utf-8')
    page = json.loads(re.search(r'^const DATA = (.*?);\s*$', html, re.M).group(1))
    page_index = {month: i for i, month in enumerate(page['months'])}
    differences, group_differences, closed = [], [], []
    group_checks = 0
    for start, end in months(START, min(stop, asof)):
        month = start.strftime('%Y-%m')
        if end.day != calendar.monthrange(end.year, end.month)[1] or end >= asof:
            break  # текущий месяц на странице — снимок внутри дня
        grouped = defaultdict(float)
        for card, expected in by_card[month].items():
            opening[card] += movements[month].get(card, 0)
            grouped[score['unit_of'][card]] += opening[card]
            delta = round(opening[card] - expected, 2)
            if abs(delta) > 0.05:
                differences.append([month, card, delta])
        i = page_index[month]
        for client in page['clients']:
            expected = client['d'][i]
            if expected is None:
                continue
            group_checks += 1
            delta = round(grouped[client['n']] - expected, 2)
            if abs(delta) > 0.51:  # округление долга до доллара в DATA
                group_differences.append([month, score['main_card'](client['n']), delta])
        closed.append(month)
    return dict(months=closed, card_checks=len(by_card) * len(closed), group_checks=group_checks,
                card_differences=differences, group_differences=group_differences)


def save_json(path, data):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chalix-dir', type=Path, help='Файлы 4000-YYYY-MM.json из Chalix')
    parser.add_argument('--through', type=date.fromisoformat)
    args = parser.parse_args()
    today = datetime.now(timezone(timedelta(hours=5))).date()
    stop = args.through or today
    if not START <= stop <= today:
        parser.error('Дата окончания должна лежать между 01.01.2025 и сегодня')
    rows = from_chalix(args.chalix_dir, stop) if args.chalix_dir else from_odata(stop)
    daily = dict(aggregate(rows), through=stop.isoformat())
    result = reconcile(daily)
    save_json(HERE / 'daily4000.json', daily)
    save_json(HERE / 'daily4000_recon.json', result)
    print('Строки:', {k: len(daily[k]) for k in KEYS})
    print(f"Месяцев {len(result['months'])}, проверок карточек {result['card_checks']}, клиентов {result['group_checks']}, "
          f"расхождения {len(result['card_differences'])} / {len(result['group_differences'])}")


if __name__ == '__main__':
    main()
