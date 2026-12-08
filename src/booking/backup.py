"""ФЕТ-09 (RAID: R11), WSJF 1-орын: дерекқордың резервтік көшірмесі (14 күн сақталады).

SQLite-тың өз backup API-і қолданылады: сайт жұмыс істеп тұрғанда да көшірме дұрыс шығады.
"""
import sqlite3
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.utils import timezone

BACKUP_DIR = Path(settings.BASE_DIR) / 'backups'


def make_backup(target_dir=None, keep=14):
    """Көшірме жасайды, ең жаңа keep данасын қалдырып, қалғанын өшіреді. Файл жолын қайтарады."""
    target_dir = Path(target_dir or BACKUP_DIR)
    target_dir.mkdir(parents=True, exist_ok=True)
    name = f'zhazyl-{timezone.localtime():%Y%m%d-%H%M%S}.sqlite3'
    path = target_dir / name
    connection.ensure_connection()
    dst = sqlite3.connect(path)
    try:
        connection.connection.backup(dst)  # Django-ның өз қосылымы арқылы
    finally:
        dst.close()
    old = sorted(target_dir.glob('zhazyl-*.sqlite3'))[:-keep] if keep else []
    for f in old:
        f.unlink()
    return path


def check_backup(path):
    """Көшірме ашыла ма және ішінде жазылулар кестесі бар ма — тексеру."""
    con = sqlite3.connect(path)
    try:
        ok = con.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        n = con.execute('SELECT COUNT(*) FROM booking_booking').fetchone()[0]
    finally:
        con.close()
    return ok, n
