from datetime import timedelta
from unittest.mock import patch
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from .identity import create_identity
from .models import Medico, Paciente, Farmacia
from .test_support import accept_terms

PASSWORD = 'Academic!Consent2026'


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class ConsentProfileTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        doctor=Medico.objects.create(nome='Consent Doctor',cpf='22222222222',login='doctor',crm='DEMO',especialidade='clinico_geral')
        patient=Paciente.objects.create(nome='Consent Patient',cpf='11111111111',login='patient',cadastrado_por=doctor)
        pharmacy=Farmacia.objects.create(nome='Consent Pharmacy',cnpj='12345678000199',login='pharmacy')
        cls.identities=[create_identity(actor,profile,PASSWORD) for actor,profile in [(doctor,'medico'),(patient,'paciente'),(pharmacy,'farmacia')]]

    def login(self, index=0, client=None):
        client=client or self.client
        identity=self.identities[index]
        response=client.post(reverse('login'),{'perfil':identity.perfil,'documento':identity.documento,'senha':PASSWORD})
        self.assertEqual(response.status_code,302)
        return response

    def test_terms_presented_for_each_profile_before_dashboard(self):
        for i,identity in enumerate(self.identities):
            self.login(i)
            response=self.client.get(reverse('dashboard_'+identity.perfil),follow=True)
            self.assertContains(response,'Termo de Consentimento e Uso')
            self.assertContains(response,settings.CONSENT_VERSION)
            self.assertContains(response,'aria-modal="true"')
            self.assertContains(response,'id="consent-submit" type="submit" disabled')
            self.assertEqual(response.redirect_chain,[(reverse('consent_terms'),302)])
            self.assertNotIn('consent',self.client.session)
            self.client.post(reverse('logout'))

    def test_all_protected_views_and_writes_blocked_without_acceptance(self):
        self.login()
        for name in ['dashboard_medico','paciente_list','prescricao_list','medicamento_list','my_profile','password_change']:
            self.assertRedirects(self.client.get(reverse(name)),reverse('consent_terms'))
        self.assertRedirects(self.client.post(reverse('paciente_create'),{'nome':'not-created'}),reverse('consent_terms'))
        self.assertEqual(Paciente.objects.count(),1)

    def test_acceptance_has_only_authenticated_identifiers_and_server_timestamp(self):
        self.login(1)
        before=timezone.now()
        response=self.client.post(reverse('consent_accept'),{'agree':'on','version':settings.CONSENT_VERSION})
        self.assertRedirects(response,reverse('dashboard_paciente'))
        consent=self.client.session['consent']
        self.assertEqual(set(consent),{'user_id','profile','version','accepted','accepted_at'})
        self.assertEqual(consent['user_id'],self.identities[1].user_id)
        self.assertEqual(consent['profile'],'paciente')
        self.assertTrue(consent['accepted'])
        from datetime import datetime
        self.assertGreaterEqual(datetime.fromisoformat(consent['accepted_at']),before)
        self.assertNotIn('11111111111',str(consent))

    def test_invalid_checkbox_version_and_target_injection_are_rejected(self):
        self.login()
        for data in [{},{'agree':'false','version':settings.CONSENT_VERSION},{'agree':'on','version':'0.9'},
                     {'agree':'on','version':settings.CONSENT_VERSION,'user_id':self.identities[1].user_id}]:
            self.assertEqual(self.client.post(reverse('consent_accept'),data).status_code,400)
            self.assertNotIn('consent',self.client.session)
        self.assertEqual(self.client.get(reverse('consent_accept')).status_code,405)

    def test_acceptance_csrf_is_required(self):
        self.login()
        secured=Client(enforce_csrf_checks=True)
        secured.cookies=self.client.cookies
        self.assertEqual(secured.post(reverse('consent_accept'),{'agree':'on','version':settings.CONSENT_VERSION}).status_code,403)
        token=secured.get(reverse('consent_terms')).cookies['csrftoken'].value
        self.assertEqual(secured.post(reverse('consent_accept'),{'agree':'on','version':settings.CONSENT_VERSION,'csrfmiddlewaretoken':token}).status_code,302)

    def test_profile_card_and_term_review_for_all_profiles(self):
        for i,identity in enumerate(self.identities):
            self.login(i);accept_terms(self.client)
            page=self.client.get(reverse('my_profile'))
            self.assertContains(page,'Meu Perfil')
            self.assertContains(page,'Aceito')
            self.assertContains(page,'Visualizar termo')
            self.assertContains(page,'disabled aria-disabled="true"')
            self.assertContains(page,'sem assinatura digital certificada')
            self.assertContains(page,identity.nome)
            self.assertNotContains(page,identity.documento)
            self.assertNotContains(page,identity.user.password)
            original=dict(self.client.session['consent'])
            review=self.client.get(reverse('consent_terms'))
            self.assertContains(review,'Voltar ao Meu Perfil')
            self.assertEqual(self.client.session['consent'],original)
            self.client.post(reverse('logout'))

    def test_user_isolation_and_forged_session_state(self):
        self.login();accept_terms(self.client)
        first=dict(self.client.session['consent'])
        self.client.post(reverse('logout'))
        self.login(1)
        self.assertNotIn('consent',self.client.session)
        session=self.client.session;session['consent']=first;session.save()
        self.assertRedirects(self.client.get(reverse('my_profile')),reverse('consent_terms'))
        accept_terms(self.client)
        self.assertEqual(self.client.session['consent']['user_id'],self.identities[1].user_id)
        self.assertEqual(self.client.get(reverse('dashboard_medico')).status_code,403)

    def test_logout_and_reauthentication_require_new_acceptance(self):
        self.login();accept_terms(self.client)
        self.client.post(reverse('logout'))
        self.login()
        self.assertNotIn('consent',self.client.session)
        accept_terms(self.client)
        self.login()  # Reauthenticating the same identity also starts fresh consent.
        self.assertNotIn('consent',self.client.session)

    def test_expired_session_does_not_preserve_acceptance(self):
        self.login();accept_terms(self.client)
        Session.objects.filter(session_key=self.client.session.session_key).update(expire_date=timezone.now()-timedelta(seconds=1))
        self.assertRedirects(self.client.get(reverse('my_profile')),reverse('login'))
        self.login()
        self.assertNotIn('consent',self.client.session)

    def test_version_and_profile_changes_require_new_acceptance(self):
        self.login();accept_terms(self.client)
        with override_settings(CONSENT_VERSION='1.2'):
            self.assertRedirects(self.client.get(reverse('my_profile')),reverse('consent_terms'))
            self.assertEqual(self.client.post(reverse('consent_accept'),{'agree':'on','version':'0.9'}).status_code,400)
            accept_terms(self.client)
            self.assertEqual(self.client.session['consent']['version'],'1.2')
        accept_terms(self.client)
        session=self.client.session;session['consent']['profile']='paciente';session.modified=True;session.save()
        self.assertRedirects(self.client.get(reverse('my_profile')),reverse('consent_terms'))

    def test_malformed_or_future_acceptance_cannot_unlock_views(self):
        self.login()
        for value in ['invalid', {'user_id':True,'profile':'medico','version':settings.CONSENT_VERSION,'accepted':True,'accepted_at':timezone.now().isoformat()},
                      {'user_id':self.identities[0].user_id,'profile':'medico','version':settings.CONSENT_VERSION,'accepted':True,'accepted_at':(timezone.now()+timedelta(days=1)).isoformat()}]:
            session=self.client.session;session['consent']=value;session.save()
            self.assertRedirects(self.client.get(reverse('my_profile')),reverse('consent_terms'))

    def test_profile_ignores_identifiers_from_query_string(self):
        self.login(1);accept_terms(self.client)
        response=self.client.get(reverse('my_profile') + '?user_id=' + str(self.identities[0].user_id))
        self.assertContains(response,'Consent Patient')
        self.assertNotContains(response,'Consent Doctor')
        self.assertEqual(response.context['request'].actor.pk,self.identities[1].pessoa_id)

    def test_acceptance_date_is_shown_in_sao_paulo_time(self):
        from datetime import datetime
        self.login();accept_terms(self.client)
        accepted=datetime.fromisoformat(self.client.session['consent']['accepted_at'])
        with timezone.override('America/Sao_Paulo'):
            page=self.client.get(reverse('my_profile'))
            self.assertContains(page,timezone.localtime(accepted).strftime('%d/%m/%Y %H:%M'))

    def test_per_profile_responsibilities_and_no_iframe(self):
        for i,expected in enumerate(['emissão de prescrições','utilizar de forma responsável','validação e dispensação']):
            self.login(i)
            page=self.client.get(reverse('consent_terms'))
            self.assertContains(page,expected)
            self.assertNotContains(page,'<iframe')
            self.assertNotContains(page,'localStorage')
            self.client.post(reverse('logout'))
