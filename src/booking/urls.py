from django.urls import path

from . import views

app_name = 'booking'
urlpatterns = [
    path('', views.index, name='index'),
    path('zhazylu/<int:service_id>/', views.book, name='book'),
    path('dayin/', views.done, name='done'),
    path('zhazylu/basqaru/<str:token>/', views.manage, name='manage'),
    path('iesi/keste/', views.schedule, name='schedule'),
    path('iesi/statistika/', views.stats, name='stats'),
    path('til/<str:code>/', views.til, name='til'),
    path('ulgiler/', views.styles, name='styles'),
    path('media/<path:path>', views.media, name='media'),
    path('ulgi-suret/<str:name>', views.illustration, name='illustration'),
    path('suret/<str:name>', views.site_photo, name='photo'),
    path('iesi/backup/', views.backup_download, name='backup'),
    path('iesi/klient/', views.client_history, name='klient'),
    path('zhazylu/kuntizbe/<str:token>.ics', views.calendar_file, name='ics'),
]
