# -*- coding: utf-8 -*-
"""Reusable 1C OData client. Reads the 1C login at runtime (env vars, ONEC_ENV_FILE or _1c_secret.env). Handles Cyrillic entity names."""
import base64, json, ssl, urllib.parse, urllib.request
from pathlib import Path
HERE = Path(__file__).parent
import os
# Логин 1С: переменные окружения ONEC_BASE_URL / ONEC_USERNAME / ONEC_PASSWORD, или файл из ONEC_ENV_FILE,
# или путь из _1c_env_path.txt (его пишет setup.py), или _1c_secret.env рядом (BASE_URL / USERNAME / PASSWORD). Уже есть доступ к OData — укажите его, копировать не нужно.
_e = {}
if all(os.environ.get("ONEC_" + k) for k in ("BASE_URL", "USERNAME", "PASSWORD")):
    _e = {k: os.environ["ONEC_" + k] for k in ("BASE_URL", "USERNAME", "PASSWORD")}
else:
    _ptr = HERE / "_1c_env_path.txt"   # путь к уже настроенному файлу логина (пишет setup.py), не сам логин
    _f = os.environ.get("ONEC_ENV_FILE") or (_ptr.read_text(encoding="utf-8").strip() if _ptr.exists() else "") or HERE / "_1c_secret.env"
    for _l in Path(_f).read_text(encoding="utf-8-sig").splitlines():
        _l = _l.strip()
        if _l and not _l.startswith("#") and "=" in _l:
            k, v = _l.split("=", 1); _e[k.strip()] = v.strip()
BASE = _e["BASE_URL"].rstrip("/") + "/"
_TOK = base64.b64encode(f'{_e["USERNAME"]}:{_e["PASSWORD"]}'.encode("utf-8")).decode()
HDR = {"Authorization": "Basic " + _TOK, "Accept": "application/json"}
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE

def q(entity, params=None, timeout=180):
    """entity may contain Cyrillic; params is a dict of OData options."""
    p = dict(params or {}); p.setdefault("$format", "json")
    url = BASE + urllib.parse.quote(entity) + "?" + urllib.parse.urlencode(p, quote_via=urllib.parse.quote)
    with urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=timeout, context=CTX) as r:
        return json.loads(r.read().decode("utf-8")).get("value", [])
