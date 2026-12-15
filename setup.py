# -*- coding: utf-8 -*-
"""Установка «Профиля клиентов» одной командой.

    python setup.py                       — проверить, установить пакеты, распаковать данные, собрать страницу и проверить её
    python setup.py --data ПУТЬ_К_ZIP     — то же, данные взять из этого архива
    python setup.py --schedule            — ещё и поставить ежедневный запуск в 06:00 (cron на Linux, Планировщик на Windows)

Логин 1С скрипт не спрашивает и не пишет: файл «3 - Приложение/_1c_secret.env» человек заполняет сам (образец рядом).
Каждый шаг печатает OK или что сделать. Повторный запуск безопасен."""
import os, sys, glob, shutil, zipfile, subprocess, platform, time
SYS_OFF = time.localtime().tm_gmtoff // 60   # смещение часов сервера от UTC, мин (cron считает по ним)
if os.name != 'nt': os.environ['TZ'] = 'Asia/Tashkent'; time.tzset()   # сервер может жить по UTC: даты и время — по Ташкенту

ROOT = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(ROOT, '3 - Приложение')
SECRET = os.path.join(APP, '_1c_secret.env')
ZIPNAME = 'Профиль клиентов — данные для сервера.zip'
TASK = 'SamPlast client score refresh'   # то же имя, что у задания на ПК владельца: повторная установка заменяет, а не дублирует
PY = sys.executable
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass
args = sys.argv[1:]


def step(t): print(f'\n== {t}', flush=True)
def stop(msg): print(f'\nСТОП: {msg}'); sys.exit(1)
def run(cmd, **kw):
    r = subprocess.run(cmd, cwd=APP, capture_output=True, text=True, encoding='utf-8', errors='replace',
                       env=dict(os.environ, PYTHONIOENCODING='utf-8'), **kw)
    out = (r.stdout + r.stderr).strip()
    return r.returncode, out


step('1. Python и Node')
if sys.version_info < (3, 10): stop(f'нужен Python 3.10+, сейчас {platform.python_version()}')
node = shutil.which('node')
if not node: stop('нет Node.js 18+ (нужен каждый день: по правилам страницы строится Excel для 1С). Установите Node и запустите снова.')
print('OK  Python', platform.python_version(), '· Node', subprocess.run([node, '-v'], capture_output=True, text=True).stdout.strip())

step('2. Пакеты Python')
r = subprocess.run([PY, '-m', 'pip', 'install', '-q', '-r', os.path.join(ROOT, 'requirements.txt')])
if r.returncode: stop('pip install не прошёл — см. сообщение выше')
print('OK')

step('3. Данные истории (data, limit_check)')
need = [os.path.join(ROOT, 'data', 'cards.json'), os.path.join(ROOT, 'limit_check', 'deb_1.json')]
if all(os.path.exists(p) for p in need):
    print('OK  уже на месте')
else:
    z = args[args.index('--data') + 1] if '--data' in args else None
    z = z or next(iter(glob.glob(os.path.join(ROOT, '*данные для сервера*.zip'))), None)
    if z and os.path.exists(z):
        zipfile.ZipFile(z).extractall(ROOT)
        if not all(os.path.exists(p) for p in need): stop(f'в архиве {z} нет data/ или limit_check/')
        print('OK  распаковано из', os.path.basename(z))
    else:
        print('Истории нет и архива нет — соберём её из 1С после проверки логина (шаг 4б, около получаса).')

step('4. Логин 1С')
PTR = os.path.join(APP, '_1c_env_path.txt')
SECRET = os.environ.get('ONEC_ENV_FILE') or (open(PTR, encoding='utf-8').read().strip() if os.path.exists(PTR) else '') or SECRET
if os.environ.get('ONEC_ENV_FILE'):   # запоминаем путь (не пароль), чтобы ежедневный запуск тоже его видел
    open(os.path.join(APP, '_1c_env_path.txt'), 'w', encoding='utf-8').write(os.environ['ONEC_ENV_FILE'])
ok = all(os.environ.get('ONEC_' + k) for k in ('BASE_URL', 'USERNAME', 'PASSWORD')) or os.path.exists(SECRET) and all(
    any(l.strip().startswith(k + '=') and l.strip() != k + '=' for l in open(SECRET, encoding='utf-8-sig'))
    for k in ('BASE_URL', 'USERNAME', 'PASSWORD'))
if not ok:
    stop('нет логина 1С. Если доступ к OData уже есть — задайте ONEC_ENV_FILE (путь к файлу с BASE_URL / USERNAME / PASSWORD) '
         'или ONEC_BASE_URL / ONEC_USERNAME / ONEC_PASSWORD. Иначе скопируйте «3 - Приложение/_1c_secret.env.example» в «3 - Приложение/_1c_secret.env», '
         'впишите USERNAME и PASSWORD (пользователь 1С с доступом к OData на чтение) и запустите снова.')
print('OK  логин найден (содержимое не показываем)')

if not all(os.path.exists(p) for p in need):
    step('4б. История до ноября 2026 из 1С (около получаса; повторный запуск продолжает с места остановки)')
    code, out = run([PY, 'pull_history.py'], timeout=3 * 3600)
    print(out[-800:])
    if code or not all(os.path.exists(p) for p in need):
        stop('история из 1С не собралась — см. сообщение выше. Запустите python setup.py ещё раз: прочитанное сохранено. '
             f'Запасной путь — архив «{ZIPNAME}» от владельца проекта: python setup.py --data ПУТЬ')
    print('OK  история собрана из 1С')

DDH = os.path.join(ROOT, 'data', 'dd_hist.json'); KZH = os.path.join(ROOT, 'data', 'ar_kz_hist.json'); RIH = os.path.join(ROOT, 'data', 'rev_items_hist.json')
if not all(os.path.exists(x) for x in (DDH, KZH, RIH)):
    step('4в. Долг по дням с января 2024 и вторая организация (Казахстан) — и продажи по товарам — для вкладок «История» и «Дебиторка» (около 15 минут; повторный запуск продолжает с места остановки)')
    code, out = run([PY, 'pull_daydebt.py'], timeout=2 * 3600)
    print(out[-600:])
    if code or not all(os.path.exists(x) for x in (DDH, KZH, RIH)): stop('долг по дням не собрался — см. сообщение выше. Запустите python setup.py ещё раз: прочитанное сохранено.')
    print('OK  долг по дням собран')

step('5. Выгрузка из 1С и сборка страницы (около минуты)')
code, out = run([PY, 'refresh.py', '--nosend'], timeout=900)   # установка в понедельник не должна слать отчёт в Telegram
print(out[-1500:])
log = open(os.path.join(APP, 'refresh_log.txt'), encoding='utf-8', errors='replace').read().splitlines()[-6:]
if code or not any('refresh finished' in l for l in log) or any('FAILED' in l.upper() for l in log):
    stop('обновление не прошло — причина в «3 - Приложение/refresh_log.txt»')
if "{'cards': 0, 'usd': 0}" not in '\n'.join(log): stop('долги не сошлись с 1С — см. refresh_log.txt')
print('OK  долги сверены с 1С')

step('6. Проверка правил страницы')
code, out = run([PY, 'check_page.py'], timeout=600)
last = out.splitlines()[-1] if out else ''
print(last)
if code or 'colour differences 0' not in last or 'signal-count differences 0' not in last: stop('проверка не прошла')
print('OK')

step('7. Понедельничный отчёт (пробный, в Telegram не отправляет)')
code, out = run([PY, 'weekly.py', '--force', '--nosend'], timeout=300)
print(out.splitlines()[-1] if out else '')
if code: stop('понедельничный отчёт не собрался:\n' + out[-1500:])
print('OK  папка «Понедельник»')

step('8. Telegram-бот (по понедельникам отправляет Excel в группу менеджеров)')
TG = os.path.join(APP, '_tg_bot.env')
tg = os.path.exists(TG) and all(any(l.strip().startswith(k + '=') and l.strip() != k + '=' for l in open(TG, encoding='utf-8-sig'))
                                 for k in ('TG_BOT_TOKEN', 'TG_CHAT_ID'))
print('OK  бот настроен' if tg else 'Не настроен (необязательно): скопируйте «3 - Приложение/_tg_bot.env.example» в «_tg_bot.env» и впишите токен бота и id группы. '
      'Проверить отправку: в «3 - Приложение» выполнить python weekly.py --send')

step('9. Ежедневный запуск в 06:00')
if '--schedule' not in args:
    print('Пропущено. Чтобы поставить: python setup.py --schedule')
elif os.name == 'nt':
    q = lambda x: "'" + x.replace("'", "''") + "'"
    ps = (f"$a = New-ScheduledTaskAction -Execute {q(PY)} -Argument {q('refresh.py')} -WorkingDirectory {q(APP)}; "
          "$t = New-ScheduledTaskTrigger -Daily -At 06:00; "
          "$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1); "
          f"Register-ScheduledTask -TaskName {q(TASK)} -Action $a -Trigger $t -Settings $s -Force | Out-Null")
    r = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode: stop('не удалось создать задание Windows: ' + (r.stdout + r.stderr))
    print('OK  задание Windows «%s», каждый день 06:00 (если ПК был выключен — при включении)' % TASK)
else:
    nd = os.path.dirname(node)   # cron не знает PATH пользователя — кладём туда папку Node
    m = (6 * 60 - (5 * 60 - SYS_OFF)) % (24 * 60)   # 06:00 по Ташкенту (UTC+5) на часах сервера: на сервере с UTC это 01:00
    line = f'{m % 60} {m // 60} * * * cd "{APP}" && TZ=Asia/Tashkent PATH="{nd}:/usr/local/bin:/usr/bin:/bin" "{PY}" refresh.py >/dev/null 2>&1  # {TASK}'
    cur = subprocess.run(['crontab', '-l'], capture_output=True, text=True).stdout
    # Расписание уже настроено руками (строка запускает refresh.py из этой папки, но без нашего имени задания — например, со своими flock / TG_NOSEND):
    # не трогаем и вторую строку не добавляем, иначе обновление пойдёт дважды.
    own = [l for l in cur.splitlines() if not l.lstrip().startswith('#') and 'refresh.py' in l and APP in l and TASK not in l]
    if own:
        print('OK  в crontab уже есть своя строка запуска refresh.py — оставлена как есть, новая не добавлена:'); print('    ' + own[0][:160])
    else:
        keep = [l for l in cur.splitlines() if TASK not in l]   # старую строку задания заменяем, а не дублируем
        r = subprocess.run(['crontab', '-'], input='\n'.join(keep + [line]) + '\n', text=True)
        if r.returncode: stop('не удалось записать crontab')
        print(f'OK  crontab: каждый день 06:00 по Ташкенту (на часах сервера {m // 60:02d}:{m % 60:02d})')

print(f'\nГОТОВО. Страница: {os.path.join(ROOT, "Профиль клиентов.html")}')
