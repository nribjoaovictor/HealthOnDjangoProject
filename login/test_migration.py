"""Exercise the actual historical migration without reversing it or touching local data."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
from django.test import SimpleTestCase


class CredentialMigrationTests(SimpleTestCase):
    def test_legacy_login_is_authoritative_and_ids_are_preserved(self):
        with tempfile.TemporaryDirectory(prefix='healthon-migration-test-') as folder:
            script = textwrap.dedent('''
                import os
                os.environ.setdefault('DJANGO_SETTINGS_MODULE','healthon.settings')
                from django.conf import settings
                settings.DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':os.environ['AUTH_TEST_COPY']}}
                import django
                django.setup()
                from django.core.management import call_command
                from django.db import connection
                from django.db.migrations.executor import MigrationExecutor
                from django.contrib.auth import get_user_model
                from django.contrib.auth.hashers import check_password, make_password
                call_command('migrate','auth',verbosity=0,interactive=False)
                call_command('migrate','usuarios','0002',verbosity=0,interactive=False)
                legacy = MigrationExecutor(connection).loader.project_state([('usuarios','0002_paciente_cadastrado_por')]).apps
                Doctor = legacy.get_model('usuarios','Medico')
                Identity = legacy.get_model('usuarios','UsuarioFake')
                actor = Doctor.objects.create(nome='Legacy',cpf='legacy-document',login='legacy',senha='different-domain-credential',crm='legacy',especialidade='clinico_geral')
                identity = Identity.objects.create(nome=actor.nome,documento=actor.cpf,perfil='medico',senha='effective-login-credential')
                orphan = Identity.objects.create(nome='Orphan',documento='orphan-document',perfil='paciente',senha='orphan-credential')
                native = get_user_model().objects.create_user(username=f'healthon-profile-{identity.pk}', password='native-existing-credential')
                native_hash = native.password
                call_command('migrate',verbosity=0,interactive=False)
                from usuarios.models import UsuarioFake, Medico, Pessoa
                migrated = UsuarioFake.objects.select_related('user').get(pk=identity.pk)
                assert migrated.pessoa_id == actor.pk, 'Stable actor link not preserved'
                assert Medico.objects.get(pk=actor.pk).cpf == actor.cpf
                assert check_password('effective-login-credential',migrated.user.password)
                assert not check_password('different-domain-credential',migrated.user.password)
                assert check_password('orphan-credential',UsuarioFake.objects.get(pk=orphan.pk).user.password)
                assert UsuarioFake.objects.get(pk=orphan.pk).pessoa_id is None
                native.refresh_from_db()
                assert native.password == native_hash
                assert get_user_model().objects.count()==3
                assert UsuarioFake.objects.count()==2
                for model in [Pessoa,UsuarioFake]:
                    assert 'senha' not in {f.name for f in model._meta.fields}
                print('Historical migration assertions passed')
            ''')
            env = dict(os.environ, AUTH_TEST_COPY=str(Path(folder)/'legacy.sqlite3'), PYTHONDONTWRITEBYTECODE='1')
            result = subprocess.run([sys.executable,'-c',script], cwd=Path(__file__).resolve().parent.parent,
                                    env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('Historical migration assertions passed', result.stdout)
