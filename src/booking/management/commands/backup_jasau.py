"""Резервтік көшірме: python manage.py backup_jasau [--keep 14]

Көшірмелер src/backups/ папкасына түседі. Қалпына келтіру тәртібі docs/ops/backup.md файлында.
"""
from django.core.management.base import BaseCommand

from booking.backup import check_backup, make_backup


class Command(BaseCommand):
    help = 'Дерекқордың резервтік көшірмесін жасау және тексеру'

    def add_arguments(self, parser):
        parser.add_argument('--keep', type=int, default=14, help='неше көшірме сақталады')
        parser.add_argument('--dir', default=None, help='көшірме папкасы')

    def handle(self, *args, **o):
        path = make_backup(o['dir'], keep=o['keep'])
        ok, n = check_backup(path)
        if not ok:
            self.stderr.write(f'ҚАТЕ: көшірме бүлінген: {path}')
            raise SystemExit(1)
        self.stdout.write(f'Көшірме дайын: {path} ({n} жазылу, тексеруден өтті)')
