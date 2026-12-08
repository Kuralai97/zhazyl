"""ZHL-34: бір телефон нөміріне күніне 2 жазылу шегі (WSJF 2-орын).

Біреу бос уақыттың бәрін жалған жазылумен толтырып тастамауы үшін бір нөмір бір күнге
MAX_PER_DAY-ден көп белсенді жазылу жасай алмайды. Екеуі рұқсат: мысалы, әке мен бала.
"""
from datetime import datetime, time, timedelta

from django.utils import timezone

from .i18n import tr
from .models import Booking

MAX_PER_DAY = 2


def limit_error(phone, start, lang='kk', exclude=None):
    """Шек бұзылса, клиентке көрсетілетін мәтін; бұзылмаса None."""
    day = timezone.localtime(start).date()
    tz = timezone.get_current_timezone()
    begin = timezone.make_aware(datetime.combine(day, time.min), tz)
    qs = Booking.objects.filter(client_phone=phone, start__gte=begin, start__lt=begin + timedelta(days=1)) \
        .exclude(status='cancelled')
    if exclude:
        qs = qs.exclude(pk=exclude)
    if qs.count() >= MAX_PER_DAY:
        return tr('Бір нөмірден бір күнге 2 жазылудан артық болмайды. '
                  'Уақытты өзгерту үшін жеке сілтемеңізді пайдаланыңыз.', lang)
    return None
