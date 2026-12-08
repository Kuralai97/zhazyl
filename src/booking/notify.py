"""Иесіне Telegram арқылы хабарлама (тегін, Telegram Bot API). WSJF-тегі «бот арқылы жазылу» емес.

Қосу үшін екі айнымалы керек (Codespaces-те: Settings → Secrets):
    TELEGRAM_BOT_TOKEN — @BotFather берген токен
    TELEGRAM_CHAT_ID   — иесінің чат нөмірі
Олар жоқ болса, хабарлама жіберілмейді, сайт әдеттегідей жұмыс істей береді.
"""
import json
import logging
import os
import urllib.request

from django.db import transaction
from django.utils import timezone

log = logging.getLogger(__name__)

TITLES = {'new': 'Жаңа жазылу', 'moved': 'Жазылу ауыстырылды', 'cancelled': 'Жазылудан бас тартты'}


def enabled():
    return bool(os.environ.get('TELEGRAM_BOT_TOKEN') and os.environ.get('TELEGRAM_CHAT_ID'))


def message(b, event):
    t = timezone.localtime(b.start)
    return (f'«Ұста»: {TITLES[event]}\n'
            f'{t:%d.%m %H:%M} — {b.service.name}\n'
            f'{b.client_name}, {b.client_phone}')


def send(text):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/sendMessage"
    data = json.dumps({'chat_id': os.environ['TELEGRAM_CHAT_ID'], 'text': text}).encode()
    req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})
    try:
        urllib.request.urlopen(req, timeout=5).close()
    except Exception as e:  # хабарлама жетпесе де жазылу сақталады
        log.warning('Telegram хабарламасы жіберілмеді: %s', e)


def owner(b, event):
    """Жазылу дерекқорға сақталған соң иесіне хабарлау."""
    if enabled():
        text = message(b, event)
        transaction.on_commit(lambda: send(text))
