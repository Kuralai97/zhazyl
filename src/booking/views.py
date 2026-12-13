from collections import Counter
from datetime import date, timedelta
from datetime import timezone as dt_timezone
from urllib.parse import quote

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from . import notify
from .backup import make_backup
from .forms import BookingForm, MoveForm
from .i18n import LANGS, WEEKDAYS, get_lang, tr
from .models import ILLUSTRATION_DIR, SITE_PHOTO_DIR, PHOTO_STORAGE, Booking, Master, Service, StatusLog, Style
from .rules import limit_error
from .slots import free_slots

SALT = 'zhazylu-basqaru'
NO_SHOW_TARGET = 6  # %, 3-ЗЖ мақсаты: келмей қалу 10 % → 6 %
NO_SHOW_FLAG = 2  # ZHL-31: осынша рет келмеген клиент кестеде белгіленеді


def manage_link(request, booking):
    """Клиенттің жеке сілтемесі: қол қойылған токен, дерекқорда сақталмайды."""
    token = signing.dumps(booking.pk, salt=SALT)
    path = reverse('booking:manage', args=[token])
    if settings.SITE_URL:  # сайттың сырттан ашылатын мекенжайы (Codespaces, сервер)
        return settings.SITE_URL.rstrip('/') + path
    return request.build_absolute_uri(path)


def active_masters():
    """ZHL-19: жұмыс істейтін шеберлер."""
    return list(Master.objects.filter(is_active=True))


def pick_master(masters, value):
    """Сұраныстағы шеберді табу. Біреу болса — сол; бірнеше болса — таңдалғаны, әйтпесе біріншісі."""
    if not masters:
        return None
    for m in masters:
        if str(m.pk) == str(value):
            return m
    return masters[0]


def pick_day(request, today, limit=30):
    """?kun=ЖЖЖЖ-АА-КК параметрінен күнді алу; бүгіннен ерте не limit-тен кеш болмайды."""
    try:
        day = date.fromisoformat(request.GET.get('kun', '')) if request.GET.get('kun') else today
    except ValueError:
        day = today
    return min(max(day, today), today + timedelta(days=limit))


def day_list(today, lang, n=14):
    return [{'d': today + timedelta(days=i), 'wd': WEEKDAYS[lang][(today + timedelta(days=i)).weekday()]}
            for i in range(n)]


def til(request, code):
    """ФЕТ-11: тілді ауыстыру (қазақша / орысша) және сол бетке қайту."""
    if code in LANGS:
        request.session['lang'] = code
    back = request.META.get('HTTP_REFERER', '')
    if not url_has_allowed_host_and_scheme(back, allowed_hosts={request.get_host()}):
        back = reverse('booking:index')
    return redirect(back)


def next_free(services, days=7):
    """Ең қысқа қызмет үшін ең жақын бос уақыт (басты беттегі «ең жақын бос уақыт»)."""
    svc = min(services, key=lambda s: s.duration_min, default=None)
    if not svc:
        return None
    today = timezone.localdate()
    masters = active_masters() or [None]
    for i in range(days):
        found = [s[0] for m in masters if (s := free_slots(svc, today + timedelta(days=i), master=m))]
        if found:
            return timezone.localtime(min(found))
    return None


def service_groups(services):
    """Бірдей атаулы қызметтер бір жолға жиналады: «Шаш алу №3» → «Шаш алу», бағасы «бастап»."""
    groups = {}
    for s in services:
        name = s.name.partition(' №')[0]
        g = groups.setdefault(name, {'name': name, 'items': []})
        g['items'].append(s)
    out = []
    for g in groups.values():
        items = sorted(g['items'], key=lambda s: (s.price, s.duration_min))
        prices = {s.price for s in items}
        durs = sorted({s.duration_min for s in items})
        out.append({'name': g['name'], 'first': items[0], 'price': items[0].price, 'from': len(prices) > 1,
                    'dur': durs[0], 'dur_to': durs[-1] if len(durs) > 1 else None})
    return sorted(out, key=lambda g: g['name'])


def index(request):
    """ZHL-20: қызметтер тізімі бағасымен."""
    services = list(Service.objects.filter(is_active=True))
    return render(request, 'booking/index.html', {
        'services': services, 'groups': service_groups(services), 'nearest': next_free(services),
        'today': timezone.localdate(), 'styles': Style.objects.filter(is_active=True)[:4],
    })


def styles(request):
    """Шаш үлгілері: сипаттама, ұзындық, сурет не сызба және керек қызметке жазылу."""
    items = list(Style.objects.filter(is_active=True))
    for x in items:
        x.svc = x.service()
    return render(request, 'booking/styles.html', {'styles': items})


def media(request, path):
    """Иесі жүктеген үлгі суреттері (тек ulgi/ папкасынан)."""
    if not path.startswith('ulgi/') or '..' in path or not PHOTO_STORAGE.exists(path):
        raise Http404
    return FileResponse(PHOTO_STORAGE.open(path, 'rb'))


def illustration(request, name, folder=ILLUSTRATION_DIR):
    """Шаш үлгілерінің ЖИ суреттемелері (репозиторийде сақталады)."""
    path = folder / name
    if '/' in name or '..' in name or not path.is_file():
        raise Http404
    return FileResponse(open(path, 'rb'), content_type='image/webp')


def book(request, service_id):
    """ZHL-10, ZHL-21: күнді, бос уақытты таңдап жазылу."""
    lang = get_lang(request)
    service = get_object_or_404(Service, pk=service_id, is_active=True)
    today = timezone.localdate()
    day = pick_day(request, today)
    masters = active_masters()
    master = pick_master(masters, request.POST.get('sheber') or request.GET.get('sheber'))
    form = BookingForm(request.POST or None, lang=lang)
    if request.method == 'POST' and form.is_valid():
        b = Booking(service=service, source='online', master=master, **form.cleaned_data)
        limit = None
        try:
            with transaction.atomic():
                b.full_clean()
                if b.start not in free_slots(service, timezone.localtime(b.start).date(), master=master):
                    raise ValidationError('busy')
                limit = limit_error(b.client_phone, b.start, lang)
                if limit:
                    raise ValidationError(limit)
                b.save()
                StatusLog.write(b, 'клиент (онлайн)', 'жасалды', new=b.status)
                notify.owner(b, 'new')
        except ValidationError:
            form.add_error(None, limit or tr('Бұл уақыт бос емес. Басқа уақытты таңдаңыз.', lang))
        else:
            request.session['last_booking'] = b.pk
            return redirect('booking:done')
        day = timezone.localtime(form.cleaned_data['start']).date()
    return render(request, 'booking/book.html', {
        'service': service, 'day': day, 'days': day_list(today, lang), 'form': form,
        'slots': free_slots(service, day, master=master),
        'masters': masters if len(masters) > 1 else [], 'master': master,
    })


def done(request):
    """Жазылу расталды. Тек осы браузерде жасалған жазылу көрінеді."""
    pk = request.session.get('last_booking')
    if not pk:
        raise Http404('Жазылу табылмады')
    b = get_object_or_404(Booking, pk=pk)
    token = signing.dumps(b.pk, salt=SALT)
    path = reverse('booking:manage', args=[token])
    return render(request, 'booking/done.html', {'b': b, 'link': manage_link(request, b), 'path': path,
                                                 'ics': reverse('booking:ics', args=[token])})


def manage(request, token):
    """Клиент өз жазылуын жеке сілтеме арқылы көреді: бас тартады немесе басқа уақытқа ауыстырады."""
    lang = get_lang(request)
    try:
        pk = signing.loads(token, salt=SALT)
    except signing.BadSignature:
        raise Http404('Сілтеме жарамсыз')
    b = get_object_or_404(Booking.objects.select_related('service'), pk=pk)
    can_change = b.status == 'new' and b.start > timezone.now()
    here = reverse('booking:manage', args=[token])
    move_form = MoveForm(lang=lang)
    if request.method == 'POST' and can_change:
        if request.POST.get('action') == 'move':
            move_form = MoveForm(request.POST, lang=lang)
            if move_form.is_valid():
                new = move_form.cleaned_data['start']
                limit = None
                with transaction.atomic():
                    ok = new in free_slots(b.service, timezone.localtime(new).date(), exclude=b.pk, master=b.master)
                    if ok:
                        limit = limit_error(b.client_phone, new, lang, exclude=b.pk)
                        ok = not limit
                    if ok:
                        old = timezone.localtime(b.start)
                        b.start = new
                        b.save(update_fields=['start'])
                        StatusLog.write(b, 'клиент (сілтеме)', 'уақыт ауыстырылды',
                                        f'{old:%d.%m %H:%M}', f'{timezone.localtime(new):%d.%m %H:%M}')
                        notify.owner(b, 'moved')
                if ok:
                    return redirect(f'{here}?auystyryldy=1&kun={timezone.localtime(new).date().isoformat()}')
                move_form.add_error(None, limit or tr('Бұл уақыт бос емес. Басқа уақытты таңдаңыз.', lang))
        else:
            StatusLog.write(b, 'клиент (сілтеме)', 'бас тартты', b.status, 'cancelled')
            b.status = 'cancelled'
            b.save(update_fields=['status'])
            notify.owner(b, 'cancelled')
            can_change = False
    today = timezone.localdate()
    day = pick_day(request, today)
    return render(request, 'booking/manage.html', {
        'b': b, 'can_change': can_change, 'moved': request.GET.get('auystyryldy') == '1',
        'form': move_form, 'day': day, 'days': day_list(today, lang),
        'slots': free_slots(b.service, day, exclude=b.pk, master=b.master) if can_change else [],
        'token': token,
    })


def whatsapp_link(request, b):
    """ZHL-11 (қарапайым нұсқа): иесі бір басумен клиентке дайын еске салу хабарламасын жібереді."""
    text = (f'Сәлеметсіз бе, {b.client_name}! «Ұста» барбершопы: '
            f'{timezone.localtime(b.start):%d.%m} күні {timezone.localtime(b.start):%H:%M}-де '
            f'«{b.service.name}» қызметіне жазылғаныңызды еске саламыз. '
            f'Ауыстыру не бас тарту: {manage_link(request, b)}')
    return f'https://wa.me/{b.client_phone.lstrip("+")}?text={quote(text)}'


@staff_member_required
def schedule(request):
    """Иесінің күндік кестесі: кім, қашан, қандай қызмет; статусты бір басумен белгілеу."""
    lang = get_lang(request)
    today = timezone.localdate()
    try:
        day = date.fromisoformat(request.GET.get('kun', '')) if request.GET.get('kun') else today
    except ValueError:
        day = today
    if request.method == 'POST' and request.POST.get('status') in ('done', 'no_show', 'new'):
        b = Booking.objects.filter(pk=request.POST.get('id')).first()
        if b and b.status != request.POST['status']:
            StatusLog.write(b, request.user.get_username(), 'статус', b.status, request.POST['status'])
            b.status = request.POST['status']
            b.save(update_fields=['status'])
        return redirect(f"{reverse('booking:schedule')}?kun={day.isoformat()}")
    items = list(Booking.objects.filter(start__date=day).select_related('service', 'master').order_by('start'))
    now = timezone.now()
    missed = Counter(Booking.objects.filter(status='no_show', client_phone__in={b.client_phone for b in items})
                     .values_list('client_phone', flat=True))
    for b in items:
        b.wa = whatsapp_link(request, b) if b.status == 'new' and b.start > now else ''
        b.missed = missed[b.client_phone] if missed[b.client_phone] >= NO_SHOW_FLAG else 0
    active = [b for b in items if b.status != 'cancelled']
    return render(request, 'booking/schedule.html', {
        'day': day, 'wd': WEEKDAYS[lang][day.weekday()], 'items': items,
        'prev': day - timedelta(days=1), 'next': day + timedelta(days=1), 'today': today,
        'count': len(active), 'revenue': sum(b.service.price for b in active),
        'done': sum(b.status == 'done' for b in items), 'no_show': sum(b.status == 'no_show' for b in items),
        'cancelled': sum(b.status == 'cancelled' for b in items),
        'many_masters': Master.objects.filter(is_active=True).count() > 1,
    })


@staff_member_required
def stats(request):
    """Иесінің статистикасы: соңғы 7 не 30 күн. Келмей қалу үлесі 3-ЗЖ мақсатымен салыстырылады."""
    lang = get_lang(request)
    period = 30 if request.GET.get('kezen') == '30' else 7
    today = timezone.localdate()
    since = today - timedelta(days=period - 1)
    items = list(Booking.objects.filter(start__date__gte=since, start__date__lte=today).select_related('service'))
    active = [b for b in items if b.status != 'cancelled']
    done = [b for b in items if b.status == 'done']
    no_show = sum(b.status == 'no_show' for b in items)
    finished = len(done) + no_show
    rate = round(no_show * 100 / finished, 1) if finished else None
    online = round(sum(b.source == 'online' for b in active) * 100 / len(active)) if active else None
    by_service = Counter(b.service.name for b in active)
    revenue_by = Counter()
    for b in done:
        revenue_by[b.service.name] += b.service.price
    services = [{'name': n, 'count': c, 'revenue': revenue_by[n]} for n, c in by_service.most_common(5)]
    wd_count = Counter(timezone.localtime(b.start).weekday() for b in active)
    top = max(wd_count.values(), default=0)
    weekdays = [{'wd': WEEKDAYS[lang][i], 'n': wd_count[i], 'pct': round(wd_count[i] * 100 / top) if top else 0}
                for i in range(6)]
    return render(request, 'booking/stats.html', {
        'period': period, 'since': since, 'today': today, 'count': len(active), 'done': len(done),
        'no_show': no_show, 'cancelled': len(items) - len(active), 'rate': rate, 'target': NO_SHOW_TARGET,
        'revenue': sum(b.service.price for b in done), 'online': online, 'services': services, 'weekdays': weekdays,
    })


@staff_member_required
def backup_download(request):
    """Иесі бір басумен дерекқордың жаңа көшірмесін өз компьютеріне жүктеп алады."""
    path = make_backup()
    return FileResponse(open(path, 'rb'), as_attachment=True, filename=path.name)


def site_photo(request, name):
    """Сайттың безендіру суреттері (ЖИ суреттемелері, booking/suret/)."""
    return illustration(request, name, folder=SITE_PHOTO_DIR)


@staff_member_required
def client_history(request):
    """ZHL-30: бір клиенттің (телефон нөмірі бойынша) барлық жазылуы және келмей қалған саны."""
    phone = request.GET.get('tel', '').replace(' ', '')
    items = list(Booking.objects.filter(client_phone=phone).select_related('service', 'master').order_by('-start'))
    if not items:
        raise Http404('Мұндай клиент жоқ')
    count = Counter(b.status for b in items)
    return render(request, 'booking/klient.html', {
        'phone': phone, 'name': items[0].client_name, 'items': items, 'total': len(items),
        'done': count['done'], 'no_show': count['no_show'], 'cancelled': count['cancelled'],
        'flag': count['no_show'] >= NO_SHOW_FLAG,
    })


def ics_text(text):
    """iCalendar мәтініндегі арнайы таңбаларды экрандау."""
    return text.replace('\\', '\\\\').replace(',', '\\,').replace(';', '\\;')


def calendar_file(request, token):
    """ZHL-24, ZHL-11 (тегін нұсқа): жазылуды клиенттің телефон күнтізбесіне қосу.

    Файлда екі еске салу бар: бір күн және екі сағат бұрын. Оны телефонның өз күнтізбесі
    жібереді, сондықтан сервер де, ақылы хабарлама сервисі де керек емес.
    """
    try:
        pk = signing.loads(token, salt=SALT)
    except signing.BadSignature:
        raise Http404('Сілтеме жарамсыз')
    b = get_object_or_404(Booking.objects.select_related('service'), pk=pk)
    fmt = '%Y%m%dT%H%M%SZ'
    start, end, now = (x.astimezone(dt_timezone.utc).strftime(fmt) for x in (b.start, b.end, timezone.now()))
    lines = [
        'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Usta barbershop//Zhazyl//KK', 'CALSCALE:GREGORIAN',
        'BEGIN:VEVENT', f'UID:zhazyl-{b.pk}@usta', f'DTSTAMP:{now}', f'DTSTART:{start}', f'DTEND:{end}',
        'SUMMARY:' + ics_text(f'«Ұста» барбершопы: {b.service.name}'),
        'DESCRIPTION:' + ics_text(f'Ауыстыру не бас тарту: {manage_link(request, b)}'),
        'BEGIN:VALARM', 'ACTION:DISPLAY', 'TRIGGER:-P1D', 'DESCRIPTION:' + ics_text('Ертең «Ұста» барбершопы'),
        'END:VALARM',
        'BEGIN:VALARM', 'ACTION:DISPLAY', 'TRIGGER:-PT2H', 'DESCRIPTION:' + ics_text('2 сағаттан кейін «Ұста»'),
        'END:VALARM',
        'END:VEVENT', 'END:VCALENDAR',
    ]
    r = HttpResponse('\r\n'.join(lines) + '\r\n', content_type='text/calendar; charset=utf-8')
    r['Content-Disposition'] = f'attachment; filename="usta-{timezone.localtime(b.start):%Y%m%d-%H%M}.ics"'
    return r
