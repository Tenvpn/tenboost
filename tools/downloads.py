"""Скачивания TenBoost с fastfaster.ru/boost/ по дням и источникам.

Читает журнал Caddy на app-amsterdam (/var/log/caddy/fastfaster-access.log*,
пишется с 03.11.2026, без IP). Скачивание = GET установщика с ответом 200 или
206 с первого байта (докачка частями считается один раз). Источник берётся
из метки ?from= на странице (через Referer), иначе — из домена Referer.

    python -I tools/downloads.py            # всё время
    python -I tools/downloads.py --days 7   # последние 7 дней
"""
import argparse
import collections
import datetime as dt
import json
import subprocess
import sys
from urllib.parse import parse_qs, urlparse

HOST = "app-amsterdam"
LOGS = "/var/log/caddy/fastfaster-access.log*"
EXE = "/boost/TenBoost-Setup.exe"
PAGE = "/boost/"


def source(referer, uri):
    """Метка from= из адреса страницы, иначе домен, откуда пришли."""
    for url in (uri, referer):
        if url:
            tag = parse_qs(urlparse(url).query).get("from")
            if tag:
                return tag[0]
    if not referer:
        return "прямая"
    host = urlparse(referer).hostname or ""
    if host.endswith("fastfaster.ru"):
        return "сайт"
    for key in ("youtube", "github", "yandex", "google", "t.me", "vk.com", "dzen"):
        if key in host:
            return key
    return host or "прямая"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=0)
    args = ap.parse_args()

    raw = subprocess.run(
        ["ssh", "-o", "ConnectTimeout=15", HOST, f"zcat -f {LOGS}"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    since = dt.datetime.now() - dt.timedelta(days=args.days) if args.days else None

    downloads = collections.Counter()
    views = collections.Counter()
    for line in raw.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        r = e.get("request", {})
        h = r.get("headers", {})
        ua = (h.get("User-Agent") or [""])[0]
        if r.get("method") != "GET" or "Mozilla" not in ua or "bot" in ua.lower() or "checkrun" in ua:
            continue
        when = dt.datetime.fromtimestamp(e["ts"])
        if since and when < since:
            continue
        uri, path = r.get("uri", ""), urlparse(r.get("uri", "")).path
        ref = (h.get("Referer") or [""])[0]
        src = source(ref, uri)
        if "test" in src:
            continue
        day = when.strftime("%d.%m")
        status = e.get("status")
        rng = (h.get("Range") or [""])[0]
        if path == EXE and (status == 200 or (status == 206 and rng.startswith("bytes=0-"))):
            downloads[(day, src)] += 1
        elif path == PAGE and status == 200:
            views[(day, src)] += 1

    days = sorted({d for d, _ in downloads | views}, key=lambda d: d[3:] + d[:2])
    if not days:
        print("Пока ни одного захода (журнал пишется с 03.11.2026).")
        return
    print(f"{'день':6} {'источник':12} {'заходы':>7} {'скачали':>8}")
    for d in days:
        for s in sorted({s for dd, s in downloads | views if dd == d}):
            print(f"{d:6} {s:12} {views[(d, s)]:7} {downloads[(d, s)]:8}")
    tv, td = sum(views.values()), sum(downloads.values())
    print(f"\nВсего: заходов {tv}, скачиваний {td}" + (f" ({td / tv:.0%})" if tv else ""))


if __name__ == "__main__":
    main()
