from django.contrib import admin
from .models import (
    UsuarioFake,
    Pessoa,
    Paciente,
    Medico,
    Farmaceutico,
    Farmacia,
    Estado,
    Cidade,
    Bairro,
    Endereco,
    Medicamento,
    PrescricaoMedica,
    ItemPrescricao,
    Venda,
    ItemVenda,
)

admin.site.register(UsuarioFake)
admin.site.register(Pessoa)
admin.site.register(Paciente)
admin.site.register(Medico)
admin.site.register(Farmaceutico)
admin.site.register(Farmacia)
admin.site.register(Estado)
admin.site.register(Cidade)
admin.site.register(Bairro)
admin.site.register(Endereco)
admin.site.register(Medicamento)
admin.site.register(PrescricaoMedica)
admin.site.register(ItemPrescricao)
admin.site.register(Venda)
admin.site.register(ItemVenda)
# Keep Django's native user/password administration without rendering credential hashes.
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm, ReadOnlyPasswordHashField
from django.utils.html import format_html
from .forms import PacienteForm, MedicoForm, FarmaciaForm, FarmaceuticoForm


class ProtectedPasswordWidget(forms.Widget):
    def render(self, name, value, attrs=None, renderer=None):
        return format_html('<span>{}</span> <a href="../password/">{}</a>', 'Senha protegida.', 'Alterar senha')


class ProtectedUserChangeForm(UserChangeForm):
    password = ReadOnlyPasswordHashField(widget=ProtectedPasswordWidget)


class ProtectedUserAdmin(UserAdmin):
    form = ProtectedUserChangeForm


admin.site.unregister(get_user_model())
admin.site.register(get_user_model(), ProtectedUserAdmin)


class DemonstrativeValidationAdmin(admin.ModelAdmin):
    readonly_fields = ('gov_validado',)
    readonly_fields = ('gov_validado',)
    actions = ('mark_demonstrative_validation', 'clear_demonstrative_validation')

    def get_actions(self, request):
        return super().get_actions(request) if request.user.is_superuser else {}

    @admin.action(description='Marcar validação Gov.br demonstrativa (somente superusuário)')
    def mark_demonstrative_validation(self, request, queryset):
        self._set_validation(request, queryset, True)

    @admin.action(description='Remover validação Gov.br demonstrativa (somente superusuário)')
    def clear_demonstrative_validation(self, request, queryset):
        self._set_validation(request, queryset, False)

    def _set_validation(self, request, queryset, value):
        from django.core.exceptions import PermissionDenied
        from django.db import transaction
        from healthon.audit import event
        if not request.user.is_superuser:
            raise PermissionDenied
        with transaction.atomic():
            for obj in queryset:
                obj.gov_validado = value
                obj.save(update_fields=['gov_validado'])
                lookup = {'farmacia_id':obj.pk} if isinstance(obj,Farmacia) else {'pessoa_id':obj.pk}
                if not isinstance(obj,UsuarioFake):
                    UsuarioFake.objects.filter(**lookup).update(gov_validado=value)
                event('gov_demo_validation', 'success', resource=obj._meta.label_lower, object_id=obj.pk, request=request)


class DomainAccountAdmin(DemonstrativeValidationAdmin):
    def get_fields(self, request, obj=None):
        # Keep fieldsets consistent with password fields hidden for third-party edits.
        form = self.form(instance=obj, actor_user=request.user)
        return list(form.fields) + list(self.get_readonly_fields(request, obj))

    def get_form(self, request, obj=None, **kwargs):
        base = super().get_form(request, obj, **kwargs)
        class RequestForm(base):
            def __init__(self, *args, **kw):
                kw['actor_user'] = request.user
                super().__init__(*args, **kw)
        return RequestForm


for model, form in [(Paciente, PacienteForm), (Medico, MedicoForm),
                    (Farmacia, FarmaciaForm), (Farmaceutico, FarmaceuticoForm)]:
    admin.site.unregister(model)
    admin.site.register(model, type(f'{model.__name__}AccountAdmin', (DomainAccountAdmin,), {'form': form}))

# Administrative flags are read-only on individual forms; only the explicit actions may change them.
admin.site.unregister(Pessoa)
admin.site.register(Pessoa, DemonstrativeValidationAdmin)
admin.site.unregister(UsuarioFake)
class ProfileAdmin(admin.ModelAdmin):
    readonly_fields = ('gov_validado',)
admin.site.register(UsuarioFake, ProfileAdmin)

class ClinicalHistoryAdmin(admin.ModelAdmin):
    def has_delete_permission(self, request, obj=None):
        return False

for model in [PrescricaoMedica, Venda, ItemVenda]:
    admin.site.unregister(model)
    admin.site.register(model, ClinicalHistoryAdmin)

# Clinical sales are created only by the validated dispensing service.
class DispensingHistoryAdmin(ClinicalHistoryAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

for model in [Venda, ItemVenda]:
    admin.site.unregister(model)
    admin.site.register(model, DispensingHistoryAdmin)

class PrescriptionAdmin(ClinicalHistoryAdmin):
    from .forms import PrescricaoMedicaForm as form

    def get_readonly_fields(self, request, obj=None):
        if obj and (obj.status != 'ativa' or obj.vendas.exists()):
            return tuple(f.name for f in self.model._meta.fields)
        return ('qr_token',)

admin.site.unregister(PrescricaoMedica)
admin.site.register(PrescricaoMedica, PrescriptionAdmin)

class PrescriptionItemAdmin(admin.ModelAdmin):
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'prescricao':
            kwargs['queryset'] = PrescricaoMedica.objects.filter(status='ativa', vendas__isnull=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (obj is None or (obj.prescricao.status == 'ativa' and not obj.prescricao.vendas.exists()))

    def has_delete_permission(self, request, obj=None):
        return False  # Avoid bulk queryset deletion bypassing the item's transactional guard.

admin.site.unregister(ItemPrescricao)
admin.site.register(ItemPrescricao, PrescriptionItemAdmin)
