"""ZHL-32 (STRIDE: S — жалған тұлға): әкімші панеліне кіруді бұғаттау.

Бір логинмен немесе бір IP-ден 5 рет қате құпиясөз терілсе, 15 минутқа кіру жабылады.
Дұрыс кіргенде санауыш нөлденеді. Санауыш Django кэшінде сақталады.
"""
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.core.cache import cache
from django.dispatch import receiver
from django.shortcuts import render

MAX_FAILS = 5
LOCK_SECONDS = 15 * 60
LOGIN_PATH = '/admin/login/'


def client_ip(request):
    return (request.META.get('REMOTE_ADDR') or '?') if request else '?'


def keys(username, ip):
    return [f'kiru:user:{(username or "").lower()}', f'kiru:ip:{ip}']


def is_locked(username, ip):
    return any((cache.get(k) or 0) >= MAX_FAILS for k in keys(username, ip))


@receiver(user_login_failed)
def on_fail(sender, credentials, request=None, **kwargs):
    for k in keys(credentials.get('username'), client_ip(request)):
        cache.set(k, (cache.get(k) or 0) + 1, LOCK_SECONDS)


@receiver(user_logged_in)
def on_success(sender, request, user, **kwargs):
    cache.delete_many(keys(user.get_username(), client_ip(request)))


class LoginLockMiddleware:
    """Бұғатталған логинмен не IP-ден кіру әрекеті құпиясөзді тексерместен тоқтатылады."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == 'POST' and request.path == LOGIN_PATH and \
                is_locked(request.POST.get('username'), client_ip(request)):
            return render(request, 'booking/kiru.html', status=429)
        return self.get_response(request)
