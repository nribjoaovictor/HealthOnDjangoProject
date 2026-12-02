"""SQLite write reservation precedes reads; the entire dispense is atomic."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from .models import PrescricaoMedica, Venda, ItemVenda


def dispense(pk, pharmacy):
    with transaction.atomic():
        # First statement is a write: SQLite serializes writers, including other processes.
        if not PrescricaoMedica.objects.filter(pk=pk, status='ativa').update(status='dispensada'):
            raise ValidationError('Prescrição não está ativa ou já foi dispensada.')
        prescription = PrescricaoMedica.objects.get(pk=pk)
        today = timezone.localdate()
        items = list(prescription.itens.all())
        if not prescription.data_emissao <= today <= prescription.data_validade:
            raise ValidationError('Prescrição fora do período de validade.')
        if not items or any(item.quantidade < 1 for item in items) or prescription.vendas.exists():
            raise ValidationError('Prescrição sem itens válidos ou com dispensação anterior.')
        sale = Venda.objects.create(farmacia=pharmacy, paciente=prescription.paciente,
                                   prescricao=prescription, valor_total=None,
                                   observacoes='Dispensação acadêmica; valores financeiros não informados.')
        ItemVenda.objects.bulk_create([ItemVenda(venda=sale, medicamento=item.medicamento,
                                               quantidade=item.quantidade, preco_unitario=None) for item in items])
        from healthon.audit import event
        transaction.on_commit(lambda: event('dispense', 'success', resource='usuarios.venda', object_id=sale.pk))
        return sale


def lock_edit(pk):
    """Must be called inside atomic before loading a form/child item for an edit."""
    if not PrescricaoMedica.objects.filter(pk=pk, status='ativa', vendas__isnull=True).update(status=F('status')):
        raise ValidationError('Prescrição encerrada: alterações clínicas bloqueadas.')


def clinical_edit(view):
    from functools import wraps
    from django.http import HttpResponseForbidden, HttpResponse
    from django.shortcuts import get_object_or_404
    from django.db import OperationalError
    from .access import prescriptions
    from .models import ItemPrescricao
    @wraps(view)
    def guarded(request, *args, **kwargs):
        pk = kwargs.get('prescricao_id', kwargs.get('id'))
        if view.__name__ == 'item_prescricao_delete':
            item = get_object_or_404(ItemPrescricao.objects.filter(prescricao__in=prescriptions(request)), pk=pk)
            pk = item.prescricao_id
        prescription = get_object_or_404(prescriptions(request), pk=pk)
        if request.method != 'POST':
            if prescription.status != 'ativa' or prescription.vendas.exists():
                return HttpResponseForbidden('Prescrição encerrada: histórico protegido.')
            return view(request, *args, **kwargs)
        try:
            with transaction.atomic():
                lock_edit(pk)
                return view(request, *args, **kwargs)
        except ValidationError:
            return HttpResponseForbidden('Prescrição encerrada: histórico protegido.')
        except OperationalError:
            return HttpResponse('Outra operação está em andamento. Tente novamente.', status=409)
    return guarded
