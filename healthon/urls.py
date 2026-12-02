from django.conf import settings
from django.contrib import admin
from django.urls import path, include
from django.templatetags.static import static
from django.views.generic import RedirectView
from login import views as login_views
from usuarios import views as usuarios_views
from usuarios import consent_views, qr_views

favicon_view = RedirectView.as_view(url=static('favicon.ico'), permanent=False)
favicon_view.demo_readable = True

urlpatterns = [
    path('prescricoes/<int:id>/qrcode/', qr_views.qr_data, name='qr_data'),
    path('prescricoes/<int:id>/qrcode.png', qr_views.qr_image, name='qr_image'),
    path('farmacia/consultar/', qr_views.lookup, name='qr_lookup'),
    path('farmacia/dispensacao/<int:id>/', qr_views.receipt, name='dispense_receipt'),
    path('favicon.ico', favicon_view, name='favicon'),
    path('termos/', consent_views.consent_terms, name='consent_terms'),
    path('termos/aceitar/', consent_views.consent_accept, name='consent_accept'),
    path('meu-perfil/', consent_views.my_profile, name='my_profile'),


    path('', login_views.login_view, name='login'),
    path('login/', include('login.urls')),

    path('medico/', usuarios_views.dashboard_medico, name='dashboard_medico'),
    path('paciente/', usuarios_views.dashboard_paciente, name='dashboard_paciente'),
    path('farmacia/', usuarios_views.dashboard_farmacia, name='dashboard_farmacia'),

    path('medico/', include('usuarios.urls')),
]
if not settings.READ_ONLY_DEMO:
    urlpatterns.append(path("admin/", admin.site.urls))
