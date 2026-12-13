from datetime import time

from django.core.exceptions import ValidationError
from django.test import TestCase, TransactionTestCase

from .models import Booking, Service, WorkingHours


class ServiceTests(TestCase):
    def test_zero_duration_rejected(self):
        s = Service(name='Шаш алу', duration_min=0, price=6000)
        with self.assertRaises(ValidationError):
            s.full_clean()

    def test_valid_service_saved(self):
        s = Service(name='Шаш алу', duration_min=40, price=6000)
        s.full_clean()
        s.save()
        self.assertEqual(Service.objects.count(), 1)


class WorkingHoursTests(TestCase):
    def test_start_after_end_rejected(self):
        w = WorkingHours(weekday=0, start=time(20), end=time(10))
        with self.assertRaises(ValidationError):
            w.full_clean()

    def test_break_outside_hours_rejected(self):
        w = WorkingHours(weekday=0, start=time(10), end=time(20),
                         break_start=time(21), break_end=time(22))
        with self.assertRaises(ValidationError):
            w.full_clean()

    def test_day_off_without_hours_ok(self):
        w = WorkingHours(weekday=6, is_day_off=True)
        w.full_clean()


class BookingTests(TestCase):
    def setUp(self):
        from datetime import datetime
        from django.utils import timezone
        self.svc = Service.objects.create(name='Шаш алу', duration_min=40, price=6000)
        self.t = timezone.make_aware(datetime(2026, 11, 10, 12, 0))

    def make(self, minutes=0, consent=True):
        from datetime import timedelta
        from .models import Booking
        return Booking(client_name='Дәурен', client_phone='+77000000000', service=self.svc,
                       start=self.t + timedelta(minutes=minutes), consent=consent)

    def test_overlap_rejected(self):
        self.make().save()
        with self.assertRaises(ValidationError):
            self.make(minutes=20).full_clean()

    def test_next_slot_ok(self):
        self.make().save()
        self.make(minutes=40).full_clean()

    def test_consent_required(self):
        with self.assertRaises(ValidationError):
            self.make(consent=False).full_clean()

    def test_cancelled_frees_slot(self):
        b = self.make()
        b.status = 'cancelled'
        b.save()
        self.make(minutes=10).full_clean()


class PublicPagesTests(TestCase):
    """ZHL-20, ZHL-10, ZHL-21 және ФЕТ-06, ФЕТ-10 (интеграциялық тесттер)."""

    def setUp(self):
        from datetime import timedelta

        from django.utils import timezone
        self.svc = Service.objects.create(name='Шаш алу', duration_min=30, price=6000)
        self.day = timezone.localdate() + timedelta(days=1)
        if self.day.weekday() == 6:
            self.day += timedelta(days=1)
        WorkingHours.objects.create(weekday=self.day.weekday(), start=time(10), end=time(12),
                                    break_start=time(11), break_end=time(11, 30))

    def slots(self):
        from .slots import free_slots
        return free_slots(self.svc, self.day)

    def post(self, **kw):
        data = {'start': self.slots()[0].isoformat(), 'client_name': 'Тест',
                'client_phone': '+77011234567', 'consent': 'on'}
        data.update(kw)
        return self.client.post(f'/zhazylu/{self.svc.pk}/?kun={self.day.isoformat()}', data)

    def test_index_lists_services(self):
        r = self.client.get('/')
        self.assertContains(r, 'Шаш алу')
        self.assertContains(r, '6000 ₸')

    def test_index_empty_message(self):
        Service.objects.all().delete()
        self.assertContains(self.client.get('/'), 'Қызметтер әзірге қосылмаған')

    def test_slots_skip_break(self):
        self.assertEqual([t.strftime('%H:%M') for t in self.slots()], ['10:00', '10:30', '11:30'])

    def test_booking_created_and_slot_taken(self):
        r = self.post()
        self.assertRedirects(r, '/dayin/')
        self.assertEqual(Booking.objects.get().source, 'online')
        self.assertNotIn('10:00', [t.strftime('%H:%M') for t in self.slots()])

    def test_taken_slot_rejected(self):
        first = self.slots()[0].isoformat()
        self.post()
        r = self.post(start=first)
        self.assertContains(r, 'бос емес')
        self.assertEqual(Booking.objects.count(), 1)

    def test_without_consent_rejected(self):
        r = self.post(consent='')
        self.assertContains(r, 'келісім қажет')
        self.assertEqual(Booking.objects.count(), 0)

    def test_bad_phone_keeps_entered_name(self):
        r = self.post(client_phone='8701', client_name='Айгерім')
        self.assertContains(r, '+7XXXXXXXXXX')
        self.assertContains(r, 'Айгерім')

    def test_done_page_not_visible_in_other_browser(self):
        self.post()
        self.client.logout()
        self.client.cookies.clear()
        self.assertEqual(self.client.get('/dayin/').status_code, 404)

    def test_admin_calendar_requires_login(self):
        r = self.client.get('/admin/booking/booking/')
        self.assertEqual(r.status_code, 302)


class DemoDataTests(TestCase):
    def test_same_seed_same_data(self):
        from django.core.management import call_command
        call_command('demo_derekter', seed=7, services=5, bookings=20, stdout=open('/dev/null', 'w'))
        a = list(Booking.objects.values_list('client_phone', flat=True))
        call_command('demo_derekter', seed=7, services=5, bookings=20, stdout=open('/dev/null', 'w'))
        self.assertEqual(a, list(Booking.objects.values_list('client_phone', flat=True)))


class CancelAndScheduleTests(TestCase):
    """Клиенттің жеке сілтемесі арқылы бас тартуы және иесінің кестесі."""

    def setUp(self):
        from datetime import timedelta

        from django.utils import timezone
        self.svc = Service.objects.create(name='Шаш алу', duration_min=30, price=5000)
        self.b = Booking.objects.create(client_name='Тест', client_phone='+77011234567', service=self.svc,
                                        start=timezone.now() + timedelta(days=1), consent=True)

    def link(self, pk=None):
        from django.core import signing

        from .views import SALT
        return f'/zhazylu/basqaru/{signing.dumps(pk or self.b.pk, salt=SALT)}/'

    def test_client_can_cancel_by_link(self):
        r = self.client.post(self.link())
        self.assertContains(r, 'Жазылу тоқтатылды')
        self.b.refresh_from_db()
        self.assertEqual(self.b.status, 'cancelled')

    def test_forged_link_rejected(self):
        self.assertEqual(self.client.get(f'/zhazylu/basqaru/{self.b.pk}/').status_code, 404)

    def test_past_booking_cannot_be_cancelled(self):
        from datetime import timedelta

        from django.utils import timezone
        self.b.start = timezone.now() - timedelta(hours=1)
        self.b.save()
        self.client.post(self.link())
        self.b.refresh_from_db()
        self.assertEqual(self.b.status, 'new')

    def test_schedule_requires_login(self):
        self.assertEqual(self.client.get('/iesi/keste/').status_code, 302)

    def test_owner_sees_day_and_marks_done(self):
        from django.contrib.auth.models import User
        User.objects.create_superuser('iesi', 'i@example.com', 'test-pass-123')
        self.client.login(username='iesi', password='test-pass-123')
        from django.utils import timezone
        day = timezone.localtime(self.b.start).date().isoformat()
        r = self.client.get(f'/iesi/keste/?kun={day}')
        self.assertContains(r, 'Тест')
        self.client.post(f'/iesi/keste/?kun={day}', {'id': self.b.pk, 'status': 'done'})
        self.b.refresh_from_db()
        self.assertEqual(self.b.status, 'done')


class LanguageTests(TestCase):
    """ФЕТ-11: орыс тіліндегі нұсқа."""

    def setUp(self):
        Service.objects.create(name='Шаш алу', duration_min=30, price=5000)

    def test_default_is_kazakh(self):
        r = self.client.get('/')
        self.assertContains(r, 'Қоңырау шалмай-ақ жазылыңыз')
        self.assertContains(r, 'lang="kk"')

    def test_switch_to_russian_and_back(self):
        r = self.client.get('/til/ru/', HTTP_REFERER='http://testserver/')
        self.assertRedirects(r, 'http://testserver/', fetch_redirect_response=False)
        r = self.client.get('/')
        self.assertContains(r, 'Записывайтесь без звонка')
        self.assertContains(r, 'Стрижка')
        self.client.get('/til/kk/')
        self.assertContains(self.client.get('/'), 'Шаш алу')

    def test_unknown_language_and_foreign_referer_ignored(self):
        r = self.client.get('/til/en/', HTTP_REFERER='https://evil.example/')
        self.assertRedirects(r, '/', fetch_redirect_response=False)
        self.assertContains(self.client.get('/'), 'Қоңырау шалмай-ақ жазылыңыз')

    def test_numbered_service_name_translated(self):
        from .i18n import tr
        self.assertEqual(tr('Шаш алу №3', 'ru'), 'Стрижка №3')
        self.assertEqual(tr('Белгісіз мәтін', 'ru'), 'Белгісіз мәтін')

    def test_form_errors_in_russian(self):
        from .forms import BookingForm
        f = BookingForm({'client_name': 'А', 'client_phone': '123', 'consent': 'on',
                         'start': '2026-12-10T10:00:00+05:00'}, lang='ru')
        self.assertFalse(f.is_valid())
        self.assertIn('формате', f.errors['client_phone'][0])


class MoveRemindStatsTests(TestCase):
    """Жазылуды ауыстыру, WhatsApp арқылы еске салу (ZHL-11) және иесінің статистикасы."""

    def setUp(self):
        from datetime import datetime, timedelta

        from django.contrib.auth.models import User
        from django.utils import timezone
        for wd in range(7):
            WorkingHours.objects.create(weekday=wd, start=time(10), end=time(20))
        self.svc = Service.objects.create(name='Шаш алу', duration_min=30, price=5000)
        self.day = timezone.localdate() + timedelta(days=2)
        tz = timezone.get_current_timezone()
        self.at = lambda h, m=0: timezone.make_aware(datetime.combine(self.day, time(h, m)), tz)
        self.b = Booking.objects.create(client_name='Тест', client_phone='+77011234567', service=self.svc,
                                        start=self.at(12), consent=True)
        self.owner = User.objects.create_superuser('iesi', 'i@example.com', 'test-pass-123')

    def link(self):
        from django.core import signing

        from .views import SALT
        return f'/zhazylu/basqaru/{signing.dumps(self.b.pk, salt=SALT)}/'

    def test_client_moves_booking(self):
        r = self.client.post(f'{self.link()}?kun={self.day.isoformat()}',
                             {'action': 'move', 'start': self.at(15).isoformat()})
        self.assertRedirects(r, f'{self.link()}?auystyryldy=1&kun={self.day.isoformat()}',
                             fetch_redirect_response=False)
        self.b.refresh_from_db()
        self.assertEqual(self.b.start, self.at(15))
        self.assertEqual(self.b.status, 'new')
        self.assertContains(self.client.get(f'{self.link()}?auystyryldy=1'), 'Уақыт ауыстырылды')

    def test_move_to_own_neighbour_slot_allowed(self):
        self.client.post(self.link(), {'action': 'move', 'start': self.at(12, 30).isoformat()})
        self.b.refresh_from_db()
        self.assertEqual(self.b.start, self.at(12, 30))

    def test_move_to_taken_slot_rejected(self):
        Booking.objects.create(client_name='Басқа', client_phone='+77017654321', service=self.svc,
                               start=self.at(16), consent=True)
        r = self.client.post(self.link(), {'action': 'move', 'start': self.at(16).isoformat()})
        self.assertContains(r, 'бос емес')
        self.b.refresh_from_db()
        self.assertEqual(self.b.start, self.at(12))

    def test_move_without_time_shows_error(self):
        r = self.client.post(self.link(), {'action': 'move'})
        self.assertContains(r, 'Жаңа уақытты таңдаңыз')

    def test_manage_page_shows_free_slots_for_day(self):
        r = self.client.get(f'{self.link()}?kun={self.day.isoformat()}')
        self.assertContains(r, 'Уақытты ауыстыру')
        self.assertContains(r, self.at(15).isoformat())

    def test_schedule_has_whatsapp_reminder(self):
        self.client.force_login(self.owner)
        r = self.client.get(f'/iesi/keste/?kun={self.day.isoformat()}')
        self.assertContains(r, 'https://wa.me/77011234567?text=')
        self.assertContains(r, 'Еске салу')

    def test_no_reminder_for_finished_booking(self):
        self.b.status = 'done'
        self.b.save()
        self.client.force_login(self.owner)
        r = self.client.get(f'/iesi/keste/?kun={self.day.isoformat()}')
        self.assertNotContains(r, 'wa.me')

    def test_stats_requires_login(self):
        self.assertEqual(self.client.get('/iesi/statistika/').status_code, 302)

    def test_stats_counts_and_no_show_rate(self):
        from datetime import timedelta

        from django.utils import timezone
        past = timezone.now() - timedelta(days=1)
        for i, st in enumerate(['done'] * 9 + ['no_show']):
            Booking.objects.create(client_name=f'К{i}', client_phone='+77010000000', service=self.svc,
                                   start=past - timedelta(hours=i), consent=True, status=st, source='online')
        self.client.force_login(self.owner)
        r = self.client.get('/iesi/statistika/?kezen=30')
        self.assertEqual(r.context['done'], 9)
        self.assertEqual(r.context['no_show'], 1)
        self.assertEqual(r.context['rate'], 10.0)
        self.assertEqual(r.context['revenue'], 45000)
        self.assertContains(r, 'Мақсаттан жоғары')

    def test_stats_empty_period(self):
        self.client.force_login(self.owner)
        r = self.client.get('/iesi/statistika/')
        self.assertEqual(r.context['period'], 7)
        self.assertIsNone(r.context['rate'])
        self.assertContains(r, 'мәлімет жоқ')


def timezone_localdate(b):
    from django.utils import timezone
    return timezone.localtime(b.start).date().isoformat()


class Version6Tests(TestCase):
    """Жазылу шегі (ZHL-34), көшірме (ФЕТ-09), әрекеттер журналы (ФЕТ-08), Telegram, шаш үлгілері."""

    def setUp(self):
        from datetime import datetime, timedelta

        from django.contrib.auth.models import User
        from django.utils import timezone
        for wd in range(7):
            WorkingHours.objects.create(weekday=wd, start=time(10), end=time(20))
        self.svc = Service.objects.create(name='Шаш алу', duration_min=30, price=5000)
        tz = timezone.get_current_timezone()
        self.at = lambda d, h: timezone.make_aware(
            datetime.combine(timezone.localdate() + timedelta(days=d), time(h)), tz)
        self.owner = User.objects.create_superuser('iesi', 'i@example.com', 'test-pass-123')

    def book(self, d, h, phone='+77011234567'):
        return self.client.post(f'/zhazylu/{self.svc.pk}/', {
            'start': self.at(d, h).isoformat(), 'client_name': 'Тест', 'client_phone': phone, 'consent': 'on'})

    def test_third_booking_same_day_rejected(self):
        self.assertEqual(self.book(2, 12).status_code, 302)
        self.assertEqual(self.book(2, 13).status_code, 302)  # екеуі рұқсат: мысалы, әке мен бала
        r = self.book(2, 15)
        self.assertContains(r, '2 жазылудан артық болмайды')
        self.assertEqual(Booking.objects.count(), 2)

    def test_limit_is_per_phone_and_per_day(self):
        self.book(2, 12)
        self.book(2, 13)
        self.assertEqual(self.book(3, 12).status_code, 302)
        self.assertEqual(self.book(2, 15, phone='+77019998877').status_code, 302)

    def test_cancelled_booking_does_not_count(self):
        self.book(2, 12)
        self.book(2, 13)
        Booking.objects.update(status='cancelled')
        self.assertEqual(self.book(2, 15).status_code, 302)

    def test_status_log_written_by_client_and_owner(self):
        from django.core import signing

        from .models import StatusLog
        from .views import SALT
        self.book(2, 12)
        b = Booking.objects.get()
        self.client.force_login(self.owner)
        day = timezone_localdate(b)
        self.client.post(f'/iesi/keste/?kun={day}', {'id': b.pk, 'status': 'no_show'})
        self.client.logout()
        log = list(StatusLog.objects.order_by('pk').values_list('who', 'action', 'old', 'new'))
        self.assertEqual(log[0], ('клиент (онлайн)', 'жасалды', '', 'new'))
        self.assertEqual(log[1], ('iesi', 'статус', 'new', 'no_show'))
        b2 = Booking.objects.create(client_name='Т', client_phone='+77010000000', service=self.svc,
                                    start=self.at(3, 12), consent=True)
        self.client.post(f"/zhazylu/basqaru/{signing.dumps(b2.pk, salt=SALT)}/", {'action': 'cancel'})
        self.assertTrue(StatusLog.objects.filter(booking=b2, action='бас тартты', new='cancelled').exists())

    def test_status_log_is_read_only_in_admin(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get('/admin/booking/statuslog/').status_code, 200)
        self.assertEqual(self.client.get('/admin/booking/statuslog/add/').status_code, 403)

    def test_backup_download_only_for_owner(self):
        from unittest import mock
        self.assertEqual(self.client.get('/iesi/backup/').status_code, 302)
        self.client.force_login(self.owner)
        with mock.patch('booking.views.make_backup') as mb:
            import tempfile
            from pathlib import Path
            f = Path(tempfile.mkdtemp()) / 'zhazyl-test.sqlite3'
            f.write_bytes(b'x')
            mb.return_value = f
            r = self.client.get('/iesi/backup/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('attachment', r['Content-Disposition'])

    def test_telegram_sent_only_when_configured(self):
        import os
        from unittest import mock
        with mock.patch('booking.notify.send') as send:
            with self.captureOnCommitCallbacks(execute=True):
                self.book(2, 12)
            send.assert_not_called()
            with mock.patch.dict(os.environ, {'TELEGRAM_BOT_TOKEN': 't', 'TELEGRAM_CHAT_ID': '1'}):
                with self.captureOnCommitCallbacks(execute=True):
                    self.book(3, 12)
            send.assert_called_once()
            self.assertIn('Жаңа жазылу', send.call_args[0][0])

    def test_telegram_failure_does_not_break_booking(self):
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {'TELEGRAM_BOT_TOKEN': 't', 'TELEGRAM_CHAT_ID': '1'}), \
                mock.patch('urllib.request.urlopen', side_effect=OSError('желі жоқ')):
            with self.captureOnCommitCallbacks(execute=True):
                r = self.book(2, 12)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Booking.objects.count(), 1)

    def test_styles_page_links_to_service(self):
        r = self.client.get('/ulgiler/')
        self.assertContains(r, 'Фейд')
        self.assertContains(r, f'/zhazylu/{self.svc.pk}/')
        self.assertContains(r, 'Қызмет әзірге қосылмаған')  # «Сақал түзету» қызметі жоқ

    def test_index_shows_nearest_slot_and_russian_styles(self):
        r = self.client.get('/')
        self.assertContains(r, 'Ең жақын бос уақыт')
        self.client.get('/til/ru/')
        self.assertContains(self.client.get('/ulgiler/'), 'Записаться на эту стрижку')

    def test_media_only_serves_style_photos(self):
        self.assertEqual(self.client.get('/media/../db.sqlite3').status_code, 404)
        self.assertEqual(self.client.get('/media/ulgi/zhoq.jpg').status_code, 404)


    def test_booking_title_uses_local_time(self):
        b = Booking.objects.create(client_name='Т', client_phone='+77010000000', service=self.svc,
                                   start=self.at(2, 12), consent=True)
        self.assertTrue(str(b).split(' — ')[0].endswith('12:00'))

    def test_ai_illustration_shown_with_label(self):
        from .models import ILLUSTRATION_DIR, Style
        f = ILLUSTRATION_DIR / 'test-only.webp'
        f.write_bytes(b'RIFF0000WEBP')
        try:
            Style.objects.filter(name='Фейд').update(illustration='test-only.webp')
            r = self.client.get('/ulgiler/')
            self.assertContains(r, '/ulgi-suret/test-only.webp')
            self.assertContains(r, 'Суреттеме, ЖИ жасаған')
            self.assertEqual(self.client.get('/ulgi-suret/test-only.webp').status_code, 200)
        finally:
            f.unlink()
        self.assertEqual(self.client.get('/ulgi-suret/..%2Fmodels.py').status_code, 404)

    def test_missing_illustration_falls_back_to_sketch(self):
        from .models import Style
        Style.objects.update(illustration='zhoq.webp')
        self.assertContains(self.client.get('/ulgiler/'), 'class="sketch"')

    def test_index_groups_numbered_services(self):
        Service.objects.create(name='Шаш алу №2', duration_min=60, price=8000)
        Service.objects.create(name='Шаш алу №3', duration_min=30, price=4000)
        r = self.client.get('/')
        self.assertEqual(r.content.decode().count('class="p-name">Шаш алу<'), 1)
        self.assertContains(r, '4000 ₸')
        self.assertContains(r, 'бастап')

    def test_site_photo_view(self):
        from .models import SITE_PHOTO_DIR
        f = SITE_PHOTO_DIR / 'test-only.webp'
        f.write_bytes(b'RIFF0000WEBP')
        try:
            self.assertEqual(self.client.get('/suret/test-only.webp').status_code, 200)
        finally:
            f.unlink()
        self.assertEqual(self.client.get('/suret/zhoq.webp').status_code, 404)

    def test_done_page_has_open_button(self):
        self.book(2, 12)
        r = self.client.get('/dayin/')
        self.assertContains(r, 'Жазылуымды ашу')
        path = r.context['path']
        self.assertTrue(path.startswith('/zhazylu/basqaru/'))
        self.assertEqual(self.client.get(path).status_code, 200)

    def test_links_use_site_url_when_set(self):
        from django.test import override_settings
        self.book(2, 12)
        with override_settings(SITE_URL='https://demo-8000.app.github.dev/'):
            r = self.client.get('/dayin/')
        self.assertContains(r, 'value="https://demo-8000.app.github.dev/zhazylu/basqaru/')

    def test_payment_at_place_shown(self):
        self.assertContains(self.client.get('/'), 'қызметтен кейін, шаштаразда')
        self.book(2, 12)
        self.assertContains(self.client.get('/dayin/'), 'шаштаразда төленеді')

class BackupTests(TransactionTestCase):
    """ФЕТ-09: көшірме нақты дерекқор қосылымынан жасалады (транзакциясыз тест)."""

    def test_backup_command_creates_valid_copy(self):
        import tempfile
        from datetime import timedelta
        from io import StringIO
        from pathlib import Path

        from django.core.management import call_command
        from django.utils import timezone
        svc = Service.objects.create(name='Шаш алу', duration_min=30, price=5000)
        Booking.objects.create(client_name='Т', client_phone='+77011234567', service=svc,
                               start=timezone.now() + timedelta(days=2), consent=True)
        with tempfile.TemporaryDirectory() as d:
            out = StringIO()
            for _ in range(3):
                call_command('backup_jasau', dir=d, keep=2, stdout=out)
            self.assertIn('тексеруден өтті', out.getvalue())
            self.assertLessEqual(len(list(Path(d).glob('zhazyl-*.sqlite3'))), 2)



class MigrationsTests(TestCase):
    """Модельдегі әр өзгеріске миграция бар: ешбір компьютерде «changes not yet reflected» шықпайды."""

    def test_no_missing_migrations(self):
        from io import StringIO

        from django.core.management import call_command
        call_command('makemigrations', 'booking', '--check', '--dry-run', stdout=StringIO())


class FreeRemainderTests(TestCase):
    """Тегін қалған тапсырмалар: шеберлер (ZHL-19, 22), клиент тарихы (ZHL-30), келмегендерді белгілеу (ZHL-31),
    күнтізбе файлы (ZHL-24, ZHL-11), кіруді бұғаттау (ZHL-32)."""

    def setUp(self):
        from datetime import datetime, timedelta

        from django.contrib.auth.models import User
        from django.core.cache import cache
        from django.utils import timezone
        cache.clear()
        for wd in range(7):
            WorkingHours.objects.create(weekday=wd, start=time(10), end=time(20))
        self.svc = Service.objects.create(name='Шаш алу', duration_min=30, price=5000)
        tz = timezone.get_current_timezone()
        self.at = lambda d, h: timezone.make_aware(
            datetime.combine(timezone.localdate() + timedelta(days=d), time(h)), tz)
        self.owner = User.objects.create_superuser('iesi', 'i@example.com', 'test-pass-123')

    def masters(self, n):
        from .models import Master
        return [Master.objects.create(name=f'Шебер {i}', order=i) for i in range(n)]

    def book(self, d, h, phone='+77011234567', **extra):
        return self.client.post(f'/zhazylu/{self.svc.pk}/', {
            'start': self.at(d, h).isoformat(), 'client_name': 'Тест', 'client_phone': phone,
            'consent': 'on', **extra})

    def test_same_time_free_for_other_master(self):
        from .slots import free_slots
        a, b = self.masters(2)
        Booking.objects.create(client_name='Ә', client_phone='+77010000001', service=self.svc,
                               start=self.at(2, 12), consent=True, master=a)
        day = self.at(2, 12).date()
        self.assertNotIn(self.at(2, 12), free_slots(self.svc, day, master=a))
        self.assertIn(self.at(2, 12), free_slots(self.svc, day, master=b))
        Booking(client_name='Б', client_phone='+77010000002', service=self.svc,
                start=self.at(2, 12), consent=True, master=b).full_clean()  # қате жоқ

    def test_one_master_assigned_without_choice(self):
        (m,) = self.masters(1)
        r = self.client.get(f'/zhazylu/{self.svc.pk}/')
        self.assertNotContains(r, 'Шеберді таңдаңыз')
        self.assertEqual(self.book(2, 12).status_code, 302)
        self.assertEqual(Booking.objects.get().master, m)

    def test_client_chooses_master(self):
        a, b = self.masters(2)
        self.assertContains(self.client.get(f'/zhazylu/{self.svc.pk}/'), 'Шеберді таңдаңыз')
        self.assertEqual(self.book(2, 12, sheber=b.pk).status_code, 302)
        self.assertEqual(self.book(2, 12, phone='+77010000003', sheber=a.pk).status_code, 302)
        self.assertEqual(sorted(Booking.objects.values_list('master__name', flat=True)), ['Шебер 0', 'Шебер 1'])

    def test_client_history_for_owner_only(self):
        for i, st in enumerate(['done', 'no_show', 'no_show']):
            Booking.objects.create(client_name='Нұрлан', client_phone='+77015550000', service=self.svc,
                                   start=self.at(-i - 1, 12), consent=True, status=st)
        url = '/iesi/klient/?tel=%2B77015550000'
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.owner)
        r = self.client.get(url)
        self.assertContains(r, 'Нұрлан')
        self.assertEqual((r.context['total'], r.context['no_show']), (3, 2))
        self.assertTrue(r.context['flag'])

    def test_schedule_flags_frequent_no_show(self):
        for i in range(2):
            Booking.objects.create(client_name='Нұрлан', client_phone='+77015550000', service=self.svc,
                                   start=self.at(-i - 1, 12), consent=True, status='no_show')
        Booking.objects.create(client_name='Нұрлан', client_phone='+77015550000', service=self.svc,
                               start=self.at(1, 12), consent=True)
        self.client.force_login(self.owner)
        r = self.client.get(f'/iesi/keste/?kun={self.at(1, 12).date().isoformat()}')
        self.assertContains(r, 'Бұрын келмеген: 2')

    def test_calendar_file_has_two_reminders(self):
        self.book(2, 12)
        r = self.client.get('/dayin/')
        ics = r.context['ics']
        self.assertContains(r, 'Телефон күнтізбесіне қосу')
        f = self.client.get(ics)
        self.assertEqual(f['Content-Type'], 'text/calendar; charset=utf-8')
        body = f.content.decode()
        self.assertIn('BEGIN:VEVENT', body)
        self.assertIn('TRIGGER:-P1D', body)
        self.assertIn('TRIGGER:-PT2H', body)
        self.assertEqual(self.client.get('/zhazylu/kuntizbe/joq.ics').status_code, 404)

    def test_login_locked_after_five_failures(self):
        for _ in range(5):
            self.client.post('/admin/login/', {'username': 'iesi', 'password': 'qate'})
        r = self.client.post('/admin/login/', {'username': 'iesi', 'password': 'test-pass-123'})
        self.assertEqual(r.status_code, 429)
        self.assertContains(r, 'Кіру 15 минутқа жабылды', status_code=429)
        from django.core.cache import cache
        cache.clear()  # 15 минут өтті
        r = self.client.post('/admin/login/', {'username': 'iesi', 'password': 'test-pass-123'})
        self.assertEqual(r.status_code, 302)

    def test_success_resets_counter(self):
        for _ in range(4):
            self.client.post('/admin/login/', {'username': 'iesi', 'password': 'qate'})
        ok = self.client.post('/admin/login/', {'username': 'iesi', 'password': 'test-pass-123'})
        self.assertEqual(ok.status_code, 302)
        self.client.logout()
        self.client.post('/admin/login/', {'username': 'iesi', 'password': 'qate'})
        r = self.client.post('/admin/login/', {'username': 'iesi', 'password': 'test-pass-123'})
        self.assertEqual(r.status_code, 302)

    def test_new_texts_translated(self):
        from .i18n import tr
        self.assertEqual(tr('Шеберді таңдаңыз', 'ru'), 'Выберите мастера')
