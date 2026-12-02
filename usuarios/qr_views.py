import io
import uuid
from django.core.exceptions import ValidationError
from django.db import IntegrityError, OperationalError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render, redirect
from django.utils import timezone
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from .access import profile_required, prescriptions
from .models import PrescricaoMedica
from .dispensing import dispense
from . import qr_rate


def contention_guard(view):
    from functools import wraps
    @wraps(view)
    def guarded(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except OperationalError:
            return render(request, 'usuarios/qr_result.html',
                          {'error':'Outra operação está em andamento. Aguarde e consulte novamente.'},status=409)
    return guarded


def status_info(prescription):
    if prescription.status == 'dispensada' or prescription.vendas.exists():
        return 'secondary', 'Prescrição já dispensada', False
    if prescription.status == 'cancelada':
        return 'danger', 'Prescrição cancelada', False
    if prescription.status == 'vencida' or prescription.data_validade < timezone.localdate():
        return 'danger', 'Prescrição vencida', False
    if prescription.data_emissao > timezone.localdate():
        return 'warning', 'Prescrição ainda não válida', False
    items = list(prescription.itens.all())
    if prescription.status != 'ativa' or not items or any(i.quantidade < 1 for i in items):
        return 'warning', 'Prescrição sem itens válidos', False
    return 'success', 'Prescrição válida', True


@profile_required('medico', 'paciente', readable=True)
@require_GET
def qr_data(request, id):
    prescription = get_object_or_404(prescriptions(request), pk=id)
    return JsonResponse({'identifier': prescription.codigo_identificacao,
                         'doctor': prescription.medico.nome,
                         'issued': prescription.data_emissao.strftime('%d/%m/%Y'),
                         'expires': prescription.data_validade.strftime('%d/%m/%Y'),
                         'status': status_info(prescription)[1], 'code': prescription.qr_token.hex})


@profile_required('medico', 'paciente', readable=True)
@require_GET
def qr_image(request, id):
    import qrcode
    prescription = get_object_or_404(prescriptions(request), pk=id)
    image = qrcode.make(prescription.qr_token.hex, box_size=10, border=4)
    stream = io.BytesIO()
    image.save(stream, format='PNG')
    response = HttpResponse(stream.getvalue(), content_type='image/png')
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


@profile_required('farmacia', readable=True)
@require_POST
@sensitive_post_parameters('codigo')
@contention_guard
def lookup(request):
    from healthon.audit import event
    try:
        permitted = qr_rate.reserve(request.user.pk)
    except OperationalError:
        permitted = False
    if not permitted:
        event('qr_lookup', 'blocked', resource='prescription')
        return render(request, 'usuarios/qr_result.html', {'error': 'Muitas consultas. Aguarde cinco minutos e tente novamente.'}, status=429)
    raw = request.POST.get('codigo', '').strip()
    # An absent/invalid code never falls back to a sequential ID or display identifier.
    try:
        if len(raw) not in (32, 36):
            raise ValueError
        token = uuid.UUID(raw)
        if raw.lower() not in {token.hex, str(token)}:
            raise ValueError
        prescription = PrescricaoMedica.objects.select_related('paciente','medico').prefetch_related('itens__medicamento').get(qr_token=token)
    except (ValueError, PrescricaoMedica.DoesNotExist):
        event('qr_lookup', 'invalid', resource='prescription')
        return render(request, 'usuarios/qr_result.html', {'error': 'Código inválido ou inexistente.'}, status=404)
    request.session['prescription_access'] = {'id': prescription.pk, 'user': request.user.pk,
                                            'until': int(timezone.now().timestamp()) + 300}
    event('qr_lookup', 'success', resource='prescription', object_id=prescription.pk)
    color, label, valid = status_info(prescription)
    return render(request, 'usuarios/qr_result.html', {'prescricao': prescription, 'itens': prescription.itens.all(),
                                                    'color':color, 'label':label, 'valid':valid})


@profile_required('farmacia', readable=False)
@require_http_methods(['GET', 'POST'])
@contention_guard
def confirm_dispense(request, id):
    prescription = get_object_or_404(prescriptions(request), pk=id)
    color, label, valid = status_info(prescription)
    context = {'prescricao':prescription, 'itens':prescription.itens.select_related('medicamento'),
               'color':color,'label':label,'valid':valid}
    if request.method == 'POST':
        if request.POST.get('confirmar') != 'on':
            return render(request,'usuarios/dispense_confirm.html',{**context,'error':'Confirme explicitamente a dispensação.'},status=400)
        try:
            sale = dispense(prescription.pk, request.actor)
        except (ValidationError, IntegrityError, OperationalError):
            from healthon.audit import event
            event('dispense','denied',resource='prescription',object_id=prescription.pk)
            return render(request,'usuarios/dispense_confirm.html', {**context,'valid':False,
                           'error':'Dispensação não realizada: confira validade, status e itens. Se houver outra operação em andamento, consulte novamente.'},status=409)
        return redirect('dispense_receipt', id=sale.pk)
    return render(request, 'usuarios/dispense_confirm.html', context)


@profile_required('farmacia', readable=True)
@require_GET
def receipt(request, id):
    sale = get_object_or_404(request.actor.vendas.select_related('prescricao','paciente'),pk=id)
    return render(request, 'usuarios/dispense_receipt.html', {'venda':sale})
