"""Whitelisted security metadata only; never serialize requests, credentials or clinical data."""
from contextvars import ContextVar
import fcntl
import json
import logging
import os
from pathlib import Path
import stat
from django.conf import settings
from django.db import transaction
from django.utils import timezone

_request = ContextVar('healthon_audit_request', default=None)


def event(operation, result, *, resource=None, object_id=None, user=None, request=None):
    request = request if request is not None else _request.get()
    if request is None:
        return  # Migrations, builds, seeds and background fixtures are not user actions.
    user = user if user is not None else getattr(request, 'user', None)
    authenticated = user is not None and user.is_authenticated
    profile = None
    if authenticated:
        from usuarios.models import UsuarioFake
        profile = UsuarioFake.objects.filter(user_id=user.pk).values_list('perfil', flat=True).first()
        if profile is None and user.is_staff:
            profile = 'admin'
    data = {'timestamp': timezone.now().isoformat(), 'user_id': user.pk if authenticated else None,
            'profile': profile, 'operation': operation, 'result': result,
            'resource': resource, 'object_id': object_id if isinstance(object_id, int) else None}
    line = json.dumps(data, ensure_ascii=False, separators=(',', ':'))

    def persist():
        if not settings.READ_ONLY_DEMO:
            path = Path(settings.AUDIT_LOG_PATH)
            try:
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                if path.parent.is_symlink() or stat.S_IMODE(path.parent.stat().st_mode) & 0o077:
                    raise OSError('Diretório de auditoria deve ser privado.')
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
                with os.fdopen(fd, 'a', encoding='utf-8') as stream:
                    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                        raise OSError('Arquivo de auditoria inválido.')
                    os.fchmod(stream.fileno(), 0o600)
                    fcntl.flock(stream, fcntl.LOCK_EX)
                    stream.write(line + '\n')
                    stream.flush()
                    os.fsync(stream.fileno())
            except OSError:
                logging.getLogger('healthon.audit').error(json.dumps({'operation':'audit_storage','result':'unavailable'}))
        logging.getLogger('healthon.audit').info(line)
    transaction.on_commit(persist)


class AuthenticationAuditHandler(logging.Handler):
    def emit(self, record):
        # Discard legacy message arguments containing pseudonymous digests.
        name = record.args[0] if isinstance(record.args, tuple) and record.args else None
        if name in {'blocked','admin_blocked'}:
            event('authentication', 'blocked')
        elif name == 'password_changed':
            # User signals below cover all password changes, including native admin/forms.
            pass
        elif name is None and record.levelno >= logging.WARNING:
            event('authentication_storage', 'unavailable')


class AuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def process_view(self, request, view_func, view_args, view_kwargs):
        if hasattr(view_func, 'demo_readable') and not request.user.is_authenticated:
            event('access', 'denied', resource=request.resolver_match.url_name, request=request)

    def __call__(self, request):
        marker = _request.set(request)
        try:
            response = self.get_response(request)
            match = request.resolver_match
            if match and response.status_code in {403,404,405}:
                identifier = next((v for v in match.kwargs.values() if isinstance(v,int)), None)
                event('access', 'denied_or_not_found' if response.status_code == 404 else 'denied',
                      resource=match.url_name, object_id=identifier)
            if match and request.method == 'POST' and response.status_code == 200 and (match.url_name or '').endswith(('_create','_update')):
                event('create' if match.url_name.endswith('_create') else 'update', 'validation_failed', resource=match.url_name)
            return response
        finally:
            _request.reset(marker)


def install_receivers():
    from django.contrib.auth import get_user_model
    from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
    from django.db.models.signals import post_save, post_delete, pre_save
    from usuarios import models

    def signed_in(sender, request, user, **kwargs):
        event('login', 'success', request=request, user=user)
    def signed_out(sender, request, user, **kwargs):
        event('logout', 'success', request=request, user=user)
    def failed(sender, request, **kwargs):
        event('login', 'failure', request=request)
    user_logged_in.connect(signed_in, dispatch_uid='audit_login', weak=False)
    user_logged_out.connect(signed_out, dispatch_uid='audit_logout', weak=False)
    user_login_failed.connect(failed, dispatch_uid='audit_login_failed', weak=False)

    def saved(sender, instance, created, raw=False, **kwargs):
        if not raw:
            event('create' if created else 'update', 'success', resource=sender._meta.label_lower, object_id=instance.pk)
    def deleted(sender, instance, **kwargs):
        event('delete','success',resource=sender._meta.label_lower,object_id=instance.pk)
    for name in ['Pessoa','UsuarioFake','Paciente','Medico','Farmacia','Farmaceutico','Medicamento','PrescricaoMedica','ItemPrescricao','Venda','ItemVenda']:
        model = getattr(models,name)
        post_save.connect(saved, sender=model, dispatch_uid='audit_save_'+name, weak=False)
        post_delete.connect(deleted, sender=model, dispatch_uid='audit_delete_'+name, weak=False)

    User = get_user_model()
    def before_user_save(sender, instance, raw=False, **kwargs):
        instance._audit_password_changed = False
        if not raw and instance.pk and _request.get() is not None:
            old = User.objects.filter(pk=instance.pk).values_list('password', flat=True).first()
            instance._audit_password_changed = old is not None and old != instance.password
    def after_user_save(sender, instance, **kwargs):
        if getattr(instance,'_audit_password_changed',False):
            event('password_change','success',resource='auth.user',object_id=instance.pk)
    pre_save.connect(before_user_save, sender=User, dispatch_uid='audit_password_before', weak=False)
    post_save.connect(after_user_save, sender=User, dispatch_uid='audit_password_after', weak=False)
