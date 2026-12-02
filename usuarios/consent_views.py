from django.conf import settings
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST, require_safe
from .access import profile_required
from .consent import SESSION_KEY, acceptance, terms_context

PROFILES = ('medico', 'paciente', 'farmacia')


@profile_required(*PROFILES, readable=True)
@require_safe
def consent_terms(request):
    return render(request, 'usuarios/consent_terms.html', terms_context(request))


@profile_required(*PROFILES, readable=False)
@require_POST
def consent_accept(request):
    allowed = {'agree', 'version', 'csrfmiddlewaretoken'}
    if (set(request.POST) - allowed or request.POST.get('agree') != 'on'
        or request.POST.get('version') != settings.CONSENT_VERSION):
        return render(request, 'usuarios/consent_terms.html',
                      {**terms_context(request), 'consent_error': 'Marque a concordância e confirme a versão atual do termo.'}, status=400)
    if acceptance(request, request.identity) is None:
        request.session[SESSION_KEY] = {'user_id': request.user.pk, 'profile': request.identity.perfil,
                                      'version': settings.CONSENT_VERSION, 'accepted': True,
                                      'accepted_at': timezone.now().isoformat()}
    return redirect({'medico':'dashboard_medico', 'paciente':'dashboard_paciente',
                     'farmacia':'dashboard_farmacia'}[request.identity.perfil])


@profile_required(*PROFILES, readable=True)
@require_safe
def my_profile(request):
    return render(request, 'usuarios/my_profile.html', terms_context(request))
