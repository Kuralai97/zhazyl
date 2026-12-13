from pathlib import Path

from django.core.files.storage import FileSystemStorage
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models


class Service(models.Model):
    """ZHL-17: шебер ұсынатын қызмет."""
    name = models.CharField('Атауы', max_length=100)
    duration_min = models.PositiveIntegerField('Ұзақтығы, мин', validators=[MinValueValidator(5)])
    price = models.PositiveIntegerField('Бағасы, ₸')
    is_active = models.BooleanField('Белсенді', default=True)

    class Meta:
        verbose_name = 'Қызмет'
        verbose_name_plural = 'Қызметтер'
        ordering = ['name']

    def __str__(self):
        return f'{self.name} — {self.duration_min} мин, {self.price} ₸'


class WorkingHours(models.Model):
    """ZHL-13: аптаның әр күніндегі жұмыс уақыты."""
    WEEKDAYS = [(0, 'Дүйсенбі'), (1, 'Сейсенбі'), (2, 'Сәрсенбі'), (3, 'Бейсенбі'),
                (4, 'Жұма'), (5, 'Сенбі'), (6, 'Жексенбі')]
    weekday = models.PositiveSmallIntegerField('Күн', choices=WEEKDAYS, unique=True)
    is_day_off = models.BooleanField('Демалыс', default=False)
    start = models.TimeField('Басталуы', null=True, blank=True)
    end = models.TimeField('Аяқталуы', null=True, blank=True)
    break_start = models.TimeField('Үзіліс басы', null=True, blank=True)
    break_end = models.TimeField('Үзіліс соңы', null=True, blank=True)

    class Meta:
        verbose_name = 'Жұмыс күні'
        verbose_name_plural = 'Жұмыс кестесі'
        ordering = ['weekday']

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.is_day_off:
            return
        if not self.start or not self.end or self.start >= self.end:
            raise ValidationError('Жұмыс уақытының басы аяғынан ерте болуы керек.')
        if bool(self.break_start) != bool(self.break_end):
            raise ValidationError('Үзілістің басы мен соңы екеуі де толтырылуы керек.')
        if self.break_start and not (self.start <= self.break_start < self.break_end <= self.end):
            raise ValidationError('Үзіліс жұмыс уақытының ішінде болуы керек.')

    def __str__(self):
        if self.is_day_off:
            return f'{self.get_weekday_display()}: демалыс'
        return f'{self.get_weekday_display()}: {self.start:%H:%M}–{self.end:%H:%M}'


class Master(models.Model):
    """ZHL-19: шебер. Белсенді шебер біреу ғана болса, клиентке таңдау көрсетілмейді."""
    name = models.CharField('Аты', max_length=60)
    is_active = models.BooleanField('Жұмыс істейді', default=True)
    order = models.PositiveSmallIntegerField('Реті', default=0)

    class Meta:
        verbose_name = 'Шебер'
        verbose_name_plural = 'Шеберлер'
        ordering = ['order', 'name']

    def __str__(self):
        return self.name


def same_chair(qs, master_id):
    """Бір креслоға түсетін жазылулар: сол шебердікі және шебері көрсетілмегендері.

    Шебер берілмесе (шеберлер енгізілмеген), бұрынғыдай барлық жазылу есептеледі.
    """
    if master_id:
        return qs.filter(models.Q(master_id=master_id) | models.Q(master__isnull=True))
    return qs


class Booking(models.Model):
    """ZHL-28, ZHL-27: жазылу (онлайн немесе иесі қолмен қосқан)."""
    STATUS = [('new', 'Жаңа'), ('done', 'Өтті'), ('no_show', 'Келмей қалды'), ('cancelled', 'Бас тартылды')]
    SOURCE = [('online', 'Онлайн'), ('phone', 'Телефон')]
    client_name = models.CharField('Клиенттің аты', max_length=100)
    client_phone = models.CharField('Телефон', max_length=20)
    service = models.ForeignKey(Service, on_delete=models.PROTECT, verbose_name='Қызмет')
    master = models.ForeignKey(Master, on_delete=models.PROTECT, null=True, blank=True, verbose_name='Шебер')
    start = models.DateTimeField('Басталуы')
    status = models.CharField('Статус', max_length=10, choices=STATUS, default='new')
    source = models.CharField('Қайдан келді', max_length=10, choices=SOURCE, default='phone')
    consent = models.BooleanField('Деректерді өңдеуге келісім', default=False)
    created = models.DateTimeField('Жасалды', auto_now_add=True)

    class Meta:
        verbose_name = 'Жазылу'
        verbose_name_plural = 'Жазылулар'
        ordering = ['start']

    @property
    def end(self):
        from datetime import timedelta
        return self.start + timedelta(minutes=self.service.duration_min)

    def clean(self):
        from django.core.exceptions import ValidationError
        if not self.consent:
            raise ValidationError('Клиенттің деректерді өңдеуге келісімі қажет.')
        if not self.service_id or not self.start:
            return
        busy = same_chair(Booking.objects.exclude(pk=self.pk).exclude(status='cancelled').filter(
            start__date=self.start.date()), self.master_id).select_related('service')
        for b in busy:
            if self.start < b.end and b.start < self.end:
                raise ValidationError(f'Бұл уақыт бос емес: {b.start:%H:%M}–{b.end:%H:%M} жазылумен қабаттасады.')

    def __str__(self):
        from django.utils.timezone import localtime
        return f'{localtime(self.start):%d.%m %H:%M} — {self.client_name}, {self.service.name}'


# --- 6-нұсқа: шаш үлгілері ---

BASE_DIR = Path(__file__).resolve().parent.parent
PHOTO_STORAGE = FileSystemStorage(location=BASE_DIR / 'media', base_url='/media/')


def photo_storage():
    """Сақтау орны функция арқылы беріледі: миграцияға компьютердің абсолютті жолы жазылмайды."""
    return PHOTO_STORAGE


ILLUSTRATION_DIR = Path(__file__).resolve().parent / 'ulgi_suret'
SITE_PHOTO_DIR = Path(__file__).resolve().parent / 'suret'


class Style(models.Model):
    """Шаш және сақал үлгілері: клиент таңдап, керек қызметке бірден жазылады.

    Суретті иесі өз жұмысынан әкімші панелі арқылы жүктейді. Сурет жоқ болса,
    сайт ұзындық параметрлерінен сызба салады.
    """
    LEVELS = [(i, str(i)) for i in range(6)]
    name = models.CharField('Атауы', max_length=60)
    name_ru = models.CharField('Атауы (орысша)', max_length=60, blank=True)
    description = models.CharField('Сипаттамасы', max_length=200)
    description_ru = models.CharField('Сипаттамасы (орысша)', max_length=200, blank=True)
    top = models.CharField('Үсті', max_length=30, blank=True, help_text='мысалы: 3–5 см')
    sides = models.CharField('Екі жағы', max_length=30, blank=True, help_text='мысалы: 0–6 мм')
    top_level = models.PositiveSmallIntegerField('Үсті, сызба үшін (0–5)', choices=LEVELS, default=3)
    side_level = models.PositiveSmallIntegerField('Екі жағы, сызба үшін (0–5)', choices=LEVELS, default=2)
    beard_level = models.PositiveSmallIntegerField('Сақал, сызба үшін (0–5)', choices=LEVELS, default=0)
    service_name = models.CharField('Қай қызметке жазылады', max_length=100,
                                    help_text='Қызмет атауының басы, мысалы: Шаш алу')
    photo = models.FileField('Сурет (өз жұмысыңыз)', upload_to='ulgi/', storage=photo_storage, blank=True,
                             validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])])
    illustration = models.CharField('Суреттеме файлы', max_length=40, blank=True,
                                    help_text='booking/ulgi_suret/ ішіндегі ЖИ суреттемесі; өз суретіңіз басым')
    order = models.PositiveSmallIntegerField('Реті', default=0)
    is_active = models.BooleanField('Көрсету', default=True)

    class Meta:
        verbose_name = 'Шаш үлгісі'
        verbose_name_plural = 'Шаш үлгілері'
        ordering = ['order', 'name']

    def has_illustration(self):
        return bool(self.illustration) and (ILLUSTRATION_DIR / self.illustration).is_file()

    def service(self):
        return Service.objects.filter(is_active=True, name__startswith=self.service_name).order_by('pk').first()

    def __str__(self):
        return self.name


class StatusLog(models.Model):
    """ФЕТ-08, ZHL-33: жазылудың әр өзгерісі журналға жазылады: кім, не, қашан, бұрынғы және жаңа мән.

    Журнал тек толықтырылады: әкімші панелінде өзгерту мен өшіру жабық.
    """
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='log', verbose_name='Жазылу')
    at = models.DateTimeField('Қашан', auto_now_add=True)
    who = models.CharField('Кім', max_length=60)
    action = models.CharField('Не', max_length=30)
    old = models.CharField('Бұрынғы мәні', max_length=40, blank=True)
    new = models.CharField('Жаңа мәні', max_length=40, blank=True)

    class Meta:
        verbose_name = 'Журнал жазбасы'
        verbose_name_plural = 'Әрекеттер журналы'
        ordering = ['-at', '-pk']

    @classmethod
    def write(cls, booking, who, action, old='', new=''):
        return cls.objects.create(booking=booking, who=who, action=action, old=str(old), new=str(new))

    def __str__(self):
        from django.utils.timezone import localtime
        return f'{localtime(self.at):%d.%m %H:%M} {self.who}: {self.action}'
