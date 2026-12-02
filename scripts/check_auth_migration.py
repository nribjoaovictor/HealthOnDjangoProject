"""Validate migration on a private temporary copy, never on the supplied source."""
import argparse
import hashlib
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def check(source):
    source = Path(source).resolve()
    before_hash = hashlib.sha256(source.read_bytes()).digest()
    with tempfile.TemporaryDirectory(prefix='healthon-auth-migration-') as folder:
        destination = Path(folder) / 'copy.sqlite3'
        original = sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)
        copied = sqlite3.connect(destination)
        original.backup(copied)
        copied.close()
        original.row_factory = sqlite3.Row
        snapshots = {}
        for (table,) in original.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'usuarios_%'"):
            rows = [dict(r) for r in original.execute('SELECT * FROM "' + table + '"')]
            snapshots[table] = [{k:v for k,v in r.items() if k != 'senha'} for r in rows]
        credentials = [dict(r) for r in original.execute('SELECT id, senha FROM usuarios_usuariofake')]
        original.close()
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'healthon.settings')
        import django
        from django.conf import settings
        settings.DATABASES['default'] = {'ENGINE':'django.db.backends.sqlite3', 'NAME': destination}
        django.setup()
        from django.core.management import call_command
        from django.db import connection, connections
        from django.contrib.auth.hashers import check_password
        from usuarios.models import UsuarioFake
        call_command('migrate', interactive=False, verbosity=0)
        for credential in credentials:
            identity = UsuarioFake.objects.select_related('user').get(pk=credential['id'])
            assert check_password(credential['senha'], identity.user.password), 'Credencial legada não preservada.'
        raw = sqlite3.connect(destination)
        with raw:
            cursor = raw.cursor()
            for table, rows in snapshots.items():
                for row in rows:
                    columns = list(row)
                    pk = 'id' if 'id' in row else 'pessoa_ptr_id'
                    cursor.execute('SELECT ' + ','.join('"'+c+'"' for c in columns) + ' FROM "'+table+'" WHERE "'+pk+'"=?', [row[pk]])
                    assert cursor.fetchone() == tuple(row[c] for c in columns), 'Registro anterior não preservado.'
            for table in ['usuarios_pessoa','usuarios_farmacia','usuarios_usuariofake']:
                cursor.execute('PRAGMA table_info('+table+')')
                assert 'senha' not in [r[1] for r in cursor.fetchall()], 'Campo de senha legado permaneceu.'
            cursor.execute('PRAGMA foreign_key_check')
            assert not cursor.fetchall(), 'Integridade referencial inválida.'
        raw.close()
        connections.close_all()
        print(f'Migração isolada validada: {len(credentials)} credenciais preservadas; todos os IDs, campos não secretos e relacionamentos anteriores preservados.')
    assert before_hash == hashlib.sha256(source.read_bytes()).digest(), 'Banco original mudou durante a verificação.'
    print('SHA-256 do banco original permanece idêntico. Nenhuma migração executada na origem.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', default=str(ROOT / 'db.sqlite3'))
    check(parser.parse_args().source)
