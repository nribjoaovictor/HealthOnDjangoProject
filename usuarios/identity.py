"""Provisioning only: interactive password validation belongs to the form layer."""
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.db import transaction
from django.views.decorators.debug import sensitive_variables
from .models import UsuarioFake


@transaction.atomic
@sensitive_variables('password')
def create_identity(actor, profile, password):
    user = get_user_model()(username=f'healthon-{uuid4().hex}', first_name=actor.nome)
    user.set_password(password)
    user.save()
    link = {'farmacia': actor} if profile == 'farmacia' else {'pessoa_id': actor.pk}
    return UsuarioFake.objects.create(user=user, nome=actor.nome, perfil=profile,
                                      documento=actor.cnpj if profile == 'farmacia' else actor.cpf,
                                      gov_validado=actor.gov_validado, **link)
