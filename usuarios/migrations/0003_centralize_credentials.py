from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import migrations, models
import django.db.models.deletion


def centralize(apps, schema_editor):
    """The old login checked UsuarioFake.senha verbatim: it is authoritative."""
    alias = schema_editor.connection.alias
    Identity = apps.get_model('usuarios', 'UsuarioFake')
    User = apps.get_model('auth', 'User')
    Pharmacy = apps.get_model('usuarios', 'Farmacia')
    for identity in Identity.objects.using(alias).order_by('pk'):
        username = f'healthon-profile-{identity.pk}'
        while User.objects.using(alias).filter(username=username).exists():
            username += '-m'
        # Hash verbatim, even if a legacy literal resembles a hash: old login did not decode it.
        user = User.objects.using(alias).create(username=username, first_name=identity.nome,
                                              password=make_password(identity.senha))
        identity.user_id = user.pk
        if identity.perfil == 'farmacia':
            identity.farmacia_id = Pharmacy.objects.using(alias).filter(cnpj=identity.documento).values_list('pk', flat=True).first()
        elif identity.perfil in ('medico', 'paciente', 'farmaceutico'):
            Domain = apps.get_model('usuarios', {'medico':'Medico','paciente':'Paciente','farmaceutico':'Farmaceutico'}[identity.perfil])
            identity.pessoa_id = Domain.objects.using(alias).filter(cpf=identity.documento).values_list('pk', flat=True).first()
        identity.save(using=alias, update_fields=['user', 'pessoa', 'farmacia'])
    # Preserve supported domain accounts that have no legacy login record as well.
    for name, profile, field in [('Medico','medico','cpf'), ('Paciente','paciente','cpf'), ('Farmacia','farmacia','cnpj')]:
        Domain = apps.get_model('usuarios', name)
        for actor in Domain.objects.using(alias).all():
            link = 'farmacia_id' if profile == 'farmacia' else 'pessoa_id'
            if Identity.objects.using(alias).filter(**{link:actor.pk}).exists():
                continue
            if Identity.objects.using(alias).filter(documento=getattr(actor,field)).exists():
                raise RuntimeError('Conflito de identidade: revisar vínculos antes de migrar. Nenhum documento será exibido.')
            username = f'healthon-domain-{profile}-{actor.pk}'
            while User.objects.using(alias).filter(username=username).exists(): username += '-m'
            user = User.objects.using(alias).create(username=username, first_name=actor.nome, password=make_password(actor.senha))
            Identity.objects.using(alias).create(user=user, nome=actor.nome, documento=getattr(actor,field), perfil=profile,
                                                 gov_validado=actor.gov_validado, **{link: actor.pk})
    # Staff without legacy login never had a supported dashboard; do not create new demo accounts.
    # Existing auth_user rows are untouched. Old custom sessions are not recognized by native auth.


class Migration(migrations.Migration):
    dependencies = [('usuarios', '0002_paciente_cadastrado_por'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.AddField('usuariofake', 'user', models.OneToOneField(null=True, on_delete=django.db.models.deletion.PROTECT, related_name='healthon_profile', to=settings.AUTH_USER_MODEL)),
        migrations.AddField('usuariofake', 'pessoa', models.OneToOneField(null=True, blank=True, on_delete=django.db.models.deletion.SET_NULL, related_name='identidade', to='usuarios.pessoa')),
        migrations.AddField('usuariofake', 'farmacia', models.OneToOneField(null=True, blank=True, on_delete=django.db.models.deletion.SET_NULL, related_name='identidade', to='usuarios.farmacia')),
        # Intentionally irreversible: recovering plaintext passwords is not a supported rollback.
        migrations.RunPython(centralize),
        migrations.AlterField('usuariofake', 'user', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name='healthon_profile', to=settings.AUTH_USER_MODEL)),
        migrations.RemoveField('usuariofake', 'senha'),
        migrations.RemoveField('pessoa', 'senha'),
        migrations.RemoveField('farmacia', 'senha'),
        migrations.CreateModel(name='AuthAttemptBucket', fields=[
            ('key', models.CharField(max_length=64, primary_key=True, serialize=False)),
            ('attempts', models.PositiveIntegerField(default=0)),
            ('window_start', models.BigIntegerField()),
        ]),
    ]
