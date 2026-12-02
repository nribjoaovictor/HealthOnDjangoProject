import io
import threading
import uuid
from datetime import timedelta
from unittest.mock import patch
from django.core.exceptions import ValidationError
from django.db import close_old_connections, OperationalError, IntegrityError
from django.test import TestCase, TransactionTestCase, Client, override_settings
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.urls import reverse
from django.utils import timezone
from .models import Medico, Paciente, Farmacia, Medicamento, PrescricaoMedica, ItemPrescricao, Venda, ItemVenda
from .identity import create_identity
from .test_support import accept_terms
from .dispensing import dispense
from .forms import PrescricaoMedicaForm
from . import qr_rate


def fixtures():
    doctors = [Medico.objects.create(nome=f'Médico Fictício QR {i}',cpf=f'qr-m{i}',login=f'qr-m{i}',crm=f'QR-{i}',especialidade='clinico_geral') for i in range(2)]
    patients = [Paciente.objects.create(nome=f'Paciente Fictício QR {i}',cpf=f'qr-p{i}',login=f'qr-p{i}',cadastrado_por=doctors[i]) for i in range(2)]
    pharmacies = [Farmacia.objects.create(nome=f'Farmácia Fictícia QR {i}',cnpj=f'qr-f{i}',login=f'qr-f{i}') for i in range(2)]
    for role, actors in [('medico',doctors),('paciente',patients),('farmacia',pharmacies)]:
        for actor in actors:
            create_identity(actor,role,'Academic!QR2026')
    medicine = Medicamento.objects.create(nome='Medicamento Fictício QR',dosagem='10 mg',tarja='sem_tarja')
    recipes=[]
    for i in range(2):
        prescription=PrescricaoMedica.objects.create(codigo_identificacao=f'QR-ACADEMIC-{i}',medico=doctors[i],paciente=patients[i],data_emissao=timezone.localdate()-timedelta(days=1),data_validade=timezone.localdate()+timedelta(days=30))
        ItemPrescricao.objects.create(prescricao=prescription,medicamento=medicine,quantidade=2,instrucoes_uso='Uso exclusivamente fictício.')
        recipes.append(prescription)
    return doctors,patients,pharmacies,recipes


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class QRTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.doctors,cls.patients,cls.pharmacies,cls.recipes=fixtures()

    def enter(self,role='farmacia',document='qr-f0'):
        client=Client()
        self.assertEqual(client.post(reverse('login'),{'perfil':role,'documento':document,'senha':'Academic!QR2026'}).status_code,302)
        accept_terms(client)
        return client

    def lookup(self,client,recipe=None):
        return client.post(reverse('qr_lookup'),{'codigo':(recipe or self.recipes[0]).qr_token.hex})

    def test_qr_png_decoded_by_independent_decoder(self):
        from PIL import Image
        import zxingcpp
        client=self.enter('paciente','qr-p0')
        response=client.get(reverse('qr_image',args=[self.recipes[0].pk]))
        self.assertEqual(response.status_code,200)
        result=zxingcpp.read_barcode(Image.open(io.BytesIO(response.content)))
        self.assertEqual(result.text,self.recipes[0].qr_token.hex)
        self.assertNotIn(self.patients[0].cpf,result.text)
        self.assertNotIn(self.recipes[0].codigo_identificacao,result.text)
        self.assertIn('no-store',response['Cache-Control'])

    def test_qr_ownership_and_roles(self):
        for role,document in [('paciente','qr-p0'),('medico','qr-m0')]:
            client=self.enter(role,document)
            for name in ['qr_image','qr_data']:
                self.assertEqual(client.get(reverse(name,args=[self.recipes[0].pk])).status_code,200)
                self.assertEqual(client.get(reverse(name,args=[self.recipes[1].pk])).status_code,404)
        client=self.enter()
        self.assertEqual(client.get(reverse('qr_image',args=[self.recipes[0].pk])).status_code,403)

    def test_auth_and_consent_required_for_lookup(self):
        self.assertEqual(self.lookup(Client()).status_code,302)
        client=Client();client.post(reverse('login'),{'perfil':'farmacia','documento':'qr-f0','senha':'Academic!QR2026'})
        self.assertRedirects(self.lookup(client),reverse('consent_terms'),fetch_redirect_response=False)
        self.assertEqual(self.lookup(self.enter('paciente','qr-p0')).status_code,403)

    def test_pharmacy_cannot_enumerate_ids_or_global_list(self):
        client=self.enter()
        self.assertFalse(client.get(reverse('prescricao_list')).context['prescricoes'])
        self.assertEqual(client.get(reverse('prescricao_detail',args=[self.recipes[0].pk])).status_code,404)
        self.assertEqual(self.lookup(client).status_code,200)
        self.assertEqual(client.get(reverse('prescricao_detail',args=[self.recipes[0].pk])).status_code,200)
        self.assertEqual(client.get(reverse('prescricao_detail',args=[self.recipes[1].pk])).status_code,404)
        self.assertEqual(Venda.objects.count(),0)

    def test_invalid_and_tampered_codes(self):
        client=self.enter()
        for code in ['1',self.recipes[0].codigo_identificacao,'<script>',uuid.uuid4().hex,self.recipes[0].qr_token.hex+'x']:
            self.assertEqual(client.post(reverse('qr_lookup'),{'codigo':code}).status_code,404)
        self.assertEqual(client.get(reverse('qr_lookup')).status_code,405)

    def test_grant_expires_and_is_bound_to_identity(self):
        client=self.enter();self.lookup(client)
        session=client.session;grant=session['prescription_access'];grant['until']=int(timezone.now().timestamp())-1;session['prescription_access']=grant;session.save()
        self.assertEqual(client.get(reverse('prescricao_detail',args=[self.recipes[0].pk])).status_code,404)
        self.lookup(client);other=self.enter('farmacia','qr-f1')
        session=other.session;session['prescription_access']=client.session['prescription_access'];session.save()
        self.assertEqual(other.get(reverse('prescricao_detail',args=[self.recipes[0].pk])).status_code,404)

    def test_rate_limit_and_logs_never_contain_tokens(self):
        client=self.enter()
        with self.assertLogs('healthon.audit',level='INFO') as logs, self.captureOnCommitCallbacks(execute=True):
            for _ in range(20):self.assertEqual(client.post(reverse('qr_lookup'),{'codigo':'invalid'}).status_code,404)
            self.assertEqual(self.lookup(client).status_code,429)
        self.assertNotIn(self.recipes[0].qr_token.hex,' '.join(logs.output))

    def test_valid_sale_explicit_confirmation_and_history_isolation(self):
        client=self.enter();self.lookup(client);url=reverse('dispensar_prescricao',args=[self.recipes[0].pk])
        self.assertEqual(client.get(url).status_code,200);self.assertFalse(Venda.objects.exists())
        self.assertEqual(client.post(url).status_code,400)
        response=client.post(url,{'confirmar':'on'});self.assertEqual(response.status_code,302)
        sale=Venda.objects.get();self.assertEqual(sale.farmacia,self.pharmacies[0]);self.assertEqual(sale.paciente,self.patients[0])
        self.assertIsNone(sale.valor_total);self.assertIsNone(sale.itens.get().preco_unitario)
        self.assertEqual(sale.itens.get().quantidade,2);self.assertEqual(sale.prescricao_id,self.recipes[0].pk)
        self.assertEqual(client.post(url,{'confirmar':'on'}).status_code,409);self.assertEqual(Venda.objects.count(),1)
        self.assertEqual(self.enter('farmacia','qr-f1').get(reverse('dispense_receipt',args=[sale.pk])).status_code,404)

    def test_closed_or_expired_prescriptions_never_dispense(self):
        for status in ['vencida','cancelada','dispensada']:
            PrescricaoMedica.objects.filter(pk=self.recipes[0].pk).update(status=status)
            with self.assertRaises(ValidationError):dispense(self.recipes[0].pk,self.pharmacies[0])
        PrescricaoMedica.objects.filter(pk=self.recipes[0].pk).update(status='ativa',data_validade=timezone.localdate()-timedelta(days=1))
        with self.assertRaises(ValidationError):dispense(self.recipes[0].pk,self.pharmacies[0])
        self.assertFalse(Venda.objects.exists());self.recipes[0].refresh_from_db();self.assertEqual(self.recipes[0].status,'ativa')

    def test_missing_invalid_items_and_future_emission(self):
        ItemPrescricao.objects.filter(prescricao=self.recipes[0]).update(quantidade=0)
        with self.assertRaises(ValidationError):dispense(self.recipes[0].pk,self.pharmacies[0])
        ItemPrescricao.objects.filter(prescricao=self.recipes[0]).delete()
        with self.assertRaises(ValidationError):dispense(self.recipes[0].pk,self.pharmacies[0])
        PrescricaoMedica.objects.filter(pk=self.recipes[1].pk).update(data_emissao=timezone.localdate()+timedelta(days=1))
        with self.assertRaises(ValidationError):dispense(self.recipes[1].pk,self.pharmacies[0])

    def test_initial_read_contention_is_a_friendly_conflict(self):
        client=self.enter();self.lookup(client)
        with patch('usuarios.qr_views.get_object_or_404',side_effect=OperationalError('locked')):
            response=client.post(reverse('dispensar_prescricao',args=[self.recipes[0].pk]),{'confirmar':'on'})
        self.assertContains(response,'Outra operação está em andamento',status_code=409)
        self.assertFalse(Venda.objects.exists())

    def test_transaction_rolls_back_when_sale_item_creation_fails(self):
        with patch.object(ItemVenda.objects,'bulk_create',side_effect=RuntimeError('test failure')):
            with self.assertRaises(RuntimeError):dispense(self.recipes[0].pk,self.pharmacies[0])
        self.recipes[0].refresh_from_db();self.assertEqual(self.recipes[0].status,'ativa');self.assertFalse(Venda.objects.exists())

    def test_status_and_clinical_edits_rejected_after_dispense(self):
        dispense(self.recipes[0].pk,self.pharmacies[0])
        client=self.enter('medico','qr-m0')
        for name,args in [('prescricao_update',[self.recipes[0].pk]),('item_prescricao_create',[self.recipes[0].pk]),('item_prescricao_delete',[self.recipes[0].itens.get().pk])]:
            self.assertEqual(client.post(reverse(name,args=args),{}).status_code,403)
        self.recipes[0].refresh_from_db();self.recipes[0].status='ativa'
        with self.assertRaises(ValidationError):self.recipes[0].save()

    def test_no_clinical_item_or_medicine_changes_after_sale(self):
        dispense(self.recipes[0].pk,self.pharmacies[0])
        item=self.recipes[0].itens.get()
        item.quantidade=3
        with self.assertRaises(ValidationError):item.save()
        item.prescricao=self.recipes[1]
        with self.assertRaises(ValidationError):item.save()
        with self.assertRaises(ValidationError):
            ItemPrescricao.objects.create(prescricao=self.recipes[0],medicamento=item.medicamento,quantidade=1,instrucoes_uso='forged')
        medicine=item.medicamento;medicine.dosagem='999 mg'
        with self.assertRaises(ValidationError):medicine.save()
        with self.assertRaises(IntegrityError):
            from django.db import transaction
            with transaction.atomic():Venda.objects.create(farmacia=self.pharmacies[1],paciente=self.patients[0],prescricao=self.recipes[0])

    def test_invalid_dates_and_status_forms(self):
        recipe=self.recipes[0]
        form=PrescricaoMedicaForm({'codigo_identificacao':recipe.codigo_identificacao,'paciente':recipe.paciente_id,'medico':recipe.medico_id,'data_validade':'2000-01-01','status':'dispensada'},instance=recipe)
        self.assertFalse(form.is_valid());self.assertIn('data_validade',form.errors);self.assertIn('status',form.errors)

    def test_csrf_on_lookup_and_dispensing(self):
        client=self.enter()
        # Recreate the client with enforcement while retaining its authenticated session.
        protected=Client(enforce_csrf_checks=True);protected.cookies=client.cookies
        self.assertEqual(self.lookup(protected).status_code,403)
        self.assertEqual(protected.post(reverse('dispensar_prescricao',args=[self.recipes[0].pk]),{'confirmar':'on'}).status_code,403)

    @override_settings(READ_ONLY_DEMO=True,SESSION_ENGINE='django.contrib.sessions.backends.signed_cookies',SECURE_SSL_REDIRECT=False)
    def test_readonly_lookup_no_database_writes_and_dispensing_denied(self):
        qr_rate._windows.clear();client=self.enter()
        with CaptureQueriesContext(connection) as captured:
            self.assertEqual(self.lookup(client).status_code,200)
        self.assertFalse(any(q['sql'].lstrip().upper().startswith(('INSERT','UPDATE','DELETE','REPLACE','CREATE','ALTER')) for q in captured))
        self.assertEqual(client.post(reverse('dispensar_prescricao',args=[self.recipes[0].pk]),{'confirmar':'on'}).status_code,403)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class QRConcurrencyTests(TransactionTestCase):
    def test_two_simultaneous_dispenses_create_exactly_one_sale(self):
        _,_,pharmacies,recipes=fixtures()
        barrier=threading.Barrier(2);results=[]
        def worker(pharmacy):
            close_old_connections()
            try:
                barrier.wait(timeout=10);dispense(recipes[0].pk,pharmacy);results.append('success')
            except (ValidationError,OperationalError,IntegrityError):results.append('blocked')
            finally:close_old_connections()
        threads=[threading.Thread(target=worker,args=(pharmacy,)) for pharmacy in pharmacies]
        for thread in threads:thread.start()
        for thread in threads:thread.join(timeout=20);self.assertFalse(thread.is_alive())
        self.assertCountEqual(results,['success','blocked']);self.assertEqual(Venda.objects.count(),1);self.assertEqual(ItemVenda.objects.count(),1)
        recipes[0].refresh_from_db();self.assertEqual(recipes[0].status,'dispensada')

    def test_concurrent_http_posts_cannot_duplicate_dispense(self):
        _,_,pharmacies,recipes=fixtures()
        clients=[]
        for i in range(2):
            client=Client()
            self.assertEqual(client.post(reverse('login'),{'perfil':'farmacia','documento':f'qr-f{i}','senha':'Academic!QR2026'}).status_code,302)
            accept_terms(client)
            self.assertEqual(client.post(reverse('qr_lookup'),{'codigo':recipes[0].qr_token.hex}).status_code,200)
            clients.append(client)
        barrier=threading.Barrier(2);results=[]
        def worker(client):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                results.append(client.post(reverse('dispensar_prescricao',args=[recipes[0].pk]),{'confirmar':'on'}).status_code)
            finally:close_old_connections()
        threads=[threading.Thread(target=worker,args=(client,)) for client in clients]
        for thread in threads:thread.start()
        for thread in threads:thread.join(timeout=20);self.assertFalse(thread.is_alive())
        self.assertCountEqual(results,[302,409]);self.assertEqual(Venda.objects.count(),1);self.assertEqual(ItemVenda.objects.count(),1)
