from usuarios.test_support import accept_terms
import json
import logging
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
from datetime import date
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase, RequestFactory, override_settings
from django.urls import reverse
from usuarios.identity import create_identity
from usuarios.models import Medico, Paciente, Farmacia, UsuarioFake, PrescricaoMedica, Medicamento, ItemPrescricao, Venda
from usuarios.forms import PacienteForm, MedicoForm, FarmaciaForm, FarmaceuticoForm
from usuarios.templatetags.privacy import mask_document

PASSWORD = 'Academic!Security2026'


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class AuthorizationInfrastructureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.doctors=[Medico.objects.create(nome=f'Doctor {i}',cpf=f'doctor-{i}',login=f'doctor-{i}',crm=f'crm-{i}',especialidade='clinico_geral') for i in range(2)]
        cls.patient=Paciente.objects.create(nome='Shared Patient',cpf='12345678901',login='patient',cadastrado_por=cls.doctors[0],gov_validado=True)
        cls.pharmacy=Farmacia.objects.create(nome='Pharmacy',cnpj='12345678000199',login='pharmacy')
        for actor,profile in [(cls.doctors[0],'medico'),(cls.doctors[1],'medico'),(cls.patient,'paciente'),(cls.pharmacy,'farmacia')]:
            create_identity(actor,profile,PASSWORD)
        cls.recipes=[PrescricaoMedica.objects.create(codigo_identificacao=f'shared-{i}',paciente=cls.patient,medico=doctor,data_validade=date(2099,1,1)) for i,doctor in enumerate(cls.doctors)]
        cls.medicine=Medicamento.objects.create(nome='Example',dosagem='10 mg',tarja='sem_tarja')
        cls.item=ItemPrescricao.objects.create(prescricao=cls.recipes[0],medicamento=cls.medicine,instrucoes_uso='Fictitious')
        cls.sale=Venda.objects.create(prescricao=cls.recipes[0],paciente=cls.patient,farmacia=cls.pharmacy)

    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.file=Path(self.folder.name)/'audit'/'events.jsonl'
        self.settings_override=override_settings(AUDIT_LOG_PATH=self.file)
        self.settings_override.enable();self.addCleanup(self.settings_override.disable)
        logging.getLogger('healthon.authentication').setLevel(logging.INFO)

    def enter(self, profile='medico', document=None):
        document=document or self.doctors[0].cpf
        response = self.client.post('/',{'perfil':profile,'documento':document,'senha':PASSWORD})
        if response.status_code == 302: accept_terms(self.client)
        return response

    def events(self):
        return [json.loads(line) for line in self.file.read_text().splitlines()] if self.file.exists() else []

    def test_shared_patient_cannot_cascade_other_doctor_history(self):
        self.enter()
        self.assertEqual(self.client.get(reverse('prescricao_detail',args=[self.recipes[1].pk])).status_code,404)
        response=self.client.post(reverse('paciente_delete',args=[self.patient.pk]),follow=True)
        self.assertContains(response,'Exclusão não permitida')
        self.assertEqual(PrescricaoMedica.objects.count(),2)
        self.assertTrue(Paciente.objects.filter(pk=self.patient.pk).exists())
        self.assertTrue(Venda.objects.filter(pk=self.sale.pk).exists())

    def test_orm_protects_history_and_prescription_items(self):
        with self.assertRaises(ProtectedError): self.patient.delete()
        with self.assertRaises(ProtectedError): self.recipes[0].delete()
        self.assertTrue(self.sale.prescricao_id)

    def test_direct_prescription_deletion_is_rejected_even_without_items(self):
        self.enter('medico',self.doctors[1].cpf)
        response=self.client.post(reverse('prescricao_delete',args=[self.recipes[1].pk]),follow=True)
        self.assertContains(response,'Exclusão não permitida')
        self.assertEqual(PrescricaoMedica.objects.count(),2)

    def test_idor_form_parent_ids_and_tampered_session_profile(self):
        self.enter()
        session=self.client.session;session['perfil']='farmacia';session.save()
        self.assertEqual(self.client.get(reverse('dashboard_farmacia')).status_code,403)
        self.assertEqual(self.client.get(reverse('item_prescricao_create',args=[self.recipes[1].pk])).status_code,404)
        response=self.client.post(reverse('prescricao_update',args=[self.recipes[0].pk]),{'codigo_identificacao':'forged','medico':self.doctors[1].pk,'paciente':self.patient.pk,'data_validade':'2099-01-01','status':'ativa'})
        self.assertEqual(response.status_code,403)  # Sale-linked history cannot be edited, even with forged parents.
        self.recipes[0].refresh_from_db()
        self.assertNotEqual(self.recipes[0].codigo_identificacao,'forged')
        self.enter('paciente',self.patient.cpf)
        self.assertEqual(self.client.post(reverse('paciente_delete',args=[self.patient.pk])).status_code,403)

    def test_gov_flag_absent_and_forged_posts_preserve_existing_values(self):
        for form in [PacienteForm, MedicoForm, FarmaciaForm, FarmaceuticoForm]:
            self.assertNotIn('gov_validado',form().fields)
        self.enter()
        self.assertEqual(self.client.post(reverse('paciente_update',args=[self.patient.pk]),{'nome':self.patient.nome,'cpf':self.patient.cpf,'login':self.patient.login,'gov_validado':''}).status_code,302)
        self.patient.refresh_from_db();self.assertTrue(self.patient.gov_validado)
        self.assertEqual(self.client.post(reverse('paciente_create'),{'nome':'New','cpf':'new-document','login':'new','senha':PASSWORD,'confirmar_senha':PASSWORD,'gov_validado':'on'}).status_code,302)
        self.assertFalse(Paciente.objects.get(cpf='new-document').gov_validado)

    def test_admin_validation_requires_superuser_and_preserves_credentials(self):
        from usuarios.admin import DemonstrativeValidationAdmin
        model_admin=DemonstrativeValidationAdmin(Paciente,admin.site)
        staff=get_user_model().objects.create_user(username='staff',password=PASSWORD,is_staff=True)
        request=RequestFactory().post('/admin/');request.user=staff
        self.assertIn('gov_validado',model_admin.get_readonly_fields(request))
        from django.core.exceptions import PermissionDenied
        with self.assertRaises(PermissionDenied):
            model_admin.clear_demonstrative_validation(request,Paciente.objects.all())
        identity=UsuarioFake.objects.select_related('user').get(pessoa_id=self.patient.pk)
        before=identity.user.password
        request.user=get_user_model().objects.create_user(username='root',password=PASSWORD,is_staff=True,is_superuser=True)
        model_admin.clear_demonstrative_validation(request,Paciente.objects.all())
        self.patient.refresh_from_db();identity.refresh_from_db();identity.user.refresh_from_db()
        self.assertFalse(self.patient.gov_validado)
        self.assertFalse(identity.gov_validado)
        self.assertEqual(identity.user.password,before)


    def test_authorized_admin_form_keeps_gov_read_only_without_exposing_password(self):
        root=get_user_model().objects.create_user(username='admin-form',password=PASSWORD,is_staff=True,is_superuser=True)
        self.client.force_login(root,backend='login.backends.LocalAdminBackend')
        response=self.client.get(reverse('admin:usuarios_paciente_change',args=[self.patient.pk]))
        self.assertEqual(response.status_code,200)
        self.assertNotIn('gov_validado',response.context['adminform'].form.fields)
        self.assertNotIn('senha',response.context['adminform'].form.fields)

    def test_admin_history_has_no_delete_permission(self):
        request=RequestFactory().get('/admin/');request.user=get_user_model()(is_staff=True,is_superuser=True)
        for model in [PrescricaoMedica,Venda]:
            self.assertFalse(admin.site._registry[model].has_delete_permission(request))

    def test_masking_and_demo_labels_preserve_layout(self):
        self.assertEqual(mask_document('123.456.789-01'),'***.***.***-01')
        self.assertEqual(mask_document('12.345.678/0001-99'),'**.***.***/****-99')
        self.enter()
        response=self.client.get(reverse('paciente_list'))
        self.assertNotContains(response,self.patient.cpf)
        self.assertContains(response,'Gov.br (demonstrativo)')
        self.enter('farmacia',self.pharmacy.cnpj)
        response=self.client.get(reverse('dashboard_farmacia'))
        self.assertContains(response,'***.***.***-01')
        self.assertEqual(len(response.context['prescricoes']),1)  # Own dispensing history only; global lookup was removed.

    def test_structured_login_logout_failure_and_block_audit_is_private(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.enter()
            self.client.post(reverse('logout'))
            for _ in range(6):self.client.post('/',{'perfil':'medico','documento':self.doctors[0].cpf,'senha':'wrong'})
        events=self.events()
        self.assertTrue(any(e['operation']=='login' and e['result']=='success' for e in events))
        self.assertTrue(any(e['operation']=='logout' for e in events))
        self.assertTrue(any(e['result']=='failure' for e in events))
        self.assertTrue(any(e['result']=='blocked' for e in events))
        self.assertEqual(self.file.stat().st_mode & 0o777,0o600)
        self.assertEqual(self.file.parent.stat().st_mode & 0o777,0o700)
        payload=self.file.read_text()
        for value in [PASSWORD,self.patient.cpf,self.pharmacy.cnpj,self.doctors[0].cpf,'wrong']:
            self.assertNotIn(value,payload)
        for e in events:self.assertEqual(set(e),{'timestamp','user_id','profile','operation','result','resource','object_id'})

    def test_audit_records_access_changes_deletion_and_password_change(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.enter()
            self.client.get(reverse('prescricao_detail',args=[self.recipes[1].pk]))
            response=self.client.post(reverse('medicamento_create'),{'nome':'Transient','dosagem':'20 mg','tarja':'sem_tarja','ativo':'on'})
            self.assertEqual(response.status_code,302)
            medicine=Medicamento.objects.get(nome='Transient')
            self.client.post(reverse('medicamento_update',args=[medicine.pk]),{'nome':'Updated','dosagem':'20 mg','tarja':'sem_tarja','ativo':'on'})
            self.client.post(reverse('medicamento_delete',args=[medicine.pk]))
            self.client.post(reverse('password_change'),{'old_password':PASSWORD,'new_password1':'Academic!Different2026','new_password2':'Academic!Different2026'})
        operations={e['operation'] for e in self.events()}
        self.assertTrue({'access','create','update','delete','password_change'}.issubset(operations))

    def test_rolled_back_write_has_no_success_event(self):
        self.enter()
        from healthon.audit import AuditMiddleware
        request=RequestFactory().post('/audit/');request.user=get_user_model().objects.get(healthon_profile__pessoa_id=self.doctors[0].pk)
        def view(req):
            with transaction.atomic():
                Medicamento.objects.create(nome='Rolled back',dosagem='1 mg',tarja='sem_tarja')
                transaction.set_rollback(True)
            from django.http import HttpResponse
            return HttpResponse('ok')
        request.resolver_match=None
        with self.captureOnCommitCallbacks(execute=True):AuditMiddleware(view)(request)
        self.assertFalse(any(e['operation']=='create' for e in self.events()))

    def test_read_only_audit_logs_json_without_creating_file(self):
        from healthon.audit import event
        request=RequestFactory().get('/');request.user=get_user_model().objects.get(healthon_profile__pessoa_id=self.doctors[0].pk)
        with override_settings(READ_ONLY_DEMO=True), self.assertLogs('healthon.audit',level='INFO') as captured, self.captureOnCommitCallbacks(execute=True):
            event('access','denied',request=request)
        self.assertFalse(self.file.exists())
        self.assertEqual(json.loads(captured.records[-1].getMessage())['profile'],'medico')


class ProductionConfigurationTests(TestCase):
    def check_env(self, **env):
        script="import os; os.environ.setdefault('DJANGO_SETTINGS_MODULE','healthon.settings'); from django.conf import settings; print(settings.DEBUG, settings.PRODUCTION, settings.SESSION_COOKIE_SECURE)"
        values=dict(os.environ,**env)
        for name in ['VERCEL','HEALTHON_READ_ONLY','HEALTHON_ENV','SECRET_KEY']:
            if name not in env:values.pop(name,None)
        return subprocess.run([sys.executable,'-c',script],capture_output=True,text=True,env=values,cwd=Path(__file__).resolve().parent.parent)

    def test_production_rejects_missing_and_predictable_keys(self):
        for key in ['', 'x'*64, 'django-insecure-'+'abc123'*10, 'local-development-only-'+'abcdefghijk'*6]:
            self.assertNotEqual(self.check_env(VERCEL='1',SECRET_KEY=key).returncode,0)

    def test_production_flags_and_separate_writable_production(self):
        for env in [{'VERCEL':'1'}, {'HEALTHON_ENV':'production'}]:
            result=self.check_env(**env,SECRET_KEY=secrets.token_urlsafe(64))
            self.assertEqual(result.returncode,0)
            self.assertEqual(result.stdout.strip(),'False True True')

    def test_ignore_patterns(self):
        for path in ['db.sqlite3-wal','old.db','database.bak','.private/audit/events.jsonl','.aws/credentials','.codex/private','.agents/private','migration-artifacts/old.json','.env.production']:
            self.assertEqual(subprocess.run(['git','check-ignore','-q',path]).returncode,0,path)
