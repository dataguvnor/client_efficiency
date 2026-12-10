# -*- coding: utf-8 -*-
"""Страница «Баллы клиентов по дням, месяцам и годам.html» (в главной папке; в git не попадает) — и она же внутри «Профиля клиентов» (кнопка в шапке).
Балл и цвет каждого клиента: по дням (дневник data/live/days), на концы месяцев с января 2024 и на концы лет; без прибыли и с прибылью;
баллы поведения; по нажатию на ячейку — из чего сложился балл и что изменилось. Правила считает сама страница «Профиль клиентов»
(scores_page.js запускает её JS в Node), шаблон — scores_page.html. Запуск: python scores_page.py (после refresh.py)."""
import json, os, subprocess, sys, tempfile

APP = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(APP)
PAGE = os.path.join(ROOT, 'Профиль клиентов.html'); DAYS = os.path.join(ROOT, 'data', 'live', 'days')
OUT = os.path.join(ROOT, 'Баллы клиентов по дням, месяцам и годам.html')


def main():
    tmp = os.path.join(tempfile.gettempdir(), f'scores_page_{os.getpid()}.json')
    env = dict(os.environ); env.pop('SVET_SETTINGS', None)
    r = subprocess.run(['node', os.path.join(APP, 'scores_page.js'), PAGE, DAYS, tmp], env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0: sys.exit('scores_page.js: ' + (r.stderr or r.stdout)[-800:])
    data = open(tmp, encoding='utf-8').read(); os.remove(tmp)
    json.loads(data)                                   # проверка, что данные целые
    tpl = open(os.path.join(APP, 'scores_page.html'), encoding='utf-8').read()
    assert tpl.count('/*DATA*/null') == 1
    html = tpl.replace('/*DATA*/null', data.replace('</', '<\\/'))
    t = OUT + '.tmp'
    open(t, 'w', encoding='utf-8').write(html); os.replace(t, OUT)
    # та же страница — внутрь «Профиля клиентов» (кнопка в шапке): одной строкой, без «<», чтобы не ломать разбор <script>
    lines = open(PAGE, encoding='utf-8').read().split('\n')
    k = [i for i, l in enumerate(lines) if l.startswith('const HIST = ')]
    if len(k) == 1:
        lines[k[0]] = 'const HIST = ' + json.dumps(html, ensure_ascii=False).replace('<', '\\u003c') + ';   // страница «Баллы клиентов по дням, месяцам и годам» — встроена scores_page.py'
        t = PAGE + '.tmp'; open(t, 'w', encoding='utf-8', newline='').write('\n'.join(lines)); os.replace(t, PAGE)
        print('embedded into the main page')
    else: print('main page has no const HIST — not embedded')
    print('scores page:', r.stdout.strip(), '|', round(len(html) / 1e6, 1), 'MB'); print(OUT)


if __name__ == '__main__':
    main()
