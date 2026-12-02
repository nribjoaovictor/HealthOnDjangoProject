from usuarios.test_support import accept_terms
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
from types import SimpleNamespace
from unittest.mock import patch
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, identify_hasher
from django.contrib.sessions.models import Session
from django.core.exceptions import FieldDoesNotExist
from django.db import OperationalError, close_old_connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from usuarios.identity import create_identity
from usuarios.models import Medico, Paciente, Farmacia, Pessoa, UsuarioFake, AuthAttemptBucket
from usuarios.forms import MedicoForm, PacienteForm
from .throttle import reserve

TEST_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']  # Fast native hasher only for tests.
PASSWORD = 'Academic!OriginalPass2026'
NEW_PASSWORD = 'Academic!ChangedPass2026'


@override_settings(PASSWORD_HASHERS=TEST_HASHERS)
class AuthenticationSecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        logging.getLogger('healthon.authentication').setLevel(logging.WARNING)
        cls.doctor = Medico.objects.create(nome='Audit Doctor', cpf='doc-doctor', login='doctor', crm='audit', especialidade='clinico_geral')
        cls.patient = Paciente.objects.create(nome='Audit Patient', cpf='doc-patient', login='patient', cadastrado_por=cls.doctor)
        cls.pharmacy = Farmacia.objects.create(nome='Audit Pharmacy', cnpj='doc-pharmacy', login='pharmacy')
        cls.identities = []
        for actor, role in [(cls.doctor,'medico'), (cls.patient,'paciente'), (cls.pharmacy,'farmacia')]:
            cls.identities.append(create_identity(actor, role, PASSWORD))

    def enter(self, client=None, index=0, password=PASSWORD, **extra):
        client = client or self.client
        identity = self.identities[index]
        response = client.post(reverse('login'), {'perfil':identity.perfil, 'documento':identity.documento, 'senha':password}, **extra)
        if response.status_code == 302: accept_terms(client)
        return response

    def doctor_data(self, **updates):
        data = dict(nome=self.doctor.nome, cpf=self.doctor.cpf, login=self.doctor.login,
                    crm=self.doctor.crm, especialidade=self.doctor.especialidade)
        data.update(updates)
        return data

    def test_native_login_all_three_profiles(self):
        for i, name in enumerate(['dashboard_medico','dashboard_paciente','dashboard_farmacia']):
            self.assertEqual(self.enter(index=i).status_code, 302)
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
            self.assertEqual(self.client.post(reverse('logout')).status_code, 302)

    def test_incorrect_password_and_unknown_identity_are_generic(self):
        self.enter(password='not-correct')
        self.assertNotIn('_auth_user_id', self.client.session)
        response = self.client.post(reverse('login'), {'perfil':'medico','documento':'absent','senha':'not-correct'})
        self.assertContains(response, 'Não foi possível entrar.')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_single_hash_source_and_no_legacy_password_fields(self):
        for model in [Pessoa, Farmacia, UsuarioFake]:
            with self.assertRaises(FieldDoesNotExist): model._meta.get_field('senha')
        for identity in self.identities:
            self.assertNotEqual(identity.user.password, PASSWORD)
            self.assertTrue(check_password(PASSWORD, identity.user.password))
            identify_hasher(identity.user.password)
        self.assertGreaterEqual(get_user_model()._meta.get_field('password').max_length, 128)

    def test_valid_registration_uses_submitted_password(self):
        self.enter()
        response = self.client.post(reverse('paciente_create'), {'nome':'New Patient','cpf':'new-doc','login':'new-login','senha':NEW_PASSWORD,'confirmar_senha':NEW_PASSWORD})
        self.assertEqual(response.status_code, 302)
        identity = UsuarioFake.objects.select_related('user').get(documento='new-doc')
        self.assertTrue(check_password(NEW_PASSWORD, identity.user.password))
        self.assertFalse(check_password('123', identity.user.password))
        self.assertEqual(identity.pessoa.paciente.cadastrado_por, self.doctor)

    def test_weak_password_and_confirmation_are_required(self):
        for password, confirmation in [('x','x'), (NEW_PASSWORD,'different'), (NEW_PASSWORD,'')]:
            form = PacienteForm(data={'nome':'New','cpf':'new-doc','login':'new-login','senha':password,'confirmar_senha':confirmation})
            self.assertFalse(form.is_valid())
        self.assertEqual(UsuarioFake.objects.count(), 3)

    def test_edit_without_password_preserves_hash(self):
        identity = self.identities[0]
        before = identity.user.password
        form = MedicoForm(self.doctor_data(nome='Updated Name'), instance=self.doctor, actor_user=identity.user)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        identity.user.refresh_from_db()
        self.assertEqual(identity.user.password, before)

    def test_form_masks_password_and_does_not_prefill(self):
        identity = self.identities[0]
        form = MedicoForm(instance=self.doctor, actor_user=identity.user)
        for field in ['senha','senha_atual','confirmar_senha']:
            self.assertEqual(form.fields[field].widget.input_type, 'password')
            self.assertIsNone(form[field].value())
        self.assertNotIn(identity.user.password, form.as_p())

    def test_self_edit_requires_current_password(self):
        identity = self.identities[0]
        for current in ['', 'incorrect']:
            form = MedicoForm(self.doctor_data(senha=NEW_PASSWORD, confirmar_senha=NEW_PASSWORD, senha_atual=current), instance=self.doctor, actor_user=identity.user)
            self.assertFalse(form.is_valid())
        self.enter()
        response = self.client.post(reverse('medico_update', args=[self.doctor.pk]), self.doctor_data(senha=NEW_PASSWORD, confirmar_senha=NEW_PASSWORD, senha_atual=PASSWORD))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.enter(password=PASSWORD).status_code, 200)
        self.assertEqual(self.enter(password=NEW_PASSWORD).status_code, 302)

    def test_cannot_change_third_party_password_or_login_document(self):
        identity = self.identities[1]
        form = PacienteForm({'nome':self.patient.nome,'cpf':'changed-third-party','login':self.patient.login,'senha':NEW_PASSWORD,'confirmar_senha':NEW_PASSWORD}, instance=self.patient, actor_user=self.identities[0].user)
        self.assertFalse(form.is_valid())
        identity.user.refresh_from_db()
        self.assertTrue(check_password(PASSWORD, identity.user.password))

    def test_self_document_change_preserves_stable_identity(self):
        identity = self.identities[0]
        self.enter()
        response = self.client.post(reverse('medico_update', args=[self.doctor.pk]), self.doctor_data(cpf='new-document'))
        self.assertEqual(response.status_code, 302)
        identity.refresh_from_db()
        self.assertEqual(identity.pessoa_id, self.doctor.pk)
        self.assertEqual(self.client.get(reverse('dashboard_medico')).status_code, 200)
        from django.test import Client
        other = Client()
        self.assertEqual(other.post('/', {'perfil':'medico','documento':'new-document','senha':PASSWORD}).status_code, 302)
        accept_terms(other)
        self.assertEqual(other.post('/', {'perfil':'medico','documento':self.doctor.cpf,'senha':PASSWORD}).status_code, 200)

    def test_five_failures_block_and_expire_automatically(self):
        import time
        now = int(time.time())
        with patch('login.throttle.time', SimpleNamespace(time=lambda:now)):
            for _ in range(5): self.assertEqual(self.enter(password='wrong').status_code, 200)
            self.assertEqual(self.enter().status_code, 200)
        with patch('login.throttle.time', SimpleNamespace(time=lambda:now+301)):
            self.assertEqual(self.enter().status_code, 302)

    def test_identity_budget_cannot_be_bypassed_by_changing_ip(self):
        for i in range(5): self.enter(password='wrong', REMOTE_ADDR=f'192.0.2.{i+1}')
        self.assertEqual(self.enter(REMOTE_ADDR='192.0.2.100').status_code, 200)

    @override_settings(AUTH_ORIGIN_LIMIT=3)
    def test_origin_budget_ignores_untrusted_forwarded_headers(self):
        for i in range(3):
            self.client.post('/', {'perfil':'medico','documento':f'absent-{i}','senha':'wrong'}, HTTP_X_FORWARDED_FOR=f'192.0.2.{i}')
        self.assertEqual(self.enter(HTTP_X_FORWARDED_FOR='192.0.2.200').status_code, 200)

    def test_audit_logs_redact_identifiers_and_secrets(self):
        with self.assertLogs('healthon.authentication', level='INFO') as captured:
            self.enter(password='wrong', REMOTE_ADDR='192.0.2.24')
        output = '\n'.join(captured.output)
        for forbidden in [self.identities[0].documento, '192.0.2.24', PASSWORD, 'wrong']:
            self.assertNotIn(forbidden, output)

    def test_login_renews_session_and_contains_only_internal_auth_data(self):
        session = self.client.session
        session['prelogin'] = 'test'
        session.save()
        old = session.session_key
        self.enter()
        self.assertNotEqual(old, self.client.session.session_key)
        self.assertFalse(Session.objects.filter(session_key=old).exists())
        key = self.client.session.session_key
        self.enter()
        self.assertNotEqual(key, self.client.session.session_key)
        for field in ['documento','usuario_nome','usuario_logado']:
            self.assertNotIn(field, self.client.session)
        cookie = self.client.cookies[settings.SESSION_COOKIE_NAME]
        for identity in self.identities:
            self.assertNotIn(identity.documento, cookie.value)
        self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['samesite'], 'Lax')

    def test_expired_local_session_is_rejected(self):
        self.enter()
        Session.objects.filter(session_key=self.client.session.session_key).update(expire_date=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.client.get(reverse('dashboard_medico')).status_code, 302)
        self.assertEqual(settings.SESSION_COOKIE_AGE, 3600)

    def test_logout_invalidates_copied_local_session(self):
        from django.test import Client
        self.enter()
        copied = self.client.cookies[settings.SESSION_COOKIE_NAME].value
        self.client.post(reverse('logout'))
        other = Client(); other.cookies[settings.SESSION_COOKIE_NAME] = copied
        self.assertEqual(other.get(reverse('dashboard_medico')).status_code, 302)

    def test_get_logout_does_not_end_session(self):
        for index, profile in enumerate(['medico','paciente','farmacia']):
            self.enter(index=index)
            self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
            self.assertEqual(self.client.get(reverse('dashboard_' + profile)).status_code, 200)
            self.client.post(reverse('logout'))

    def test_logout_requires_csrf(self):
        from django.test import Client
        for index, profile in enumerate(['medico','paciente','farmacia']):
            self.enter(index=index)
            secured = Client(enforce_csrf_checks=True)
            secured.cookies = self.client.cookies
            self.assertEqual(secured.post(reverse('logout')).status_code, 403)
            token = secured.get(reverse('dashboard_' + profile)).cookies['csrftoken'].value
            self.assertEqual(secured.post(reverse('logout'), {'csrfmiddlewaretoken':token}).status_code, 302)

    def test_password_change_invalidates_all_previous_sessions(self):
        from django.test import Client
        other = Client()
        self.enter(); self.enter(client=other)
        self.assertEqual(self.client.post(reverse('password_change'), {'old_password':PASSWORD, 'new_password1':NEW_PASSWORD, 'new_password2':NEW_PASSWORD}).status_code, 302)
        self.assertEqual(other.get(reverse('dashboard_medico')).status_code, 302)
        self.assertEqual(self.client.get(reverse('dashboard_medico')).status_code, 302)
        self.assertEqual(self.enter(password=PASSWORD).status_code, 200)
        self.assertEqual(self.enter(password=NEW_PASSWORD).status_code, 302)

    def test_password_change_available_to_all_profiles_and_validates(self):
        for i in range(3):
            self.enter(index=i)
            self.assertEqual(self.client.get(reverse('password_change')).status_code, 200)
            self.assertEqual(self.client.post(reverse('password_change'), {'old_password':'wrong','new_password1':NEW_PASSWORD,'new_password2':NEW_PASSWORD}).status_code, 200)
            self.assertEqual(self.client.post(reverse('password_change'), {'old_password':PASSWORD,'new_password1':'x','new_password2':'x'}).status_code, 200)
            self.client.post(reverse('logout'))

    def test_local_admin_login_is_also_limited(self):
        from django.contrib.auth import authenticate
        user = get_user_model().objects.create_user(username='isolated-admin', password=PASSWORD, is_staff=True)
        from django.test import RequestFactory
        request = RequestFactory().post('/admin/login/')
        for _ in range(5):
            self.assertIsNone(authenticate(request, username=user.username, password='incorrect'))
        self.assertIsNone(authenticate(request, username=user.username, password=PASSWORD))

    def test_admin_password_widget_never_renders_hash(self):
        from usuarios.admin import ProtectedUserChangeForm
        user = self.identities[0].user
        form = ProtectedUserChangeForm(instance=user)
        self.assertNotIn(user.password, str(form['password']))
        self.assertIn('Senha protegida.', str(form['password']))

    def test_native_password_hash_salt_is_used(self):
        with override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.PBKDF2PasswordHasher']):
            user = get_user_model()()
            user.set_password(NEW_PASSWORD)
            self.assertEqual(identify_hasher(user.password).algorithm, 'pbkdf2_sha256')
            self.assertTrue(check_password(NEW_PASSWORD, user.password))

    def test_cache_control_for_authenticated_local_pages(self):
        self.enter()
        self.assertIn('private', self.client.get(reverse('dashboard_medico')).headers['Cache-Control'])
        self.assertIn('no-store', self.client.get(reverse('dashboard_medico')).headers['Cache-Control'])


@override_settings(PASSWORD_HASHERS=TEST_HASHERS)
class ConcurrentThrottleTests(TransactionTestCase):
    def test_concurrent_reservations_do_not_exceed_identity_budget(self):
        from threading import Barrier
        barrier = Barrier(8)
        def attempt(index):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return reserve('concurrency-test', f'192.0.2.{index}') is not None
            except OperationalError:
                return False  # As in the view, storage contention fails closed.
            finally:
                close_old_connections()
        with ThreadPoolExecutor(max_workers=8) as executor:
            allowed = sum(executor.map(attempt, range(8)))
        self.assertLessEqual(allowed, 5)
        self.assertGreaterEqual(allowed, 1)
