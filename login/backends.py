from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.hashers import check_password, make_password
from django.views.decorators.debug import sensitive_variables
from usuarios.models import UsuarioFake, Medico, Paciente


class ClinicalBackend(ModelBackend):
    @sensitive_variables('password')
    def authenticate(self, request, perfil=None, documento=None, password=None, **kwargs):
        if password is None:
            return None
        identity = UsuarioFake.objects.select_related('user', 'farmacia').filter(
            perfil=perfil, documento=documento).first() if perfil in {'medico','paciente','farmacia'} else None
        if identity is None:
            make_password(password)  # Same password work for unknown identities; no database write.
            return None
        # No setter: Django's automatic hash upgrade must never write in the read-only demo.
        valid = check_password(password, identity.user.password)
        linked = bool(identity.farmacia_id) if perfil == 'farmacia' else (
            Medico if perfil == 'medico' else Paciente).objects.filter(pk=identity.pessoa_id).exists()
        if valid and linked and self.user_can_authenticate(identity.user):
            return identity.user
        return None


class LocalAdminBackend(ModelBackend):
    """Apply the same persistent budgets to Django's separate local admin login."""
    @sensitive_variables('password')
    def authenticate(self, request, username=None, password=None, **kwargs):
        from django.conf import settings
        if settings.READ_ONLY_DEMO or username is None or password is None:
            return None
        from django.db import OperationalError
        from .throttle import reserve, release_success, record
        identifier = 'admin:' + str(username)[:150]
        address = request.META.get('REMOTE_ADDR', '') if request else ''
        try:
            reservations = reserve(identifier, address)
        except OperationalError:
            reservations = None
        if reservations is None:
            make_password(password)
            record('admin_blocked', identifier, address)
            return None
        user = super().authenticate(request, username=username, password=password)
        if user is not None:
            release_success(reservations)
        record('admin_success' if user else 'admin_failure', identifier, address)
        return user

    def get_user(self, user_id):
        from django.conf import settings
        return None if settings.READ_ONLY_DEMO else super().get_user(user_id)
