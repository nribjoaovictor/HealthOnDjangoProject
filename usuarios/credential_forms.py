from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.views.decorators.debug import sensitive_variables
from .models import UsuarioFake
from .identity import create_identity


class CredentialModelForm(forms.ModelForm):
    senha = forms.CharField(label='Nova senha', required=False, strip=False, widget=forms.PasswordInput(attrs={'class':'form-control', 'autocomplete':'new-password'}))
    confirmar_senha = forms.CharField(label='Confirmar nova senha', required=False, strip=False, widget=forms.PasswordInput(attrs={'class':'form-control', 'autocomplete':'new-password'}))
    senha_atual = forms.CharField(label='Senha atual', required=False, strip=False, widget=forms.PasswordInput(attrs={'class':'form-control', 'autocomplete':'current-password'}))

    def __init__(self, *args, actor_user=None, **kwargs):
        self.actor_user = actor_user
        super().__init__(*args, **kwargs)
        self.identity = None
        if self.instance.pk:
            lookup = {'farmacia_id':self.instance.pk} if self.profile == 'farmacia' else {'pessoa_id':self.instance.pk}
            self.identity = UsuarioFake.objects.select_related('user').filter(**lookup).first()
        self.own_credentials = bool(self.identity and actor_user and self.identity.user_id == actor_user.pk)
        if not self.instance.pk:
            self.fields.pop('senha_atual')
            self.fields['senha'].required = True
            self.fields['confirmar_senha'].required = True
        elif not self.own_credentials:
            for name in ('senha','confirmar_senha','senha_atual'):
                self.fields.pop(name, None)
            # A clinical role may edit clinical data, not somebody else's login identifier.
            for name in (self.document_field, 'login'):
                self.fields[name].disabled = True

    @sensitive_variables('password', 'current')
    def clean(self):
        data = super().clean()
        if self.instance.pk and not self.own_credentials:
            if any(self.data.get(k) for k in ('senha','confirmar_senha','senha_atual')):
                raise ValidationError('Você não tem autorização para alterar a senha deste usuário.')
            return data
        password = data.get('senha')
        confirmation = data.get('confirmar_senha')
        if password or confirmation:
            if password != confirmation:
                self.add_error('confirmar_senha', 'As senhas não coincidem.')
            if self.instance.pk:
                current = data.get('senha_atual', '')
                if not check_password(current, self.identity.user.password):
                    self.add_error('senha_atual', 'Informe corretamente sua senha atual para alterá-la.')
            user = self.identity.user if self.identity else get_user_model()(username=data.get('login',''), first_name=data.get('nome',''))
            try:
                validate_password(password or '', user=user)
            except ValidationError as exc:
                self.add_error('senha', exc)
        document = data.get(self.document_field)
        qs = UsuarioFake.objects.filter(documento=document)
        if self.identity:
            qs = qs.exclude(pk=self.identity.pk)
        if document and qs.exists():
            self.add_error(self.document_field, 'Este documento já está vinculado a uma identidade.')
        return data

    @transaction.atomic
    @sensitive_variables('password')
    def save(self, commit=True):
        if not commit:
            raise ValueError('Use save() para salvar domínio e identidade na mesma transação.')
        adding = self.instance.pk is None
        actor = super().save(commit=True)
        password = self.cleaned_data.get('senha')
        if adding:
            self.identity = create_identity(actor, self.profile, password)
        elif self.identity:
            self.identity.nome = actor.nome
            self.identity.documento = getattr(actor, self.document_field)
            self.identity.save(update_fields=['nome','documento'])
            user = self.identity.user
            user.first_name = actor.nome
            fields = ['first_name']
            if password and self.own_credentials:
                user.set_password(password)
                fields.append('password')
            user.save(update_fields=fields)
        return actor
