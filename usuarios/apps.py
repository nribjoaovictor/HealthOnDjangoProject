from django.apps import AppConfig


class UsuariosConfig(AppConfig):
    name = 'usuarios'

    def ready(self):
        from healthon.audit import install_receivers
        install_receivers()
        from django.conf import settings
        from django.contrib.auth.signals import user_logged_in
        from django.contrib.auth.models import update_last_login
        user_logged_in.disconnect(dispatch_uid='update_last_login')

        def writable_last_login(sender, user, **kwargs):
            if not settings.READ_ONLY_DEMO:
                update_last_login(sender, user, **kwargs)

        user_logged_in.connect(writable_last_login, dispatch_uid='healthon_last_login', weak=False)

        from healthon.audit import install_receivers
        install_receivers()

        from usuarios.consent import clear_on_login
        user_logged_in.connect(clear_on_login, dispatch_uid='healthon_consent_clear', weak=False)
