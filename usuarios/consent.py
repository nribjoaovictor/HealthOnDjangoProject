"""Session-only demonstrative consent. No model, permanent receipt or browser storage."""
from datetime import datetime, timedelta
from django.conf import settings
from django.utils import timezone

SESSION_KEY = 'consent'
RESPONSIBILITIES = {
    'medico': 'O médico deve utilizar a emissão de prescrições de forma responsável, conferir as informações inseridas e preservar a confidencialidade dos dados dos pacientes. Os exemplos acadêmicos não substituem atos profissionais ou documentos clínicos válidos.',
    'paciente': 'O paciente deve proteger suas credenciais e utilizar de forma responsável as informações e prescrições disponibilizadas. Exemplos demonstrativos não constituem orientação terapêutica e não devem ser utilizados para automedicação.',
    'farmacia': 'A farmácia deve preservar a confidencialidade das informações consultadas e utilizar responsavelmente as funcionalidades de validação e dispensação. A consulta exige apresentação do código individual pelo paciente, ou acesso ao histórico da própria farmácia; a leitura não realiza a dispensação automaticamente.',
}
SECTIONS = [
    ('Finalidade e natureza acadêmica', 'O HealthOn é um projeto acadêmico para demonstrar o gerenciamento de prescrições, medicamentos e registros relacionados. Os dados de demonstração são fictícios e não devem ser empregados em atendimentos reais.'),
    ('Privacidade e confidencialidade', 'As informações acessíveis devem ser tratadas com reserva. O acesso a uma funcionalidade não autoriza divulgação, exportação indevida ou compartilhamento de informações de terceiros.'),
    ('Proteção das credenciais', 'O usuário deve manter suas credenciais sob seu controle, não compartilhar a sessão e sair da conta ao concluir o uso, especialmente em equipamentos compartilhados. As contas públicas da demonstração destinam-se exclusivamente ao ambiente fictício.'),
    ('Tratamento demonstrativo de informações pessoais', 'Nomes, documentos e informações apresentados no ambiente demonstrativo servem à avaliação acadêmica. Não insira informações pessoais ou clínicas reais nessa demonstração. A disponibilidade de um campo não constitui autorização para coletar dados de terceiros.'),
    ('Restrições de utilização', 'É vedado usar o projeto para fraudes, acesso indevido, exposição de dados, alteração não autorizada ou emissão e uso de prescrições reais. O usuário deve respeitar as permissões de seu perfil e as limitações de somente leitura quando aplicáveis.'),
    ('Aceitação e limites do registro', 'Ao marcar a concordância e confirmar, o usuário declara ter lido as condições aplicáveis ao seu perfil nesta sessão. O aceite é demonstrativo e temporário, sem assinatura digital certificada, certificação jurídica ou comprovação de conformidade integral com a LGPD. Quem não concordar poderá sair da conta.'),
]


def acceptance(request, identity):
    state = request.session.get(SESSION_KEY)
    if not isinstance(state, dict):
        return None
    if (type(state.get('user_id')) is not int or state['user_id'] != request.user.pk
        or state.get('profile') != identity.perfil or state.get('version') != settings.CONSENT_VERSION
        or state.get('accepted') is not True):
        return None
    try:
        accepted_at = datetime.fromisoformat(state['accepted_at'])
        if timezone.is_naive(accepted_at):
            return None
        age = timezone.now() - accepted_at
        if age < timedelta(seconds=-5) or age > timedelta(seconds=settings.SESSION_COOKIE_AGE):
            return None
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    return {**state, 'accepted_at': accepted_at}


def terms_context(request):
    return {'consent_version': settings.CONSENT_VERSION, 'consent': acceptance(request, request.identity),
            'term_sections': SECTIONS, 'responsibility': RESPONSIBILITIES[request.identity.perfil]}


def clear_on_login(sender, request, **kwargs):
    if request is not None:
        request.session.pop(SESSION_KEY, None)
