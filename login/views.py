from django.contrib.auth.forms import PasswordChangeForm
from usuarios.access import profile_required
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.hashers import make_password
from django.db import OperationalError
from django.views.decorators.http import require_POST
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from .throttle import reserve, release_success, record


@sensitive_post_parameters('senha')
@sensitive_variables('password')
def login_view(request):
    if request.method == 'POST':
        profile = request.POST.get('perfil', '')
        document = request.POST.get('documento', '')[:64]
        password = request.POST.get('senha', '')
        address = request.META.get('REMOTE_ADDR', '')  # Never trust X-Forwarded-For from a client.
        try:
            reservations = reserve(document, address)
        except OperationalError:
            reservations = None  # Fail closed on lock contention/storage failure.
        user = None
        if reservations is not None:
            user = authenticate(request, perfil=profile, documento=document, password=password)
        else:
            make_password(password)
        if user is not None:
            release_success(reservations)
            login(request, user)  # Native auth hash and CSRF rotation.
            request.session.cycle_key()  # Also renew when reauthenticating the same identity.
            request.session['perfil'] = user.healthon_profile.perfil
            record('success', document, address)
            return redirect({'medico':'dashboard_medico', 'paciente':'dashboard_paciente',
                             'farmacia':'dashboard_farmacia'}[user.healthon_profile.perfil])
        record('blocked' if reservations is None else 'failure', document, address)
        messages.error(request, 'Não foi possível entrar. Verifique os dados ou tente novamente mais tarde.')
    return render(request, 'login/login.html')


@require_POST
def logout_view(request):
    logout(request)
    return redirect('login')


@profile_required('medico', 'paciente', 'farmacia', readable=False)
@sensitive_post_parameters('old_password', 'new_password1', 'new_password2')
def password_change(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    for field in form.fields.values():
        field.widget.attrs['class'] = 'form-control'
    if request.method == 'POST' and form.is_valid():
        form.save()
        # No update_session_auth_hash: all old sessions, including this one, must be invalidated.
        record('password_changed', request.identity.documento, request.META.get('REMOTE_ADDR', ''))
        logout(request)
        messages.success(request, 'Senha alterada. Entre novamente com a nova senha.')
        return redirect('login')
    return render(request, 'login/password_change.html', {'form': form})
