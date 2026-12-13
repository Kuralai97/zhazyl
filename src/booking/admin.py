from django.contrib import admin
from django.utils.timezone import localtime

from .models import Booking, Master, Service, StatusLog, Style, WorkingHours

admin.site.site_header = '«Ұста» — әкімші панелі'
admin.site.site_title = '«Ұста»'
admin.site.index_title = 'Басқару'
admin.site.site_url = '/iesi/keste/'


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'duration_min', 'price', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name',)


@admin.register(WorkingHours)
class WorkingHoursAdmin(admin.ModelAdmin):
    list_display = ('weekday', 'is_day_off', 'start', 'end', 'break_start', 'break_end')


@admin.register(Master)
class MasterAdmin(admin.ModelAdmin):
    """ZHL-19: шеберлер. Белсенді шебер біреу болса, клиентке таңдау көрсетілмейді."""
    list_display = ('name', 'is_active', 'order')
    list_editable = ('is_active', 'order')


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('start', 'client_name', 'client_phone', 'service', 'master', 'status', 'source')
    list_filter = ('status', 'source', 'master', 'start')
    date_hierarchy = 'start'
    search_fields = ('client_name', 'client_phone')
    actions = ['mark_done', 'mark_no_show']

    def _set_status(self, request, queryset, status):
        for b in queryset.exclude(status=status):
            StatusLog.write(b, request.user.get_username(), 'статус', b.status, status)
            b.status = status
            b.save(update_fields=['status'])

    @admin.action(description='«Өтті» деп белгілеу')
    def mark_done(self, request, queryset):
        self._set_status(request, queryset, 'done')

    @admin.action(description='«Келмей қалды» деп белгілеу')
    def mark_no_show(self, request, queryset):
        self._set_status(request, queryset, 'no_show')

    def save_model(self, request, obj, form, change):
        old = Booking.objects.filter(pk=obj.pk).first() if change else None
        super().save_model(request, obj, form, change)
        who = request.user.get_username()
        if not change:
            StatusLog.write(obj, who, 'қолмен қосылды', new=obj.status)
        elif old and old.status != obj.status:
            StatusLog.write(obj, who, 'статус', old.status, obj.status)
        elif old and old.start != obj.start:
            StatusLog.write(obj, who, 'уақыт ауыстырылды', f'{localtime(old.start):%d.%m %H:%M}',
                            f'{localtime(obj.start):%d.%m %H:%M}')


@admin.register(StatusLog)
class StatusLogAdmin(admin.ModelAdmin):
    """Журналды тек оқуға болады (ФЕТ-08: журнал өзгертілмейді)."""
    list_display = ('at', 'booking', 'who', 'action', 'old', 'new')
    list_filter = ('action', 'who')
    search_fields = ('booking__client_name', 'booking__client_phone')
    date_hierarchy = 'at'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Style)
class StyleAdmin(admin.ModelAdmin):
    list_display = ('name', 'service_name', 'top', 'sides', 'order', 'is_active')
    list_editable = ('order', 'is_active')
    fieldsets = (
        (None, {'fields': ('name', 'description', 'service_name', 'photo', 'illustration', 'order', 'is_active')}),
        ('Орысша', {'fields': ('name_ru', 'description_ru')}),
        ('Ұзындық', {'fields': ('top', 'sides', 'top_level', 'side_level', 'beard_level'),
                     'description': 'Сурет жоқ болса, сайт осы сандардан сызба салады.'}),
    )
