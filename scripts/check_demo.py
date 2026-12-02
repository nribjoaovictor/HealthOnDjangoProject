"""Integration checks against the real read-only artifact, without Django's test DB."""
import hashlib
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ['HEALTHON_READ_ONLY'] = '1'
os.environ['ALLOWED_HOSTS'] = 'testserver'
import secrets
os.environ.setdefault('SECRET_KEY', secrets.token_urlsafe(64))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'healthon.settings')
import django
from django.conf import settings
DEMO_DB = Path(os.environ.get('HEALTHON_TEST_DEMO_DB', ROOT / 'demo/demo.sqlite3')).resolve()
settings.DATABASES['default']['NAME'] = DEMO_DB.as_uri() + '?mode=ro&immutable=1'
django.setup()
import logging
logging.getLogger('healthon.authentication').setLevel(logging.WARNING)
logging.getLogger('healthon.audit').setLevel(logging.WARNING)
from django.db import connection, OperationalError
from django.test import Client
from django.urls import reverse
from usuarios.test_support import accept_terms
from usuarios import urls
from usuarios.models import PrescricaoMedica, UsuarioFake, Medicamento, Venda
from usuarios.demo_seed import MARKER


class ReadOnlyIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.client = Client()
        self.before = hashlib.sha256(DEMO_DB.read_bytes()).digest()

    def tearDown(self):
        self.assertEqual(self.before, hashlib.sha256(DEMO_DB.read_bytes()).digest())

    def login(self, profile, document):
        response = self.client.post(reverse('login'), {'perfil': profile, 'documento': document, 'senha': 'demo123'}, secure=True)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.cookies[settings.SESSION_COOKIE_NAME]['secure'])
        accept_terms(self.client, secure=True)
        return response

    def test_login_dashboards_reads_and_logout_all_profiles(self):
        for profile, document, views in [
            ('medico', '22222222222', ['dashboard_medico', 'paciente_list', 'prescricao_list', 'medicamento_list', 'medico_list']),
            ('paciente', '11111111111', ['dashboard_paciente', 'prescricao_list']),
            ('farmacia', '33333333333', ['dashboard_farmacia', 'farmaceutico_list', 'farmacia_list', 'prescricao_list', 'medicamento_list']),
        ]:
            with self.subTest(profile=profile):
                self.login(profile, document)
                for name in views:
                    response = self.client.get(reverse(name), secure=True)
                    self.assertEqual(response.status_code, 200, name)
                    self.assertIn('no-store', response.headers['Cache-Control'])
                    if name == 'dashboard_paciente':
                        html = response.content.decode()
                        self.assertIn('<div>Medicamento Fictício</div>', html)
                        self.assertIn('<div>10 mg</div>', html)
                own = PrescricaoMedica.objects.get(codigo_identificacao='DEMO-1')
                if profile == 'farmacia':
                    self.assertEqual(self.client.get(reverse('prescricao_detail', args=[own.pk]), secure=True).status_code, 404)
                    self.assertEqual(self.client.post(reverse('qr_lookup'), {'codigo':own.qr_token.hex}, secure=True).status_code, 200)
                self.assertEqual(self.client.get(reverse('prescricao_detail', args=[own.pk]), secure=True).status_code, 200)
                self.client.post(reverse('logout'), secure=True)
                self.assertEqual(self.client.get(reverse(views[0]), secure=True).status_code, 302)

    def test_rich_demo_dataset_and_six_original_credentials(self):
        self.assertEqual(UsuarioFake.objects.count(), 6)
        self.assertGreaterEqual(Medicamento.objects.count(), 10)
        seeded = PrescricaoMedica.objects.filter(orientacoes=MARKER)
        self.assertEqual(seeded.count(), 12)
        self.assertEqual(set(seeded.values_list('status', flat=True)), {'ativa', 'vencida', 'dispensada', 'cancelada'})
        self.assertFalse(PrescricaoMedica.objects.filter(itens__isnull=True).exists())
        self.assertEqual(Venda.objects.filter(observacoes=MARKER).count(), 3)
        for profile, document in [('medico', '22222222222'), ('medico', '55555555555'),
                                  ('paciente', '11111111111'), ('paciente', '44444444444'),
                                  ('farmacia', '33333333333'), ('farmacia', '66666666666')]:
            self.login(profile, document)
            for prescription in seeded.select_related('medico', 'paciente'):
                own = (profile == 'farmacia' and prescription.vendas.filter(farmacia__cnpj=document).exists()) or (profile == 'medico' and prescription.medico.cpf == document) or (profile == 'paciente' and prescription.paciente.cpf == document)
                response = self.client.get(reverse('prescricao_detail', args=[prescription.pk]), secure=True)
                self.assertEqual(response.status_code, 200 if own else 404)
                if own:
                    for item in prescription.itens.select_related('medicamento'):
                        self.assertIn(item.medicamento.nome, response.content.decode())
                        self.assertIn(item.medicamento.dosagem, response.content.decode())
            if profile in {'paciente', 'farmacia'}:
                response = self.client.get(reverse('dashboard_' + profile), secure=True)
                self.assertIn('Cancelada' if profile == 'paciente' else 'Validar Prescrição', response.content.decode())
                self.assertIn('Dispensada', response.content.decode())
                self.assertNotIn('Nenhum medicamento informado', response.content.decode())

    def test_native_passwords_minimal_cookie_and_no_hash_upgrade(self):
        from django.contrib.auth import get_user_model
        from django.core.exceptions import FieldDoesNotExist
        from django.test import override_settings
        from django.test.utils import CaptureQueriesContext
        from usuarios.models import Pessoa, Farmacia
        for model in [Pessoa, Farmacia, UsuarioFake]:
            with self.assertRaises(FieldDoesNotExist): model._meta.get_field('senha')
        identity = UsuarioFake.objects.select_related('user').get(documento='22222222222')
        stored = identity.user.password
        # Deliberately prefer another native algorithm: authentication must not upgrade on read.
        with override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher', 'django.contrib.auth.hashers.PBKDF2PasswordHasher']):
            with CaptureQueriesContext(connection) as captured:
                self.login('medico', '22222222222')
                self.client.get(reverse('dashboard_medico'), secure=True)
                self.client.post(reverse('logout'), secure=True)
            self.assertFalse(any(q['sql'].lstrip().upper().startswith(('INSERT','UPDATE','DELETE','REPLACE')) for q in captured))
        identity.user.refresh_from_db()
        self.assertEqual(identity.user.password, stored)
        self.login('paciente', '11111111111')
        session = dict(self.client.session)
        self.assertEqual(set(session), {'_auth_user_id','_auth_user_backend','_auth_user_hash','perfil','consent'})
        for field in ['documento','usuario_nome','usuario_logado']:
            self.assertNotIn(field, session)
        self.assertEqual(self.client.post(reverse('password_change'), secure=True).status_code, 403)

    def test_demo_logout_methods_csrf_and_documented_replay_limit(self):
        for profile, document in [('medico','22222222222'), ('paciente','11111111111'), ('farmacia','33333333333')]:
            with self.subTest(profile=profile):
                self.login(profile, document)
                self.assertEqual(self.client.get(reverse('logout'), secure=True).status_code, 405)
                copied = self.client.cookies[settings.SESSION_COOKIE_NAME].value
                secured = Client(enforce_csrf_checks=True)
                secured.cookies = self.client.cookies
                self.assertEqual(secured.post(reverse('logout'), secure=True).status_code, 403)
                token = secured.get(reverse('dashboard_' + profile), secure=True).cookies['csrftoken'].value
                self.assertEqual(secured.post(reverse('logout'), {'csrfmiddlewaretoken':token}, secure=True, HTTP_ORIGIN='https://testserver').status_code, 302)
                replay = Client()
                replay.cookies[settings.SESSION_COOKIE_NAME] = copied
                # Architectural limitation: a cookie copied before logout still works in demo.
                self.assertEqual(replay.get(reverse('dashboard_' + profile), secure=True).status_code, 200)

    def test_demo_cookie_expiration(self):
        import time
        from unittest.mock import patch
        self.login('paciente', '11111111111')
        future = time.time() + 3700
        with patch('django.core.signing.time.time', return_value=future):
            self.assertEqual(self.client.get(reverse('dashboard_paciente'), secure=True).status_code, 302)

    def test_structured_audit_and_masked_documents_in_read_only_demo(self):
        import json
        with self.assertLogs('healthon.audit', level='INFO') as captured:
            self.login('farmacia', '33333333333')
            response = self.client.get(reverse('dashboard_farmacia'), secure=True)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn('11111111111', response.content.decode())
            self.assertIn('***.***.***-11', response.content.decode())
            self.assertEqual(self.client.post(reverse('medicamento_create'), secure=True).status_code, 403)
            self.client.post(reverse('logout'), secure=True)
        events = [json.loads(record.getMessage()) for record in captured.records]
        self.assertTrue({'login','logout','access'}.issubset({e['operation'] for e in events}))
        for event in events:
            self.assertEqual(set(event), {'timestamp','user_id','profile','operation','result','resource','object_id'})

    def test_demonstrative_gov_labels_and_unchanged_accounts(self):
        self.login('medico', '22222222222')
        page = self.client.get(reverse('paciente_list'), secure=True)
        self.assertIn('Gov.br (demonstrativo)', page.content.decode())
        self.assertEqual(UsuarioFake.objects.count(), 6)
        self.assertNotIn('11111111111', page.content.decode())

    def test_consent_post_and_profile_for_all_profiles_without_sqlite_writes(self):
        from django.test.utils import CaptureQueriesContext
        for profile, document in [('medico','22222222222'), ('paciente','11111111111'), ('farmacia','33333333333')]:
            with self.subTest(profile=profile):
                with CaptureQueriesContext(connection) as queries:
                    self.assertEqual(self.client.post(reverse('login'), {'perfil':profile,'documento':document,'senha':'demo123'}, secure=True).status_code,302)
                    self.assertNotIn('consent',self.client.session)
                    self.assertEqual(self.client.get(reverse('dashboard_' + profile),secure=True).url,reverse('consent_terms'))
                    self.assertEqual(self.client.get(reverse('consent_terms'),secure=True).status_code,200)
                    self.assertEqual(self.client.post(reverse('consent_accept'),{'agree':'false','version':settings.CONSENT_VERSION},secure=True).status_code,400)
                    accept_terms(self.client,secure=True)
                    page=self.client.get(reverse('my_profile'),secure=True)
                    self.assertEqual(page.status_code,200)
                    self.assertIn('Aceito',page.content.decode())
                    self.assertEqual(self.client.session['consent']['profile'],profile)
                    self.assertEqual(self.client.get(reverse('consent_accept'),secure=True).status_code,403)
                    self.assertEqual(self.client.post(reverse('paciente_create'),secure=True).status_code,403)
                    self.client.post(reverse('logout'),secure=True)
                self.assertFalse(any(q['sql'].lstrip().upper().startswith(('INSERT','UPDATE','DELETE','REPLACE','CREATE','ALTER')) for q in queries))

    def test_demo_consent_csrf_version_and_new_login(self):
        from django.test import override_settings
        self.client.post(reverse('login'),{'perfil':'medico','documento':'22222222222','senha':'demo123'},secure=True)
        secured=Client(enforce_csrf_checks=True)
        secured.cookies=self.client.cookies
        self.assertEqual(secured.post(reverse('consent_accept'),{'agree':'on','version':settings.CONSENT_VERSION},secure=True).status_code,403)
        token=secured.get(reverse('consent_terms'),secure=True).cookies['csrftoken'].value
        self.assertEqual(secured.post(reverse('consent_accept'),{'agree':'on','version':settings.CONSENT_VERSION,'csrfmiddlewaretoken':token},secure=True,HTTP_ORIGIN='https://testserver').status_code,302)
        self.client.cookies=secured.cookies
        with override_settings(CONSENT_VERSION='1.2'):
            self.assertEqual(self.client.get(reverse('my_profile'),secure=True).url,reverse('consent_terms'))
            accept_terms(self.client,secure=True)
            self.assertEqual(self.client.session['consent']['version'],'1.2')
        self.client.post(reverse('logout'),secure=True)
        self.client.post(reverse('login'),{'perfil':'medico','documento':'22222222222','senha':'demo123'},secure=True)
        self.assertNotIn('consent',self.client.session)

    def test_all_mutation_urls_blocked_for_every_profile(self):
        for profile, document in [('medico', '22222222222'), ('paciente', '11111111111'), ('farmacia', '33333333333')]:
            self.login(profile, document)
            for route in urls.urlpatterns:
                if route.name.endswith(('_create', '_update', '_delete')) or route.name == 'dispensar_prescricao':
                    args = [1] if '<int:' in str(route.pattern) else []
                    for method in ('get', 'post', 'put', 'patch', 'delete', 'head'):
                        with self.subTest(profile=profile, route=route.name, method=method):
                            self.assertEqual(getattr(self.client, method)(reverse(route.name, args=args), secure=True).status_code, 403)
            self.assertEqual(self.client.post(reverse('prescricao_list'), secure=True).status_code, 403)
        self.assertEqual(self.client.get('/admin/', secure=True).status_code, 404)

    def test_profile_and_record_isolation_in_production(self):
        other = PrescricaoMedica.objects.get(codigo_identificacao='DEMO-2')
        for profile, document, forbidden_dashboard in [
            ('medico', '22222222222', 'dashboard_farmacia'),
            ('paciente', '11111111111', 'dashboard_medico'),
        ]:
            self.login(profile, document)
            self.assertEqual(self.client.get(reverse(forbidden_dashboard), secure=True).status_code, 403)
            self.assertEqual(self.client.get(reverse('prescricao_detail', args=[other.pk]), secure=True).status_code, 404)
            self.assertNotIn(b'DEMO-2', self.client.get(reverse('prescricao_list'), secure=True).content)
        self.login('farmacia', '33333333333')
        page = self.client.get(reverse('farmaceutico_list'), secure=True).content.decode()
        self.assertIn('Farmacêutico Fictício 1', page)
        self.assertNotIn('Farmacêutico Fictício 2', page)
        for path in ['/db.sqlite3', '/demo/demo.sqlite3', '/dados_iniciais.json', '/.env']:
            self.assertEqual(self.client.get(path, secure=True).status_code, 404)

    def test_qrcode_lookup_and_access_without_sqlite_writes(self):
        from django.test.utils import CaptureQueriesContext
        from usuarios import qr_rate
        qr_rate._windows.clear()
        self.login('farmacia','33333333333')
        recipe = PrescricaoMedica.objects.get(codigo_identificacao='DEMO-1')
        with CaptureQueriesContext(connection) as captured:
            response = self.client.post(reverse('qr_lookup'), {'codigo':recipe.qr_token.hex}, secure=True)
            self.assertEqual(response.status_code,200)
            self.assertIn('Prescrição válida',response.content.decode())
            self.assertEqual(self.client.get(reverse('prescricao_detail',args=[recipe.pk]),secure=True).status_code,200)
        self.assertFalse(any(q['sql'].lstrip().upper().startswith(('INSERT','UPDATE','DELETE','REPLACE','ALTER','CREATE')) for q in captured))
        self.assertEqual(self.client.post(reverse('dispensar_prescricao',args=[recipe.pk]),{'confirmar':'on'},secure=True).status_code,403)
        self.assertEqual(self.client.get(reverse('qr_image',args=[recipe.pk]),secure=True).status_code,403)

    def test_qrcode_image_real_decode_and_owner_isolation(self):
        import io
        import zxingcpp
        from PIL import Image
        self.login('paciente','11111111111')
        recipe = PrescricaoMedica.objects.get(codigo_identificacao='DEMO-1')
        response = self.client.get(reverse('qr_image',args=[recipe.pk]),secure=True)
        self.assertEqual(response.status_code,200)
        self.assertEqual(zxingcpp.read_barcode(Image.open(io.BytesIO(response.content))).text, recipe.qr_token.hex)
        other = PrescricaoMedica.objects.get(codigo_identificacao='DEMO-2')
        self.assertEqual(self.client.get(reverse('qr_image',args=[other.pk]),secure=True).status_code,404)

    def test_sqlite_itself_rejects_writes(self):
        with self.assertRaises(OperationalError):
            UsuarioFake.objects.filter(documento='22222222222').update(nome='must fail')
        self.assertIn('mode=ro', str(connection.settings_dict['NAME']))

    def test_invalid_login_csrf_https_and_tampered_cookie(self):
        self.assertEqual(self.client.get('/').status_code, 301)
        self.assertEqual(self.client.post('/', {'perfil': 'medico', 'documento': '22222222222', 'senha': 'wrong'}, secure=True).status_code, 200)
        csrf_client = Client(enforce_csrf_checks=True)
        self.assertEqual(csrf_client.post('/', {'perfil': 'medico'}, secure=True).status_code, 403)
        page = csrf_client.get('/', secure=True)
        token = page.cookies['csrftoken'].value
        self.assertEqual(csrf_client.post('/', {'perfil': 'medico', 'documento': '22222222222', 'senha': 'demo123', 'csrfmiddlewaretoken': token}, secure=True, HTTP_ORIGIN='https://testserver').status_code, 302)
        self.client.cookies[settings.SESSION_COOKIE_NAME] = 'tampered'
        self.assertEqual(self.client.get('/medico/', secure=True).status_code, 302)


if __name__ == '__main__':
    unittest.main(verbosity=2)
