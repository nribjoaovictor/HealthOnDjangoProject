import uuid
from django.core.exceptions import ValidationError
from django.conf import settings
from django.db import models, transaction
from django.utils import timezone


class Estado(models.Model):
    sigla = models.CharField(max_length=2, unique=True)
    nome = models.CharField(max_length=100)

    def __str__(self):
        return self.sigla


class Cidade(models.Model):
    nome = models.CharField(max_length=100)
    estado = models.ForeignKey(Estado, on_delete=models.PROTECT, related_name="cidades")

    def __str__(self):
        return f"{self.nome} - {self.estado.sigla}"


class Bairro(models.Model):
    nome = models.CharField(max_length=100)
    cidade = models.ForeignKey(Cidade, on_delete=models.PROTECT, related_name="bairros")

    def __str__(self):
        return self.nome


class Endereco(models.Model):
    logradouro = models.CharField(max_length=150)
    numero = models.CharField(max_length=20)
    complemento = models.CharField(max_length=100, blank=True, null=True)
    cep = models.CharField(max_length=10, blank=True, null=True)
    bairro = models.ForeignKey(Bairro, on_delete=models.PROTECT, related_name="enderecos")

    def __str__(self):
        return f"{self.logradouro}, {self.numero}"


class Pessoa(models.Model):
    SEXO_CHOICES = [
        ("M", "Masculino"),
        ("F", "Feminino"),
        ("O", "Outro"),
    ]

    nome = models.CharField(max_length=150)
    cpf = models.CharField(max_length=14, unique=True)
    rg = models.CharField(max_length=20, blank=True, null=True)
    data_nascimento = models.DateField(blank=True, null=True)
    sexo = models.CharField(max_length=1, choices=SEXO_CHOICES, blank=True, null=True)
    telefone = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    login = models.CharField(max_length=100, unique=True)
    gov_validado = models.BooleanField(default=False)
    endereco = models.ForeignKey(
        Endereco,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="pessoas"
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nome


class Paciente(Pessoa):
    cadastrado_por = models.ForeignKey("Medico", on_delete=models.SET_NULL, null=True, blank=True, related_name="pacientes_cadastrados")


class Medico(Pessoa):
    ESPECIALIDADE_CHOICES = [
        ("clinico_geral", "Clínico Geral"),
        ("dermatologia", "Dermatologia"),
        ("ortopedia", "Ortopedia"),
        ("psiquiatria", "Psiquiatria"),
        ("cardiologia", "Cardiologia"),
        ("outra", "Outra"),
    ]

    crm = models.CharField(max_length=20, unique=True)
    especialidade = models.CharField(max_length=50, choices=ESPECIALIDADE_CHOICES)

    def emitir_prescricao(self):
        pass


class Farmacia(models.Model):
    nome = models.CharField(max_length=150)
    cnpj = models.CharField(max_length=18, unique=True)
    telefone = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    login = models.CharField(max_length=100, unique=True)
    gov_validado = models.BooleanField(default=False)
    endereco = models.ForeignKey(
        Endereco,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="farmacias"
    )

    def __str__(self):
        return self.nome


class Farmaceutico(Pessoa):
    crf = models.CharField(max_length=20, unique=True)
    farmacia = models.ForeignKey(
        Farmacia,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="farmaceuticos"
    )

    def validar_prescricao(self):
        pass


class Medicamento(models.Model):
    TARJA_CHOICES = [
        ("sem_tarja", "Sem tarja"),
        ("vermelha", "Tarja vermelha"),
        ("preta", "Tarja preta"),
    ]

    nome = models.CharField(max_length=150)
    principio_ativo = models.CharField(max_length=150, blank=True, null=True)
    dosagem = models.CharField(max_length=100)
    fabricante = models.CharField(max_length=150, blank=True, null=True)
    tarja = models.CharField(max_length=20, choices=TARJA_CHOICES)
    exige_prescricao = models.BooleanField(default=True)
    ativo = models.BooleanField(default=True)

    def clean(self):
        super().clean()
        if self.pk:
            old = type(self).objects.filter(pk=self.pk).first()
            clinical = ['nome', 'principio_ativo', 'dosagem', 'fabricante', 'tarja']
            if old and any(getattr(old, f) != getattr(self, f) for f in clinical):
                if ItemPrescricao.objects.filter(medicamento_id=self.pk).filter(models.Q(prescricao__status='dispensada') | models.Q(prescricao__vendas__isnull=False)).exists():
                    raise ValidationError('Medicamento utilizado em dispensação: informações históricas protegidas.')

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if self.pk:
                type(self).objects.filter(pk=self.pk).update(nome=models.F('nome'))
            self.full_clean()
            return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.nome} - {self.dosagem}"


class PrescricaoMedica(models.Model):
    STATUS_CHOICES = [
        ("ativa", "Ativa"),
        ("vencida", "Vencida"),
        ("dispensada", "Dispensada"),
        ("cancelada", "Cancelada"),
    ]

    qr_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    codigo_identificacao = models.CharField(max_length=50, unique=True)
    paciente = models.ForeignKey(Paciente, on_delete=models.PROTECT, related_name="prescricoes")
    medico = models.ForeignKey(Medico, on_delete=models.PROTECT, related_name="prescricoes_emitidas")
    data_emissao = models.DateField(default=timezone.now)
    data_validade = models.DateField()
    orientacoes = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="ativa")

    def clean(self):
        super().clean()
        emission = self.data_emissao.date() if hasattr(self.data_emissao, 'date') else self.data_emissao
        if self.data_validade and emission and self.data_validade < emission:
            raise ValidationError({'data_validade': 'A validade não pode ser anterior à emissão.'})
        if self.pk:
            old = type(self).objects.filter(pk=self.pk).first()
            if old and (old.status != 'ativa' or old.vendas.exists()):
                fields = ['paciente_id', 'medico_id', 'codigo_identificacao', 'data_emissao', 'data_validade', 'orientacoes', 'status', 'qr_token']
                if any(getattr(old, f) != getattr(self, f) for f in fields):
                    raise ValidationError('Prescrição encerrada: histórico clínico não pode ser alterado.')
            elif old and self.status not in {'ativa', 'cancelada'}:
                raise ValidationError('Transição de status não permitida por edição.')

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if self.pk:
                # Serialize clinical edits with the dispense write reservation.
                type(self).objects.filter(pk=self.pk).update(status=models.F('status'))
            self.full_clean()
            return super().save(*args, **kwargs)

    def validar_prescricao(self):
        return self.status == "ativa" and self.data_emissao <= timezone.localdate() <= self.data_validade and not self.vendas.exists()

    def __str__(self):
        return f"Prescrição {self.codigo_identificacao} - {self.paciente.nome}"


class ItemPrescricao(models.Model):
    prescricao = models.ForeignKey(
        PrescricaoMedica,
        on_delete=models.PROTECT,
        related_name="itens"
    )
    medicamento = models.ForeignKey(Medicamento, on_delete=models.PROTECT)
    quantidade = models.PositiveIntegerField(default=1)
    instrucoes_uso = models.TextField()
    periodo_tratamento = models.CharField(max_length=100, blank=True, null=True)

    def clean(self):
        super().clean()
        if self.quantidade is not None and self.quantidade < 1:
            raise ValidationError({'quantidade': 'Informe uma quantidade maior que zero.'})

    def save(self, *args, **kwargs):
        from .dispensing import lock_edit
        with transaction.atomic():
            if self.pk:
                # Reserve before loading the old parent: moving an item cannot
                # detach it from an already dispensed prescription.
                type(self).objects.filter(pk=self.pk).update(quantidade=models.F('quantidade'))
                old_parent = type(self).objects.get(pk=self.pk).prescricao_id
                lock_edit(old_parent)
            lock_edit(self.prescricao_id)
            self.full_clean()
            return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        from .dispensing import lock_edit
        with transaction.atomic():
            type(self).objects.filter(pk=self.pk).update(quantidade=models.F('quantidade'))
            lock_edit(type(self).objects.get(pk=self.pk).prescricao_id)
            return super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.medicamento.nome} - {self.prescricao.codigo_identificacao}"


class Venda(models.Model):
    farmacia = models.ForeignKey(Farmacia, on_delete=models.PROTECT, related_name="vendas")
    paciente = models.ForeignKey(Paciente, on_delete=models.PROTECT, related_name="compras")
    prescricao = models.ForeignKey(
        PrescricaoMedica,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        related_name="vendas"
    )
    data_hora = models.DateTimeField(auto_now_add=True)
    valor_total = models.DecimalField(max_digits=10, decimal_places=2, default=None, null=True, blank=True)
    observacoes = models.TextField(blank=True, null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['prescricao'], condition=models.Q(prescricao__isnull=False), name='one_sale_per_prescription')]

    def __str__(self):
        return f"Venda {self.id} - {self.farmacia.nome}"


class ItemVenda(models.Model):
    venda = models.ForeignKey(Venda, on_delete=models.CASCADE, related_name="itens")
    medicamento = models.ForeignKey(Medicamento, on_delete=models.PROTECT)
    quantidade = models.PositiveIntegerField(default=1)
    preco_unitario = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    def subtotal(self):
        return None if self.preco_unitario is None else self.quantidade * self.preco_unitario

    def __str__(self):
        return f"{self.medicamento.nome} - {self.venda.id}"


class UsuarioFake(models.Model):
    PERFIS = [
        ("paciente", "Paciente"),
        ("medico", "Médico"),
        ("farmacia", "Farmácia"),
        ("farmaceutico", "Farmacêutico"),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="healthon_profile")
    pessoa = models.OneToOneField(Pessoa, null=True, blank=True, on_delete=models.SET_NULL, related_name="identidade")
    farmacia = models.OneToOneField(Farmacia, null=True, blank=True, on_delete=models.SET_NULL, related_name="identidade")

    nome = models.CharField(max_length=150)
    documento = models.CharField(max_length=20, unique=True)
    perfil = models.CharField(max_length=20, choices=PERFIS)
    gov_validado = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.nome} - {self.perfil}"

class AuthAttemptBucket(models.Model):
    """Persistent local budgets; keys contain keyed digests, never documents/IPs."""
    key = models.CharField(max_length=64, primary_key=True)
    attempts = models.PositiveIntegerField(default=0)
    window_start = models.BigIntegerField()
