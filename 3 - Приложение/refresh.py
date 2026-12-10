# -*- coding: utf-8 -*-
"""Ежедневное обновление «Профиля клиентов».
1. pull_1c.py — читает 1С через OData (только чтение) в data\\live.
2. score.py   — готовит данные по клиентам и собирает страницу «Профиль клиентов.html».
3. weekly.py  — каждый день: Excel «Новые сроки и лимиты для 1С» для кнопки на странице; по понедельникам ещё письма менеджерам (Word)
   в папку «Понедельник», и бот отправляет Excel в Telegram.
4. scores_page.py — страница «Баллы клиентов по дням, месяцам и годам.html» (балл по дням, месяцам, годам; объяснение по нажатию).
Запускается задачей Windows «SamPlast client score refresh» каждый день в 06:00 или файлом «Обновить из 1С.bat».
Если шаг не прошёл, старая страница остаётся как была, а причина пишется в refresh_log.txt.
Старое приложение «Живой балл» (папки 1, 2, 4 и build_app.py) больше не обновляется."""
import os, sys, subprocess, datetime as dt, time, shutil
if os.name != 'nt': os.environ['TZ'] = 'Asia/Tashkent'; time.tzset()   # сервер может жить по UTC: даты и время — по Ташкенту
HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, 'refresh_log.txt')
STEPS = [(HERE, 'pull_1c.py'), (HERE, 'score.py'), (HERE, 'weekly.py')]   # weekly.py: Excel для кнопки — каждый день, письма и Telegram — по понедельникам

def log(msg):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf-8') as f: f.write(line + '\n')

def main():
    t0 = time.time(); log('refresh started')
    env = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8')
    nosend = ['--nosend'] if '--nosend' in sys.argv else []   # setup.py: собрать всё, но в Telegram не слать
    # score.py пересобирает страницу, weekly.py дописывает в неё баллы, предложение недели и Excel. Упал шаг после score.py — возвращаем прежнюю страницу целиком.
    page = os.path.join(os.path.dirname(HERE), 'Профиль клиентов.html'); keep = page + '.prev'
    if os.path.exists(page): shutil.copy2(page, keep)
    for folder, script in STEPS:
        t = time.time()
        r = subprocess.run([sys.executable, script] + (nosend if script == 'weekly.py' else []), cwd=folder, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
        tail = [l for l in (r.stdout + '\n' + r.stderr).strip().splitlines() if l.strip()][-3:]
        if r.returncode != 0:
            log(f'FAILED at {script}: ' + ' | '.join(tail)[-600:])
            if os.path.exists(keep): shutil.copy2(keep, page)
            log('the page was NOT updated; the previous version stays')
            return 1
        key = [l for l in (r.stdout or '').splitlines() if l.startswith(('pulled', 'reconciliation', 'scored', 'asof', 'week proposal', '1C file', 'weekly', 'telegram'))]
        log(f'ok {script} ({time.time() - t:.0f} s) ' + ' '.join(key)[:400])
    # страница «Баллы клиентов по дням, месяцам и годам» — дополнительная: её ошибка не отменяет обновление
    r = subprocess.run([sys.executable, 'scores_page.py'], cwd=HERE, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    log(('ok' if r.returncode == 0 else 'FAILED (не страшно, основная страница обновлена)') + ' scores_page.py ' + ((r.stdout or r.stderr).strip().splitlines() or [''])[0][:200])
    log(f'refresh finished in {time.time() - t0:.0f} s')
    return 0

if __name__ == '__main__':
    sys.exit(main())
