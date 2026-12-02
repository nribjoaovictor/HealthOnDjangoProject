from django.shortcuts import redirect
from usuarios.consent import acceptance


class ConsentMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not request.user.is_authenticated:
            return None
        from usuarios.models import UsuarioFake, Medico, Paciente, Farmacia
        identity = UsuarioFake.objects.filter(user_id=request.user.pk).first()
        if identity is None or identity.perfil not in {'medico','paciente','farmacia'}:
            return None  # Existing RBAC/admin authorization still decides these cases.
        model = {'medico':Medico, 'paciente':Paciente, 'farmacia':Farmacia}[identity.perfil]
        pk = identity.farmacia_id if identity.perfil == 'farmacia' else identity.pessoa_id
        if not model.objects.filter(pk=pk).exists():
            return None
        name = request.resolver_match.url_name
        term_endpoint = name in {'consent_terms','consent_accept'} and view_func.__module__ == 'usuarios.consent_views'
        logout_endpoint = name == 'logout' and view_func.__module__ == 'login.views'
        if term_endpoint or logout_endpoint:
            return None
        if acceptance(request, identity) is None:
            from healthon.audit import event
            event('access', 'consent_required', resource=name)
            return redirect('consent_terms')

    def __call__(self, request):
        return self.get_response(request)
