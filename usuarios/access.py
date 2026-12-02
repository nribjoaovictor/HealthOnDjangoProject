from functools import wraps
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from .models import UsuarioFake, Medico, Paciente, Farmacia, PrescricaoMedica
from django.db.models import Q


def profile_required(*profiles, readable=False):
    def decorate(view):
        @wraps(view)
        def checked(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('login')
            identity = UsuarioFake.objects.filter(user=request.user).first()
            if identity is None or identity.perfil not in profiles:
                raise PermissionDenied
            profile = identity.perfil
            model = {'medico': Medico, 'paciente': Paciente, 'farmacia': Farmacia}[profile]
            pk = identity.farmacia_id if profile == 'farmacia' else identity.pessoa_id
            request.actor = model.objects.filter(pk=pk).first()
            if request.actor is None:
                raise PermissionDenied
            request.identity = identity
            return view(request, *args, **kwargs)
        checked.demo_readable = readable
        return checked
    return decorate


def prescriptions(request):
    qs = PrescricaoMedica.objects.select_related('paciente', 'medico')
    if request.identity.perfil == 'medico':
        return qs.filter(medico=request.actor)
    if request.identity.perfil == 'paciente':
        return qs.filter(paciente=request.actor)
    # Pharmacies consult prescriptions for validation/dispensing, as in the original workflow.
    if request.identity.perfil == 'farmacia':
        from django.utils import timezone
    access = request.session.get('prescription_access', {})
    authorized = Q(vendas__farmacia=request.actor)
    if (isinstance(access, dict) and access.get('user') == request.user.pk
        and type(access.get('id')) is int and type(access.get('until')) is int
        and timezone.now().timestamp() < access['until'] <= timezone.now().timestamp() + 300):
        authorized |= Q(pk=access['id'])
    return qs.filter(authorized).distinct()
    raise PermissionDenied


def patients(request):
    if request.identity.perfil != 'medico':
        raise PermissionDenied
    return Paciente.objects.filter(Q(cadastrado_por=request.actor) | Q(prescricoes__medico=request.actor)).distinct()
