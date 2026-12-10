from functools import wraps

from django.contrib import messages
from django.contrib.messages import get_messages
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_POST

from laboratorio.api_client import ApiError, api

DASHBOARD_POR_TIPO = {
    1: 'dashboard_admin',
    2: 'dashboard_colaborador',
    3: 'dashboard_cliente',
}


def _mensagens_login(request):
    """Devolve uma mensagem por texto no login e marca as mensagens como lidas."""
    storage = get_messages(request)
    mensagens = []
    textos = set()

    for mensagem in storage:
        texto = str(mensagem)
        if texto not in textos:
            textos.add(texto)
            mensagens.append(mensagem)

    storage.used = True
    return mensagens


def _sessao_invalida(request, mensagem='A tua sessão já não é válida. Entra novamente.'):
    request.session.flush()
    messages.error(request, mensagem)
    return redirect('entrar')


def requer_tipo(*tipos):
    """Só deixa entrar utilizadores autenticados de um dos tipos indicados.
    A API confirma, a cada pedido, que a conta continua ativa e qual é o tipo."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.session.get('token'):
                return redirect('entrar')

            try:
                eu = api('GET', '/auth/eu/', request)
            except ApiError as erro:
                if erro.status in (401, 403):
                    return _sessao_invalida(request)
                messages.error(request, erro.detalhe)
                return redirect('entrar')

            # O tipo vem da API, não da sessão (acompanha mudanças feitas pelo admin).
            tipo = eu['id_tipo_utilizador']
            request.session['tipo_utilizador_id'] = tipo

            # Nº de notificações por ler, para o contador do menu lateral.
            request.nao_lidas = eu.get('nao_lidas', 0)

            if tipo not in tipos:
                return redirect(DASHBOARD_POR_TIPO.get(tipo, 'entrar'))
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


# ==============================================================
# PÁGINAS PÚBLICAS
# ==============================================================

def home(request):
    return render(request, 'laboratorio/public/home.html')


def contacto(request):
    return redirect('/#contactos')


# ==============================================================
# LOGIN / REGISTO / LOGOUT
# ==============================================================

def entrar(request):
    if request.method == 'POST':
        email = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        # A API valida o email, a palavra-passe e o estado da conta,
        # e limita as tentativas falhadas.
        try:
            resposta = api(
                'POST', '/auth/login/', request,
                json={'email': email, 'password': password}
            )
        except ApiError as erro:
            messages.error(request, erro.detalhe)
            return render(
                request, 'laboratorio/auth/login.html',
                {'mensagens_login': _mensagens_login(request)},
                status=429 if erro.status == 429 else 200
            )

        utilizador = resposta['utilizador']

        # Nova sessão. O token fica guardado no servidor (nunca no navegador).
        request.session.flush()
        request.session['token'] = resposta['token']
        request.session['utilizador_id'] = utilizador['id']
        request.session['utilizador_nome'] = utilizador['nome']
        request.session['utilizador_email'] = utilizador['email']
        request.session['tipo_utilizador_id'] = utilizador['id_tipo_utilizador']

        # Encaminhar conforme o tipo de utilizador
        destino = DASHBOARD_POR_TIPO.get(utilizador['id_tipo_utilizador'])

        if destino:
            return redirect(destino)

        request.session.flush()
        messages.error(request, 'Tipo de utilizador não reconhecido.')
        return render(
            request,
            'laboratorio/auth/login.html',
            {'mensagens_login': _mensagens_login(request)}
        )

    return render(
        request,
        'laboratorio/auth/login.html',
        {'mensagens_login': _mensagens_login(request)}
    )


def registo(request):

    erro_registo = None

    if request.method == 'POST':

        moradas = [
            morada.strip()
            for morada in request.POST.getlist('morada[]')
            if morada.strip()
        ]

        try:
            api(
                'POST', '/auth/registo/', request,
                json={
                    'nome': request.POST.get('nome', ''),
                    'email': request.POST.get('email', ''),
                    'telefone': request.POST.get('telefone', ''),
                    'nif': request.POST.get('nif', ''),
                    'password': request.POST.get('password', ''),
                    'confirmar_password': request.POST.get('confirmar_password', ''),
                    'moradas': moradas,
                }
            )

            messages.success(
                request,
                'Pedido de registo enviado com sucesso! Aguarda a aprovação do administrador.'
            )

            return redirect('entrar')

        except ApiError as erro:
            erro_registo = erro.detalhe

    return render(
        request,
        'laboratorio/auth/registo.html',
        {
            'erro_registo': erro_registo,
            'dados_registo': request.POST,
            'moradas_registo': request.POST.getlist('morada[]') or ['']
        }
    )


def logout(request):
    request.session.flush()
    return redirect('entrar')

def recuperar_password(request):
    return render(
        request,
        'laboratorio/auth/recuperar_password.html'
    )


# ==============================================================
# DASHBOARDS
# ==============================================================

@requer_tipo(1)
def dashboard_admin(request):
    return render(
        request,
        'laboratorio/dashboard/admin/dashboard_admin.html'
    )


@requer_tipo(2)
def dashboard_colaborador(request):
    template = 'laboratorio/dashboard/colaborador/dashboard_colaborador.html'

    try:
        trabalhos = api('GET', '/trabalhos/', request)
    except ApiError as erro:
        messages.error(request, erro.detalhe)
        return render(
            request,
            template,
            {'erro_trabalhos': erro.detalhe},
            status=502
        )

    if not isinstance(trabalhos, list):
        detalhe = 'A resposta da API de trabalhos não tem um formato válido.'
        messages.error(request, detalhe)
        return render(
            request,
            template,
            {'erro_trabalhos': detalhe},
            status=502
        )

    tipos_trabalho = sorted({
        str(trabalho['id_tipo_trabalho'])
        for trabalho in trabalhos
        if trabalho.get('id_tipo_trabalho') is not None
    })
    estados_trabalho = sorted({
        str(trabalho['id_estado'])
        for trabalho in trabalhos
        if trabalho.get('id_estado') is not None
    })

    tipo = request.GET.get('tipo', '').strip()
    estado = request.GET.get('estado', '').strip()
    pesquisa = request.GET.get('q', '').strip().casefold()

    trabalhos_filtrados = []
    for trabalho in trabalhos:
        if tipo and str(trabalho.get('id_tipo_trabalho', '')) != tipo:
            continue
        if estado and str(trabalho.get('id_estado', '')) != estado:
            continue

        texto_trabalho = ' '.join(
            str(trabalho.get(campo) or '')
            for campo in (
                'id', 'material_da_clinica', 'material_desc',
                'material_qtd', 'material_obs', 'cor', 'dentes',
                'id_encomenda', 'id_tipo_trabalho', 'id_estado'
            )
        ).casefold()
        if pesquisa and pesquisa not in texto_trabalho:
            continue

        trabalhos_filtrados.append(trabalho)

    paginator = Paginator(trabalhos_filtrados, 3)
    pagina_trabalhos = paginator.get_page(request.GET.get('page'))

    def url_pagina(numero):
        parametros = request.GET.copy()
        parametros['page'] = numero
        return '?' + parametros.urlencode()

    paginas = [
        {
            'numero': numero,
            'url': url_pagina(numero),
            'atual': numero == pagina_trabalhos.number,
        }
        for numero in paginator.page_range
    ]

    return render(
        request,
        template,
        {
            'trabalhos_recentes': pagina_trabalhos.object_list,
            'tipos_trabalho': tipos_trabalho,
            'estados_trabalho': estados_trabalho,
            'paginacao': {
                'total': paginator.count,
                'mostrados': pagina_trabalhos.end_index(),
                'paginas': paginas,
                'anterior_url': (
                    url_pagina(pagina_trabalhos.previous_page_number())
                    if pagina_trabalhos.has_previous()
                    else None
                ),
                'seguinte_url': (
                    url_pagina(pagina_trabalhos.next_page_number())
                    if pagina_trabalhos.has_next()
                    else None
                ),
            },
        }
    )


@requer_tipo(3)
def dashboard_cliente(request):
    return render(
        request,
        'laboratorio/dashboard/cliente/dashboard_cliente.html'
    )


@requer_tipo(1)
def encomendas_admin(request):
    return render(
        request,
        'laboratorio/dashboard/admin/encomendas.html'
    )

@requer_tipo(2)
def encomendas_colaborador(request):
    return render(
        request,
        'laboratorio/dashboard/colaborador/encomendas.html'
    )


# ==============================================================
# UTILIZADORES (administrador)
# ==============================================================

@requer_tipo(1)
def utilizadores_admin(request):

    tipo_atual = request.GET.get('tipo', 'clientes')
    pesquisa = request.GET.get('pesquisa', '').strip()

    erro_formulario = None
    abrir_modal = None
    dados_formulario = {}

    # CRIAR UTILIZADOR

    if request.method == 'POST':

        tipo = request.POST.get('tipo_utilizador', '').strip()

        dados_formulario = {
            'nome': request.POST.get('nome', '').strip(),
            'email': request.POST.get('email', '').strip(),
            'telefone': request.POST.get('telefone', '').strip(),
            'nif': request.POST.get('nif', '').strip(),
            'morada': request.POST.get('morada', '').strip(),
        }

        if tipo not in ('cliente', 'colaborador'):
            messages.error(request, 'Tipo de utilizador inválido.')
            return redirect('utilizadores_admin')

        abrir_modal = tipo
        tipo_atual = 'clientes' if tipo == 'cliente' else 'colaboradores'

        try:
            resposta = api(
                'POST', '/utilizadores/admin/', request,
                json={'tipo': tipo, **dados_formulario}
            )

            messages.success(
                request,
                'Utilizador criado com sucesso! '
                f"Palavra-passe temporária: {resposta['password_temporaria']}. "
                'Pede à pessoa para a alterar no primeiro acesso '
                '(menu "Alterar palavra-passe").'
            )

            return redirect(
                f'/dashboard/admin/utilizadores/?tipo={tipo_atual}'
            )

        except ApiError as erro:
            if erro.status == 401:
                return _sessao_invalida(request)
            erro_formulario = erro.detalhe

    # CONSULTAR UTILIZADORES

    tipo_atual = 'colaboradores' if tipo_atual == 'colaboradores' else 'clientes'

    painel = {'utilizadores': [], 'total_clientes': 0, 'total_colaboradores': 0}

    try:
        painel = api(
            'GET', '/utilizadores/painel/', request,
            params={'tipo': tipo_atual, 'pesquisa': pesquisa}
        )
    except ApiError as erro:
        if erro.status == 401:
            return _sessao_invalida(request)
        messages.error(request, erro.detalhe)

    return render(
        request,
        'laboratorio/dashboard/admin/utilizadores.html',
        {
            'tipo_atual': tipo_atual,
            'pesquisa': pesquisa,
            'utilizadores': painel['utilizadores'],
            'total_clientes': painel['total_clientes'],
            'total_colaboradores': painel['total_colaboradores'],

            # Dados dos formulários
            'erro_formulario': erro_formulario,
            'abrir_modal': abrir_modal,
            'dados_formulario': dados_formulario,
        }
    )


# ==============================================================
# NOTIFICAÇÕES (todos os perfis)
# ==============================================================

def _voltar_as_notificacoes(request):
    """Volta à lista, mantendo o filtro "não lidas" se estava ativo."""
    destino = reverse('notificacoes')

    if request.POST.get('filtro') == 'nao_lidas':
        destino += '?filtro=nao_lidas'

    return redirect(destino)


@requer_tipo(1, 2, 3)
def notificacoes(request):
    filtro = 'nao_lidas' if request.GET.get('filtro') == 'nao_lidas' else 'todas'
    lista = []

    try:
        lista = api(
            'GET', '/notificacoes/', request,
            params={'filtro': filtro}
        )

        # A API envia a data em texto; converte para o template a formatar.
        for notificacao in lista:
            if isinstance(notificacao.get('data'), str):
                notificacao['data'] = parse_datetime(notificacao['data'])

    except ApiError as erro:
        if erro.status == 401:
            return _sessao_invalida(request)
        messages.error(request, erro.detalhe)

    return render(
        request,
        'laboratorio/dashboard/notificacoes.html',
        {'notificacoes': lista, 'filtro': filtro}
    )


@requer_tipo(1, 2, 3)
@require_POST
def notificacao_ler(request, id):
    try:
        api('POST', f'/notificacoes/{id}/ler/', request)
    except ApiError as erro:
        if erro.status == 401:
            return _sessao_invalida(request)
        messages.error(request, erro.detalhe)

    return _voltar_as_notificacoes(request)


@requer_tipo(1, 2, 3)
@require_POST
def notificacoes_ler_todas(request):
    try:
        api('POST', '/notificacoes/ler_todas/', request)
    except ApiError as erro:
        if erro.status == 401:
            return _sessao_invalida(request)
        messages.error(request, erro.detalhe)

    return _voltar_as_notificacoes(request)


# ==============================================================
# ALTERAR PALAVRA-PASSE (todos os perfis)
# ==============================================================

@requer_tipo(1, 2, 3)
def alterar_password(request):
    pagina = 'laboratorio/dashboard/perfil.html'

    if request.method == 'POST':
        try:
            resposta = api(
                'POST', '/auth/alterar-password/', request,
                json={
                    'password_atual': request.POST.get('password_atual', ''),
                    'password_nova': request.POST.get('password_nova', ''),
                    'password_confirmar': request.POST.get('password_confirmar', ''),
                }
            )
        except ApiError as erro:
            if erro.status == 401:
                return _sessao_invalida(request)
            messages.error(request, erro.detalhe)
            return render(request, pagina, status=429 if erro.status == 429 else 200)

        # A API devolve um token novo: esta sessão continua e todas as outras
        # (outros dispositivos, ou um atacante) deixam de servir.
        request.session['token'] = resposta['token']
        request.session.cycle_key()

        messages.success(request, 'Palavra-passe alterada com sucesso.')
        return redirect('alterar_password')

    return render(request, pagina)