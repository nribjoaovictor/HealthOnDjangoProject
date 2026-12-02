import uuid
from django.db import migrations, models


def unique_tokens(apps, schema_editor):
    Prescription = apps.get_model('usuarios', 'PrescricaoMedica')
    Sale = apps.get_model('usuarios', 'Venda')
    alias = schema_editor.connection.alias
    duplicates = Sale.objects.using(alias).exclude(prescricao=None).values('prescricao').annotate(n=models.Count('id')).filter(n__gt=1)
    if duplicates.exists():
        raise RuntimeError('Dispensações legadas duplicadas: revisão manual necessária; nenhum registro será removido.')
    for pk in Prescription.objects.using(alias).filter(qr_token=None).values_list('pk', flat=True).iterator():
        Prescription.objects.using(alias).filter(pk=pk).update(qr_token=uuid.uuid4())


class Migration(migrations.Migration):
    dependencies = [('usuarios', '0004_protect_clinical_history')]
    operations = [
        migrations.AddField('prescricaomedica', 'qr_token', models.UUIDField(null=True, editable=False)),
        migrations.RunPython(unique_tokens, migrations.RunPython.noop),
        migrations.AlterField('prescricaomedica', 'qr_token', models.UUIDField(default=uuid.uuid4, unique=True, editable=False)),
        migrations.AlterField('venda', 'valor_total', models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, default=None)),
        migrations.AlterField('itemvenda', 'preco_unitario', models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)),
        migrations.AddConstraint('venda', models.UniqueConstraint(fields=['prescricao'], condition=models.Q(prescricao__isnull=False), name='one_sale_per_prescription')),
    ]
