import json
from datetime import datetime, timedelta
import re
from functools import wraps
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.messages import get_messages
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.views.decorators.http import require_POST

from laboratorio.api_client import ApiError, api

DASHBOARD_POR_TIPO = {
    1: 'dashboard_admin',
    2: 'dashboard_colaborador',
    3: 'dashboard_cliente',
}

# Ficheiros e fotos que se podem anexar a uma nota de uma só vez.
MAXIMO_ANEXOS_NOTA = 10
EXTENSOES_ANEXO_NOTA = (
    '.stl,.zip,.jpg,.jpeg,.png,.heic,.heif,.webp,.gif,'
    '.pdf,.obj,.ply,.dcm'
)

SEPARADORES_TRABALHO = ('informacao', 'ficheiros', 'notas')

ESTADOS_ETAPA = {
    'concluida': 'Concluída',
    'em_curso': 'Em curso',
    'disponivel': 'Disponível',
    'espera': 'Em espera',
    'bloqueada': 'Por iniciar',
}

DENTES_FDI = {
    str(q * 10 + n)
    for q in (1, 2, 3, 4)
    for n in range(1, 9)
}

EXTENSOES_PARA_VER = ('pdf', 'jpg', 'jpeg', 'png', 'webp', 'gif')

def _mensagens_login(request):
    """Devolve apenas mensagens relacionadas com a autenticação."""
    storage = get_messages(request)
    mensagens = []
    textos = set()

    for mensagem in storage:
        texto = str(mensagem)
        categorias = (mensagem.extra_tags or '').split()
        if 'login' in categorias and texto not in textos:
            textos.add(texto)
            mensagens.append(mensagem)

    storage.used = True
    return mensagens


def _sessao_invalida(request, mensagem='A tua sessão já não é válida. Entra novamente.'):
    request.session.flush()
    messages.error(request, mensagem, extra_tags='login')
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
            request.id_utilizador = eu.get('id')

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
            messages.error(request, erro.detalhe, extra_tags='login')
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
        messages.error(
            request,
            'Tipo de utilizador não reconhecido.',
            extra_tags='login',
        )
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
                'Pedido de registo enviado com sucesso! Aguarda a aprovação do administrador.',
                extra_tags='login',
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
    if request.method == 'POST' and request.POST.get('acao') == 'assumir':
        id_trabalho = request.POST.get('id_trabalho', '')
        id_etapa = request.POST.get('id_etapa', '')
        try:
            if not id_trabalho.isdigit():
                raise ApiError(400, 'Trabalho inválido.')
            if not id_etapa.isdigit():
                raise ApiError(400, 'Escolhe a etapa a assumir.')

            dados = {'id_etapa': int(id_etapa)}
            if request.POST.get('destino') == 'colaborador':
                id_colaborador = request.POST.get('id_colaborador', '')
                if not id_colaborador.isdigit():
                    raise ApiError(400, 'Escolhe o colaborador.')
                dados['id_colaborador'] = int(id_colaborador)

            api(
                'POST',
                f'/trabalhos/{id_trabalho}/assumir/',
                request,
                json=dados,
            )
            messages.success(request, 'Etapa assumida com sucesso.')
        except ApiError as erro:
            if erro.status == 401:
                return _sessao_invalida(request)
            messages.error(request, erro.detalhe)
        return redirect('dashboard_admin')

    try:
        trabalhos = api('GET', '/trabalhos/', request)
    except ApiError as erro:
        if erro.status == 401:
            return _sessao_invalida(request)
        messages.error(request, erro.detalhe)
        trabalhos = []

    try:
        painel_colaboradores = api(
            'GET',
            '/utilizadores/painel/',
            request,
            params={'tipo': 'colaboradores'},
        )
        colaboradores = [
            item for item in painel_colaboradores.get('utilizadores', [])
            if (item.get('estado') or '').lower() == 'ativo'
        ]
    except ApiError:
        colaboradores = []

    tipo = request.GET.get('tipo', '').strip()
    estado = request.GET.get('estado', '').strip()
    pesquisa = request.GET.get('q', '').strip().casefold()

    trabalhos_api = trabalhos if isinstance(trabalhos, list) else []
    tipos_disponiveis = sorted({
        str(item['id_tipo_trabalho'])
        for item in trabalhos_api
        if item.get('id_tipo_trabalho') is not None
    })
    estados_disponiveis = sorted({
        str(item['id_estado'])
        for item in trabalhos_api
        if item.get('id_estado') is not None
    })

    lista = []
    total_disponiveis = 0
    total_em_curso = 0
    total_em_espera = 0
    hoje = timezone.localdate()
    total_concluidas_hoje = 0

    for trabalho in trabalhos_api:
        if tipo and str(trabalho.get('id_tipo_trabalho', '')) != tipo:
            continue
        if estado and str(trabalho.get('id_estado', '')) != estado:
            continue

        try:
            detalhe = api('GET', f"/trabalhos/{trabalho['id']}/", request)
            encomenda = api(
                'GET',
                f"/encomendas/{trabalho['id_encomenda']}/detalhe/",
                request,
            )
        except ApiError:
            continue

        etapas = detalhe.get('etapas', [])
        etapas_disponiveis = [
            item for item in etapas
            if item.get('situacao') == 'disponivel'
        ]
        etapas_em_curso = [
            item for item in etapas
            if item.get('situacao') == 'em_curso'
        ]
        em_espera = 'espera' in (detalhe.get('estado') or '').lower()

        if etapas_disponiveis:
            total_disponiveis += 1
        if etapas_em_curso:
            total_em_curso += 1
        if em_espera:
            total_em_espera += 1

        texto = ' '.join(
            str(valor or '')
            for valor in (
                detalhe.get('id'),
                detalhe.get('tipo_trabalho'),
                detalhe.get('estado'),
                detalhe.get('dentes'),
                encomenda.get('cliente'),
                detalhe.get('medico'),
                encomenda.get('medico'),
            )
        ).casefold()
        if pesquisa and pesquisa not in texto:
            continue
        if not etapas_disponiveis:
            continue

        primeira = etapas_disponiveis[0]
        lista.append({
            'id': detalhe['id'],
            'url': reverse('trabalho_detalhe', args=[detalhe['id']]),
            'referencia': f"#TRB-{str(detalhe['id_encomenda']).zfill(3)}-{detalhe['id']:02d}",
            'estado': detalhe.get('estado') or '',
            'classe_estado': _classe_estado(detalhe.get('estado')),
            'descricao': detalhe.get('tipo_trabalho') or 'Serviço não indicado',
            'cliente': encomenda.get('cliente') or '—',
            'paciente': detalhe.get('paciente') or encomenda.get('paciente') or '—',
            'medico': detalhe.get('medico') or encomenda.get('medico') or '—',
            'situacao': 'em_espera' if em_espera else (
                'em_curso' if etapas_em_curso else 'disponivel'
            ),
            'rotulo_situacao': 'EM ESPERA' if em_espera else (
                'EM CURSO' if etapas_em_curso else 'ETAPA DISPONÍVEL'
            ),
            'etapa': {
                'numero': primeira.get('ordem') or 1,
                'designacao': primeira.get('designacao') or 'Etapa disponível',
            },
            'etapas': [
                {
                    'id': item['id'],
                    'numero': item.get('ordem') or 1,
                    'designacao': item.get('designacao') or '',
                }
                for item in etapas_disponiveis
            ],
            'etapas_json': json.dumps([
                {
                    'id': item['id'],
                    'numero': item.get('ordem') or 1,
                    'designacao': item.get('designacao') or '',
                }
                for item in etapas_disponiveis
            ]),
            'prazo': _data_curta(detalhe.get('prazo') or encomenda.get('data_limite')) or 'Sem prazo',
            'prioridade': '',
            'classe_prioridade': '',
        })

    try:
        execucoes = api('GET', '/execucoes/', request)
        if isinstance(execucoes, list):
            for execucao in execucoes:
                data_fim = execucao.get('data_fim')
                if not data_fim:
                    continue
                data_fim_obj = parse_datetime(data_fim)
                if data_fim_obj and timezone.is_naive(data_fim_obj):
                    data_fim_obj = timezone.make_aware(data_fim_obj)
                if data_fim_obj and timezone.localtime(data_fim_obj).date() == hoje:
                    total_concluidas_hoje += 1
    except ApiError:
        pass

    pedidos = []
    total_pedidos = 0
    try:
        contas = api('GET', '/utilizadores/pendentes/', request).get('contas', [])
        total_pedidos += len(contas)
        for conta in contas[:3]:
            pedidos.append({
                'referencia': f"CONTA-{conta['id']:04d}",
                'titulo': conta.get('nome') or 'Conta pendente',
                'subtitulo': conta.get('email') or 'A aguardar decisão',
                'url': reverse('utilizadores_admin'),
            })

        encomendas = api(
            'GET',
            '/encomendas/pendentes/',
            request,
            params={'situacao': 'pendentes'},
        ).get('encomendas', [])
        total_pedidos += len(encomendas)
        for encomenda in encomendas[:3]:
            pedidos.append({
                'referencia': encomenda.get('referencia') or f"ENC-{encomenda['id']:03d}",
                'titulo': encomenda.get('cliente') or 'Nova encomenda',
                'subtitulo': encomenda.get('estado') or 'A aguardar decisão',
                'url': reverse('encomenda_detalhe', args=[encomenda['id']]),
            })

        for separador in ('reabertura', 'cancelamentos'):
            solicitacoes = api(
                'GET',
                '/solicitacoes/painel/',
                request,
                params={'tipo': separador, 'situacao': 'pendentes'},
            ).get('solicitacoes', [])
            total_pedidos += len(solicitacoes)
            prefixo = 'REA' if separador == 'reabertura' else 'CAN'
            for solicitacao in solicitacoes[:2]:
                pedidos.append({
                    'referencia': f"{prefixo}-{solicitacao['id']:04d}",
                    'titulo': solicitacao.get('encomenda') or 'Pedido pendente',
                    'subtitulo': solicitacao.get('motivo') or 'A aguardar decisão',
                    'url': reverse('pedidos_admin'),
                })
    except ApiError as erro:
        if erro.status == 401:
            return _sessao_invalida(request)

    pedidos = pedidos[:5]

    paginator = Paginator(lista, 3)
    pagina = paginator.get_page(request.GET.get('page'))

    def url_pagina(numero):
        parametros = request.GET.copy()
        parametros['page'] = numero
        return '?' + parametros.urlencode()

    paginas = [
        {
            'numero': numero,
            'url': url_pagina(numero),
            'atual': numero == pagina.number,
        }
        for numero in paginator.page_range
    ]

    request.pedidos_pendentes = total_pedidos

    return render(
        request,
        'laboratorio/dashboard/admin/dashboard_admin.html',
        {
            'total_disponiveis': total_disponiveis,
            'total_em_curso': total_em_curso,
            'total_em_espera': total_em_espera,
            'total_concluidas_hoje': total_concluidas_hoje,
            'pedidos': pedidos,
            'total_pedidos': total_pedidos,
            'trabalhos': pagina.object_list,
            'tipos': tipos_disponiveis,
            'estados': estados_disponiveis,
            'prioridades': [],
            'filtros': {
                'tipo': tipo,
                'prioridade': '',
                'estado': estado,
                'q': request.GET.get('q', ''),
            },
            'colaboradores': colaboradores,
            'paginacao': {
                'total': paginator.count,
                'de': pagina.start_index(),
                'ate': pagina.end_index(),
                'paginas': paginas,
                'anterior_url': (
                    url_pagina(pagina.previous_page_number())
                    if pagina.has_previous()
                    else None
                ),
                'seguinte_url': (
                    url_pagina(pagina.next_page_number())
                    if pagina.has_next()
                    else None
                ),
            },
        },
    )


@requer_tipo(2)
def dashboard_colaborador(request):
    template = 'laboratorio/dashboard/colaborador/dashboard_colaborador.html'

    if request.method == 'POST' and request.POST.get('acao') == 'assumir':
        id_trabalho = request.POST.get('id_trabalho', '')
        try:
            if not id_trabalho.isdigit():
                raise ApiError(400, 'Trabalho inválido.')
            detalhe = api('GET', f'/trabalhos/{id_trabalho}/', request)
            etapa = next(
                (
                    item for item in detalhe.get('etapas', [])
                    if item.get('situacao') == 'disponivel'
                ),
                None,
            )
            if etapa is None:
                raise ApiError(400, 'Não há uma etapa disponível para assumir.')
            api(
                'POST',
                f'/trabalhos/{id_trabalho}/assumir/',
                request,
                json={'id_etapa': etapa['id']},
            )
            messages.success(request, f"Etapa {etapa['designacao']} assumida.")
        except ApiError as erro:
            if erro.status == 401:
                return _sessao_invalida(request)
            messages.error(request, erro.detalhe)
        return redirect('dashboard_colaborador')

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
    id_colaborador = getattr(request, 'id_utilizador', None)

    trabalhos_filtrados = []
    total_disponiveis = 0
    total_em_curso = 0
    total_em_espera = 0
    total_concluidas_hoje = 0
    hoje = timezone.localdate()
    for trabalho in trabalhos:
        if tipo and str(trabalho.get('id_tipo_trabalho', '')) != tipo:
            continue
        if estado and str(trabalho.get('id_estado', '')) != estado:
            continue

        try:
            detalhe = api('GET', f"/trabalhos/{trabalho['id']}/", request)
            encomenda = api(
                'GET',
                f"/encomendas/{trabalho['id_encomenda']}/detalhe/",
                request,
            )
        except ApiError:
            continue

        etapas = detalhe.get('etapas', [])
        etapa_disponivel = next(
            (item for item in etapas if item.get('situacao') == 'disponivel'),
            None,
        )
        etapas_em_curso = [
            item for item in etapas
            if item.get('situacao') == 'em_curso'
            and item.get('id_responsavel') == id_colaborador
        ]
        em_espera = 'espera' in (detalhe.get('estado') or '').lower()

        trabalho_enriquecido = {
            **trabalho,
            'tipo_trabalho': detalhe.get('tipo_trabalho') or 'Serviço não indicado',
            'estado': detalhe.get('estado') or '',
            'dentes': detalhe.get('dentes') or '',
            'prazo': (
                _data_curta(detalhe.get('prazo'))
                or _data_curta(encomenda.get('data_limite'))
                or 'Sem prazo'
            ),
            'cliente': encomenda.get('cliente') or '—',
            'medico': detalhe.get('medico') or encomenda.get('medico') or '—',
            'etapa_disponivel': etapa_disponivel,
        }

        if etapa_disponivel:
            total_disponiveis += 1
        if etapas_em_curso:
            total_em_curso += 1
        if em_espera:
            total_em_espera += 1

        texto_trabalho = ' '.join(
            str(trabalho_enriquecido.get(campo) or '')
            for campo in (
                'id', 'tipo_trabalho', 'estado', 'dentes',
                'prazo', 'cliente', 'medico', 'id_encomenda'
            )
        ).casefold()
        if pesquisa and pesquisa not in texto_trabalho:
            continue
        if etapa_disponivel:
            trabalhos_filtrados.append(trabalho_enriquecido)

    try:
        execucoes = api('GET', '/execucoes/', request)
        if isinstance(execucoes, list):
            for execucao in execucoes:
                if execucao.get('id_colaborador') != id_colaborador:
                    continue
                data_fim = execucao.get('data_fim')
                if data_fim:
                    data_fim_obj = parse_datetime(data_fim)
                    if data_fim_obj and timezone.is_naive(data_fim_obj):
                        data_fim_obj = timezone.make_aware(data_fim_obj)
                    if data_fim_obj and timezone.localtime(data_fim_obj).date() == hoje:
                        total_concluidas_hoje += 1
    except ApiError:
        pass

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
            'total_disponiveis': total_disponiveis,
            'total_em_curso': total_em_curso,
            'total_em_espera': total_em_espera,
            'total_concluidas_hoje': total_concluidas_hoje,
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
    encomendas = []
    erro_dashboard = ''
    totais = {
        'avaliacao': 0,
        'producao': 0,
        'entrega': 0,
    }

    try:
        trabalhos_cliente = api('GET', '/trabalhos/', request)
        if not isinstance(trabalhos_cliente, list):
            raise ApiError(502, 'A resposta dos trabalhos do cliente é inválida.')

        ids_encomendas = {
            int(trabalho['id_encomenda'])
            for trabalho in trabalhos_cliente
            if str(trabalho.get('id_encomenda', '')).isdigit()
        }

        for id_encomenda in ids_encomendas:
            encomenda = api(
                'GET',
                f'/encomendas/{id_encomenda}/detalhe/',
                request,
            )
            trabalhos = encomenda.pop('trabalhos', [])
            for trabalho in trabalhos:
                trabalho['passo'] = _passo_trabalho(trabalho.get('id_estado'))

            encomenda['passos'], _ = _passos_encomenda(encomenda, trabalhos)
            estado = (encomenda.get('estado') or '').lower()
            if 'recus' in estado or 'cancel' in estado:
                encomenda['fase'] = encomenda.get('estado') or 'Recusada'
                encomenda['classe_fase'] = 'recusada'
            elif not encomenda.get('data_aceitacao'):
                encomenda['fase'] = 'Avaliação'
                encomenda['classe_fase'] = 'avaliacao'
            elif (
                'entreg' in estado
                or 'conclu' in estado
                or encomenda['passos'][1]['situacao'] == 'feito'
            ):
                encomenda['fase'] = 'Entrega'
                encomenda['classe_fase'] = 'entrega'
            else:
                encomenda['fase'] = 'Em produção'
                encomenda['classe_fase'] = 'producao'

            if encomenda['classe_fase'] in totais:
                totais[encomenda['classe_fase']] += 1

            encomenda['prazo'] = (
                _data_curta(encomenda.get('data_limite')) or 'Sem prazo'
            )
            encomendas.append(encomenda)
    except ApiError as erro:
        if erro.status == 401:
            return _sessao_invalida(request)
        erro_dashboard = erro.detalhe

    encomendas.sort(
        key=lambda encomenda: (
            str(encomenda.get('data_criacao') or ''),
            encomenda.get('id') or 0,
        ),
        reverse=True,
    )

    return render(
        request,
        'laboratorio/dashboard/cliente/dashboard_cliente.html',
        {
            'encomendas_recentes': encomendas[:3],
            'total_avaliacao': totais['avaliacao'],
            'total_producao': totais['producao'],
            'total_entrega': totais['entrega'],
            'erro_dashboard': erro_dashboard,
        },
    )


MESES_CURTOS = [
    'Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun',
    'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez',
]


def _data_curta(valor):
    """Ex.: '2024-09-28' -> '28 Set 2024' (None -> None)."""
    data = _converter_data(valor)
    if not data:
        return None
    return f'{data.day:02d} {MESES_CURTOS[data.month - 1]} {data.year}'


def _classe_estado(descricao):
    """Escolhe a cor da etiqueta pela descrição do estado (vem da BD)."""
    texto = (descricao or '').lower()
    for parte, classe in (
        ('produ', 'producao'),
        ('entreg', 'entrega'),
        ('avalia', 'avaliacao'),
        ('recus', 'recusada'),
        ('cancel', 'recusada'),
        ('conclu', 'concluida'),
        ('espera', 'espera'),
        ('standby', 'espera'),
    ):
        if parte in texto:
            return classe
    return 'neutro'


def _encomenda_do_post(post):
    """Junta os campos do modal "Criar encomenda" no JSON que a API espera.
    Os trabalhos chegam como trabalho_<n>_<campo> (um <n> por cartão)."""
    cliente = post.get('id_cliente', '')
    nao_registado = cliente == 'avulso'

    def texto(nome):
        return (post.get(nome) or '').strip()

    numeros = sorted(
        {int(c.split('_')[1]) for c in post if re.fullmatch(r'trabalho_\d+_natureza', c)}
    )

    trabalhos = []
    for n in numeros:
        prefixo = f'trabalho_{n}_'
        natureza = texto(prefixo + 'natureza')
        servico = texto(prefixo + 'servico')
        trabalhos.append({
            'e_digital': natureza == 'digital',
            'material_da_clinica': texto(prefixo + 'origem') == 'clinica',
            'material_desc': (texto(prefixo + 'material') or None) if natureza == 'fisico' else None,
            'material_obs': (texto(prefixo + 'descricao') or None) if natureza == 'fisico' else None,
            'cor': texto(prefixo + 'cor') or None,
            'dentes': texto(prefixo + 'dentes'),
            'data_proxima_consulta': texto(prefixo + 'proxima_consulta') or None,
            'id_tipo_trabalho': int(servico) if servico.isdigit() else None,
        })

    return {
        'id_cliente': None if nao_registado or not cliente.isdigit() else int(cliente),
        'cliente_nome_avulso': texto('cliente_nome_avulso') if nao_registado else None,
        # Encomenda não tem id de morada: a morada escolhida (ou escrita) vai em texto.
        'morada_avulsa': texto('morada_avulsa') if nao_registado else texto('morada'),
        'medico_nome': texto('medico_nome'),
        'paciente_identificador': texto('paciente_identificador'),
        'paciente_sexo': texto('paciente_sexo'),
        'paciente_idade': texto('paciente_idade'),
        'trabalhos': trabalhos,
    }


@requer_tipo(1)
def encomendas_admin(request):

    # CRIAR ENCOMENDA (botão CONFIRMAR do modal). Os anexos ainda não são enviados.
    if request.method == 'POST' and request.POST.get('acao') == 'criar':
        try:
            resposta = api(
                'POST', '/encomendas/criar/', request,
                json=_encomenda_do_post(request.POST)
            )
            resposta = resposta or {}
            id_encomenda = str(resposta.get('id') or '')
            referencia = f' ENC-{id_encomenda.zfill(3)}' if id_encomenda.isdigit() else ''
            prazo = _data_curta(resposta.get('data_limite'))
            if resposta.get('aprovada'):
                messages.success(
                    request,
                    f'Encomenda{referencia} criada e enviada para produção'
                    + (f' (prazo: {prazo}).' if prazo else '.')
                )
            else:
                messages.success(request, f'Encomenda{referencia} criada. Aguarda aprovação.')
        except ApiError as erro:
            if erro.status == 401:
                return _sessao_invalida(request)
            messages.error(request, erro.detalhe)
        return redirect('encomendas_admin')

    pesquisa = request.GET.get('pesquisa', '').strip()
    estado_atual = request.GET.get('estado', '').strip()

    params = {}
    if pesquisa:
        params['pesquisa'] = pesquisa
    if estado_atual in ('producao', 'entrega'):
        params['estado'] = estado_atual
    else:
        estado_atual = ''

    try:
        dados = api('GET', '/encomendas/painel/', request, params=params)
    except ApiError as erro:
        messages.error(request, erro.detalhe)
        dados = {'total': 0, 'estados': [], 'encomendas': []}

    # Clientes ativos (com as moradas) para o modal "Criar encomenda".
    try:
        clientes_ativos = api('GET', '/clientes/ativos/', request)['clientes']
    except ApiError as erro:
        messages.error(request, erro.detalhe)
        clientes_ativos = []

    # Serviços ativos para a lista "Serviço" de cada trabalho.
    try:
        servicos_ativos = api('GET', '/servicos/', request, params={'ativos': '1'})['servicos']
    except ApiError as erro:
        messages.error(request, erro.detalhe)
        servicos_ativos = []

    # As moradas de cada cliente vão na própria opção da lista (data-moradas),
    # para o JS as mostrar logo que o cliente é escolhido.
    for cliente in clientes_ativos:
        cliente['moradas_json'] = json.dumps(cliente.get('moradas') or [])

    encomendas = dados['encomendas']
    for encomenda in encomendas:
        encomenda['prazo'] = _data_curta(encomenda['data_limite'])
        # Fase (Avaliação, Em produção ou Entrega), igual à da página de detalhe.
        encomenda['classe_estado'] = encomenda.get('fase') or _classe_estado(encomenda['estado'])

    return render(
        request,
        'laboratorio/dashboard/admin/encomendas.html',
        {
            'encomendas': encomendas,
            'total_encomendas': dados.get('total', len(encomendas)),
            'estados': dados['estados'],
            'pesquisa': pesquisa,
            'estado_atual': estado_atual,
            'clientes_ativos': clientes_ativos,
            'servicos_ativos': servicos_ativos,
        }
    )


# ==============================================================
# CONFIGURAÇÕES (ADMIN) — SERVIÇOS E ETAPAS
# ==============================================================

def _id_do_post(post, campo):
    valor = post.get(campo, '').strip()
    return int(valor) if valor.isdigit() else None


def _pedido_configuracoes(request, post):
    """Faz na API a ação pedida pelo formulário. Devolve (mensagem, id do serviço a mostrar)."""
    acao = post.get('acao')
    id_servico = _id_do_post(post, 'id_servico')
    id_etapa = _id_do_post(post, 'id_etapa')
    administrativa = post.get('tipo_etapa') == 'administrativa'

    if acao == 'criar_servico':
        resposta = api('POST', '/servicos/criar/', request, json={
            'descricao': post.get('descricao', ''),
            'detalhe': post.get('detalhe', ''),
        })
        return 'Serviço criado com sucesso.', resposta.get('id')

    if id_servico is None:
        raise ApiError(400, 'Serviço inválido.')

    if acao == 'editar_servico':
        api('PATCH', f'/servicos/{id_servico}/editar/', request, json={
            'descricao': post.get('descricao', ''),
            'detalhe': post.get('detalhe', ''),
            'ativo': post.get('ativo') == '1',
        })
        return 'Serviço alterado com sucesso.', id_servico

    if acao == 'eliminar_servico':
        api('DELETE', f'/servicos/{id_servico}/eliminar/', request)
        return 'Serviço eliminado com sucesso.', None

    if acao == 'criar_etapa':
        api('POST', f'/servicos/{id_servico}/etapas/criar/', request, json={
            'designacao': post.get('designacao', ''),
            'e_administrativa': administrativa,
        })
        return 'Etapa adicionada.', id_servico

    if id_etapa is None:
        raise ApiError(400, 'Etapa inválida.')

    if acao == 'editar_etapa':
        api('PATCH', f'/etapas/{id_etapa}/editar/', request, json={
            'designacao': post.get('designacao', ''),
            'e_administrativa': administrativa,
        })
        return 'Etapa alterada.', id_servico

    if acao == 'mover_etapa':
        api('POST', f'/etapas/{id_etapa}/mover/', request,
            json={'direcao': post.get('direcao')})
        return None, id_servico

    if acao == 'eliminar_etapa':
        api('DELETE', f'/etapas/{id_etapa}/eliminar/', request)
        return 'Etapa eliminada.', id_servico

    raise ApiError(400, 'Ação desconhecida.')


@requer_tipo(1)
def configuracoes_admin(request):

    if request.method == 'POST':
        id_servico = _id_do_post(request.POST, 'id_servico')
        try:
            mensagem, id_servico = _pedido_configuracoes(request, request.POST)
            if mensagem:
                messages.success(request, mensagem)
        except ApiError as erro:
            if erro.status == 401:
                return _sessao_invalida(request)
            messages.error(request, erro.detalhe)

        destino = reverse('configuracoes_admin')
        if id_servico:
            destino += '?' + urlencode({'servico': id_servico})
        return redirect(destino)

    try:
        servicos = api('GET', '/servicos/', request)['servicos']
    except ApiError as erro:
        messages.error(request, erro.detalhe)
        servicos = []

    # Serviço aberto à direita: o do endereço (?servico=) ou o primeiro.
    escolhido = request.GET.get('servico', '')
    servico_atual = next(
        (s for s in servicos if str(s['id']) == escolhido),
        servicos[0] if servicos else None
    )

    return render(
        request,
        'laboratorio/dashboard/admin/configuracoes.html',
        {
            'servicos': servicos,
            'servico_atual': servico_atual,
        }
    )


# ==============================================================
# PEDIDOS (ADMIN): contas, encomendas, reaberturas e cancelamentos
# à espera de uma decisão do administrador
# ==============================================================

SEPARADORES_PEDIDOS = [
    ('clientes', 'CLIENTES'),
    ('encomendas', 'ENCOMENDAS'),
    ('reabertura', 'REABERTURA'),
    ('cancelamentos', 'CANCELAMENTOS'),
]

SITUACOES_PEDIDOS = [
    ('pendentes', 'Pendentes'),
    ('autorizados', 'Autorizados'),
    ('nao_autorizados', 'Não autorizados'),
    ('todos', 'Todos'),
]

ETIQUETA_SITUACAO = {
    'pendente': 'PENDENTE',
    'autorizado': 'AUTORIZADO',
    'nao_autorizado': 'NÃO AUTORIZADO',
}


def _quando(valor):
    """'Hoje, 09:00', 'Ontem, 18:30' ou '28 Set 2024, 10:15'."""
    data = _converter_data(valor)
    if not data:
        return ''
    if not isinstance(data, datetime):
        return _data_curta(data)
    if timezone.is_aware(data):
        data = timezone.localtime(data)
    hoje = timezone.localdate()
    hora = data.strftime('%H:%M')
    if data.date() == hoje:
        return f'Hoje, {hora}'
    if data.date() == hoje - timedelta(days=1):
        return f'Ontem, {hora}'
    return f'{_data_curta(data.date())}, {hora}'


def _e_novo(valor):
    """Criado há menos de 24 horas."""
    data = _converter_data(valor)
    if not isinstance(data, datetime):
        return bool(data) and data == timezone.localdate()
    if timezone.is_naive(data):
        data = timezone.make_aware(data)
    return timezone.now() - data < timedelta(hours=24)


def _cartao_conta(conta):
    cliente = conta['tipo'] == 'cliente'
    detalhes = [conta.get('email') or '']
    extra = ' · '.join(
        texto for texto in (
            f"NIF {conta['nif']}" if conta.get('nif') else '',
            f"Tel. {conta['telefone']}" if conta.get('telefone') else '',
        ) if texto
    )
    if extra:
        detalhes.append(extra)
    return {
        'tipo': 'conta',
        'id': conta['id'],
        'referencia': f"{'CLI' if cliente else 'COL'}-{conta['id']:04d}",
        'situacao': conta['situacao'],
        'nova': _e_novo(conta.get('data_registo')),
        'titulo': f"{'Novo cliente registado' if cliente else 'Novo colaborador'} · {conta['nome']}",
        'subtitulo': ' · '.join(t for t in (conta['nome'], _quando(conta.get('data_registo'))) if t),
        'quem': 'Registo feito pelo próprio cliente' if cliente else 'Conta de colaborador por aprovar',
        'detalhes': detalhes,
    }


def _cartao_encomenda(encomenda):
    sexo = {'M': 'Masculino', 'F': 'Feminino', 'O': 'Outro'}.get(encomenda.get('paciente_sexo') or '', '')
    idade = encomenda.get('paciente_idade')
    paciente = encomenda.get('paciente') or '—'
    info_paciente = ', '.join(t for t in (sexo, f'{idade} anos' if idade is not None else '') if t)
    if info_paciente:
        paciente += f' ({info_paciente})'

    pecas = encomenda.get('pecas') or 0
    trabalhos = f"{pecas} {'peça' if pecas == 1 else 'peças'}"
    if encomenda.get('tipos'):
        trabalhos += f" · {encomenda['tipos']}"
    if encomenda['situacao'] == 'pendente' and encomenda.get('data_limite_prevista'):
        trabalhos += f" · Prazo se autorizada: {_data_curta(encomenda['data_limite_prevista'])}"

    criador = encomenda.get('criado_por') or '—'
    if encomenda.get('tipo_criador'):
        criador += f" ({encomenda['tipo_criador'].lower()})"

    return {
        'tipo': 'encomenda',
        'id': encomenda['id'],
        'referencia': encomenda['referencia'],
        'situacao': encomenda['situacao'],
        'nova': encomenda['situacao'] == 'pendente' and _e_novo(encomenda.get('data_criacao')),
        'titulo': f"Nova encomenda · {encomenda.get('cliente') or '—'}",
        'subtitulo': ' · '.join(t for t in (encomenda.get('criado_por'), _quando(encomenda.get('data_criacao'))) if t),
        'quem': f'Encomenda criada por {criador}',
        'detalhes': [
            f"Médico: {encomenda.get('medico') or '—'} · Paciente: {paciente}",
            trabalhos,
        ] + ([f"Morada: {encomenda['morada']}"] if encomenda.get('morada') else []),
    }


def _cartao_solicitacao(solicitacao, separador):
    reabertura = separador == 'reabertura'
    trabalhos = solicitacao.get('trabalhos') or 0
    resumo = ' · '.join(t for t in (
        solicitacao.get('cliente'),
        f"{trabalhos} {'trabalho' if trabalhos == 1 else 'trabalhos'}" if trabalhos else '',
    ) if t)
    return {
        'tipo': 'solicitacao',
        'id': solicitacao['id'],
        'referencia': f"{'REA' if reabertura else 'CAN'}-{solicitacao['id']:04d}",
        'situacao': solicitacao['situacao'],
        'nova': solicitacao['situacao'] == 'pendente' and _e_novo(solicitacao.get('data_pedido')),
        'titulo': f"{'Pedido de reabertura' if reabertura else 'Pedido de cancelamento'} · {solicitacao.get('encomenda') or '—'}",
        'subtitulo': ' · '.join(t for t in (solicitacao.get('solicitante'), _quando(solicitacao.get('data_pedido'))) if t),
        'quem': f"Motivo: {solicitacao.get('motivo') or 'não indicado'}",
        'detalhes': [t for t in (solicitacao.get('descricao'), resumo) if t],
    }


def _decidir_pedido(request, tipo, id_pedido, autorizar):
    """Chama a API para autorizar/não autorizar. Devolve a mensagem de sucesso."""
    if tipo == 'conta':
        api('POST', f'/utilizadores/{id_pedido}/decidir/', request, json={'aprovar': autorizar})
        return 'Conta aprovada.' if autorizar else 'Conta não autorizada.'

    if tipo == 'encomenda':
        referencia = f'ENC-{str(id_pedido).zfill(3)}'
        if autorizar:
            resposta = api('POST', f'/encomendas/{id_pedido}/autorizar/', request, json={}) or {}
            prazo = _data_curta(resposta.get('data_limite'))
            return (f'{referencia} autorizada e enviada para produção'
                    + (f' (prazo: {prazo}).' if prazo else '.'))
        api('POST', f'/encomendas/{id_pedido}/recusar/', request, json={})
        return f'{referencia} não autorizada.'

    if tipo == 'solicitacao':
        api('POST', f'/solicitacoes/{id_pedido}/decidir-painel/', request, json={'aprovar': autorizar})
        return 'Pedido autorizado.' if autorizar else 'Pedido não autorizado.'

    raise ApiError(400, 'Pedido inválido.')


@requer_tipo(1)
def pedidos_admin(request):
    fonte = request.POST if request.method == 'POST' else request.GET

    separadores = [chave for chave, _ in SEPARADORES_PEDIDOS]
    separador = fonte.get('separador', 'clientes')
    if separador not in separadores:
        separador = 'clientes'
    situacao = fonte.get('situacao', 'pendentes')
    if situacao not in dict(SITUACOES_PEDIDOS):
        situacao = 'pendentes'
    pesquisa = fonte.get('pesquisa', '').strip()

    def voltar():
        parametros = {'separador': separador, 'situacao': situacao}
        if pesquisa:
            parametros['pesquisa'] = pesquisa
        return redirect(reverse('pedidos_admin') + '?' + urlencode(parametros))

    if request.method == 'POST':
        acao = request.POST.get('acao')
        id_pedido = request.POST.get('id', '').strip()
        if acao not in ('autorizar', 'nao_autorizar') or not id_pedido.isdigit():
            messages.error(request, 'Pedido inválido.')
            return voltar()
        try:
            messages.success(request, _decidir_pedido(
                request, request.POST.get('tipo'), int(id_pedido), acao == 'autorizar'
            ))
        except ApiError as erro:
            if erro.status == 401:
                return _sessao_invalida(request)
            messages.error(request, erro.detalhe)
        return voltar()

    cartoes = []
    aviso = ''
    contagens_separadores = {
        'clientes': 0,
        'encomendas': 0,
        'reabertura': 0,
        'cancelamentos': 0,
    }
    try:
        contagens_separadores['clientes'] = len(
            api('GET', '/utilizadores/pendentes/', request).get('contas', [])
        )
        contagens_separadores['encomendas'] = len(
            api(
                'GET',
                '/encomendas/pendentes/',
                request,
                params={'situacao': 'pendentes'},
            ).get('encomendas', [])
        )
        contagens_separadores['reabertura'] = len(
            api(
                'GET',
                '/solicitacoes/painel/',
                request,
                params={'tipo': 'reabertura', 'situacao': 'pendentes'},
            ).get('solicitacoes', [])
        )
        contagens_separadores['cancelamentos'] = len(
            api(
                'GET',
                '/solicitacoes/painel/',
                request,
                params={'tipo': 'cancelamentos', 'situacao': 'pendentes'},
            ).get('solicitacoes', [])
        )

        if separador == 'clientes':
            if situacao in ('pendentes', 'todos'):
                contas = api('GET', '/utilizadores/pendentes/', request)['contas']
                cartoes = [_cartao_conta(conta) for conta in contas]
            else:
                aviso = 'As contas já decididas podem ser consultadas na página Utilizadores.'
        elif separador == 'encomendas':
            encomendas = api('GET', '/encomendas/pendentes/', request,
                             params={'situacao': situacao})['encomendas']
            cartoes = [_cartao_encomenda(encomenda) for encomenda in encomendas]
        else:
            tipo_solicitacao = (
                'cancelamentos'
                if separador == 'cancelamentos'
                else separador
            )
            solicitacoes = api('GET', '/solicitacoes/painel/', request,
                               params={'tipo': tipo_solicitacao, 'situacao': situacao})['solicitacoes']
            cartoes = [_cartao_solicitacao(s, separador) for s in solicitacoes]
    except ApiError as erro:
        if erro.status == 401:
            return _sessao_invalida(request)
        messages.error(request, erro.detalhe)

    if pesquisa:
        termo = pesquisa.casefold()
        cartoes = [
            cartao for cartao in cartoes
            if termo in ' '.join(
                [cartao['referencia'], cartao['titulo'], cartao['subtitulo'], cartao['quem']]
                + cartao['detalhes']
            ).casefold()
        ]

    for cartao in cartoes:
        cartao['etiqueta'] = ETIQUETA_SITUACAO.get(cartao['situacao'], '')

    request.pedidos_pendentes = sum(contagens_separadores.values())

    return render(
        request,
        'laboratorio/dashboard/admin/pedidos.html',
        {
            'pedidos': cartoes,
            'separadores': SEPARADORES_PEDIDOS,
            'separador': separador,
            'situacoes': SITUACOES_PEDIDOS,
            'situacao': situacao,
            'pesquisa': pesquisa,
            'aviso': aviso,
            'contagens_separadores': contagens_separadores,
        }
    )


# ==============================================================
# DETALHE DE UMA ENCOMENDA (página igual para todas as encomendas)
# ==============================================================

PASSOS_TRABALHO = ['Por iniciar', 'Em processamento', 'Em prova', 'Concluído']

SEXO_PACIENTE = {'M': 'Masculino', 'F': 'Feminino', 'O': 'Outro'}

LISTA_POR_TIPO = {
    1: 'encomendas_admin',
    2: 'encomendas_colaborador',
    3: 'dashboard_cliente',
}


def _passo_trabalho(id_estado):
    """Determina o passo da barra de progresso através do ID do estado."""
    estados = {
        5: 1,   # Por iniciar
        6: 2,   # Em processamento
        7: 2,   # Em espera
        8: 3,   # Em prova
        9: 5,   # Concluído
        10: 5,  # Entrega
    }

    return estados.get(id_estado, 1)


def _passos(nomes, atual):
    """[{'numero', 'nome', 'situacao': feito|atual|futuro}] para a barra de passos."""
    return [
        {
            'numero': numero,
            'nome': nome,
            'situacao': 'feito' if numero < atual else ('atual' if numero == atual else 'futuro'),
        }
        for numero, nome in enumerate(nomes, start=1)
    ]


def _passos_encomenda(encomenda, trabalhos):
    estado = (encomenda.get('estado') or '').lower()
    aceite = bool(encomenda.get('data_aceitacao'))
    entregue = 'entreg' in estado
    producao_feita = entregue or 'conclu' in estado or (
        bool(trabalhos) and all(t['passo'] == 5 for t in trabalhos)
    )
    data_fim = _data_curta(encomenda.get('data_finalizacao')) or ''

    if 'recus' in estado or 'cancel' in estado:
        avaliacao = {'situacao': 'recusado', 'nota': encomenda.get('estado') or 'Recusada'}
    elif aceite:
        avaliacao = {'situacao': 'feito', 'nota': _data_curta(encomenda['data_aceitacao'])}
    else:
        avaliacao = {'situacao': 'atual', 'nota': 'Aguarda aprovação'}

    if not aceite:
        producao = {'situacao': 'futuro', 'nota': ''}
    elif producao_feita:
        producao = {'situacao': 'feito', 'nota': data_fim if entregue else 'Concluída'}
    else:
        producao = {'situacao': 'atual', 'nota': 'Em curso'}

    if entregue:
        entrega = {'situacao': 'feito', 'nota': data_fim}
    elif aceite and producao_feita:
        entrega = {'situacao': 'atual', 'nota': 'Pronta para entrega'}
    else:
        entrega = {'situacao': 'futuro', 'nota': ''}

    passos = [
        {'nome': 'Avaliação', **avaliacao},
        {'nome': 'Em produção', **producao},
        {'nome': 'Entrega', **entrega},
    ]
    pode_entregar = aceite and producao_feita and not entregue
    return passos, pode_entregar


def _data_hora_curta(valor):
    """Ex.: '2026-12-10T09:35:00' -> '10/12 - 09:35'."""
    data = _converter_data(valor)
    if not data:
        return None
    if not isinstance(data, datetime):
        return data.strftime('%d/%m')
    if timezone.is_aware(data):
        data = timezone.localtime(data)
    return data.strftime('%d/%m - %H:%M')


def _etapas_do_trabalho(etapas, em_espera):
    """Prepara as etapas para a página."""
    fim_anterior = None

    for etapa in etapas:
        situacao = etapa.get('situacao') or 'bloqueada'

        quando = {
            'concluida': etapa.get('data_fim'),
            'em_curso': etapa.get('data_inicio'),
            'disponivel': fim_anterior,
        }.get(situacao)

        if situacao == 'em_curso' and em_espera:
            situacao = 'espera'

        etapa['classe'] = situacao
        etapa['estado'] = ESTADOS_ETAPA[situacao]
        etapa['dica'] = (
            ('Só depois de concluir as etapas anteriores'
             if etapa.get('e_administrativa')
             else f"Só depois de concluir {etapa.get('bloqueada_por')}")
            if etapa.get('situacao') == 'bloqueada' else ''
        )
        etapa['quando'] = _data_hora_curta(quando)
        etapa['tipo'] = (
            'Administrativa' if etapa.get('e_administrativa')
            else 'Produção'
        )
        etapa['pode_assumir'] = (
            etapa.get('situacao') == 'disponivel'
            or (em_espera and etapa.get('situacao') == 'em_curso')
        )
        etapa['motivo_bloqueio'] = {
            'concluida': 'concluída',
            'em_curso': 'em curso',
            'bloqueada': (
                'depois das etapas anteriores'
                if etapa.get('e_administrativa')
                else f"depois de {etapa.get('bloqueado_por')}"
            ),
        }.get(etapa.get('situacao'), '')

        fim_anterior = etapa.get('data_fim') or fim_anterior

    return etapas


def _dentes(texto):
    """Devolve apenas os números de dentes FDI válidos."""
    partes = {
        parte.strip()
        for parte in re.split(r'[,;\s]+', texto or '')
    }
    return sorted(partes & DENTES_FDI, key=int)


def _preparar_ficheiros(ficheiros, url_descarregar, url_ver=None):
    """Prepara nomes, datas e endereços dos ficheiros."""
    for ficheiro in ficheiros:
        caminho = ficheiro.get('caminho') or ''
        ficheiro['nome'] = (
            caminho.replace('\\', '/').rsplit('/', 1)[-1] or 'Ficheiro'
        )
        ficheiro['quando'] = _quando(ficheiro.get('data'))
        ficheiro['externo'] = caminho.startswith(('http://', 'https://'))
        ficheiro['url'] = (
            caminho if ficheiro['externo']
            else url_descarregar(ficheiro['id'])
        )

        extensao = (
            ficheiro['nome'].rsplit('.', 1)[-1].lower()
            if '.' in ficheiro['nome'] else ''
        )

        ficheiro['url_ver'] = (
            url_ver(ficheiro['id'])
            if url_ver and not ficheiro['externo']
            and extensao in EXTENSOES_PARA_VER
            else None
        )

        if not ficheiro.get('tipo'):
            ficheiro['tipo'] = {
                'zip': 'ZIP',
                'stl': 'STL',
                'pdf': 'PDF',
                'jpg': 'Fotografia',
                'jpeg': 'Fotografia',
                'png': 'Fotografia',
                'heic': 'Fotografia',
                'webp': 'Fotografia',
            }.get(extensao, 'Ficheiro')

    return ficheiros


@requer_tipo(1, 2, 3)
def encomenda_detalhe(request, id):
    tipo = request.session.get('tipo_utilizador_id')

    if request.method == 'POST':
        acao = request.POST.get('acao')
        try:
            if tipo == 1 and acao == 'entregar':
                api('POST', f'/encomendas/{id}/entregar/', request, json={})
                messages.success(request, 'Encomenda marcada como entregue.')

            # Pedido de reabertura ou de cancelamento (menu dos 3 pontos).
            elif tipo in (1, 3) and acao == 'solicitar':
                tipo_pedido = request.POST.get('tipo_pedido')
                opcoes = api('GET', '/solicitacoes/opcoes/', request)
                if tipo_pedido not in ('reabertura', 'cancelamento') or tipo_pedido not in opcoes:
                    raise ApiError(400, 'Este tipo de pedido não está configurado.')
                id_motivo = request.POST.get('id_motivo', '')
                trabalhos = [int(t) for t in request.POST.getlist('trabalhos') if t.isdigit()]
                if not trabalhos:
                    raise ApiError(400, 'Escolhe pelo menos um trabalho.')
                api('POST', '/solicitacoes/criar/', request, json={
                    'id_encomenda': id,
                    'id_tipo_solicitacao': opcoes[tipo_pedido]['id_tipo'],
                    'id_motivo': int(id_motivo) if id_motivo.isdigit() else None,
                    'descricao': request.POST.get('descricao', '').strip(),
                    'trabalhos': trabalhos,
                })
                nome = 'reabertura' if tipo_pedido == 'reabertura' else 'cancelamento'
                messages.success(
                    request,
                    f'Pedido de {nome} enviado. Aguarda a decisão do administrador.'
                )
        except ApiError as erro:
            if erro.status == 401:
                return _sessao_invalida(request)
            messages.error(request, erro.detalhe)
        return redirect('encomenda_detalhe', id=id)

    try:
        encomenda = api('GET', f'/encomendas/{id}/detalhe/', request)
    except ApiError as erro:
        if erro.status == 401:
            return _sessao_invalida(request)
        messages.error(request, erro.detalhe)
        return redirect(LISTA_POR_TIPO.get(tipo, 'entrar'))

    trabalhos = encomenda.pop('trabalhos', [])
    for numero, trabalho in enumerate(trabalhos, start=1):
        trabalho['referencia'] = f"#TRB-{str(encomenda['id']).zfill(3)}-{numero:02d}"
        trabalho['passo'] = _passo_trabalho(trabalho.get('id_estado'))
        trabalho['passos'] = _passos(PASSOS_TRABALHO, trabalho['passo'])
        trabalho['classe_estado'] = _classe_estado(trabalho.get('estado'))
        dentes = ', '.join(d.strip() for d in (trabalho.get('dentes') or '').split(',') if d.strip())
        trabalho['resumo'] = ' · '.join(
            parte for parte in (
                trabalho.get('material') or ('Digital' if trabalho.get('e_digital') else ''),
                dentes,
                f"Cor {trabalho['cor']}" if trabalho.get('cor') else '',
            ) if parte
        )

    passos, pode_entregar = _passos_encomenda(encomenda, trabalhos)

    # Tipos e motivos dos pedidos de reabertura/cancelamento (admin e cliente).
    opcoes_pedido = {}
    if tipo in (1, 3):
        try:
            opcoes_pedido = api('GET', '/solicitacoes/opcoes/', request)
        except ApiError:
            opcoes_pedido = {}

    idade = encomenda.get('paciente_idade')
    encomenda['paciente_info'] = ' · '.join(
        parte for parte in (
            f'{idade} anos' if idade is not None else '',
            SEXO_PACIENTE.get(encomenda.get('paciente_sexo') or '', ''),
        ) if parte
    )
    encomenda['prazo'] = _data_curta(encomenda.get('data_limite'))

    # Etiqueta do topo: a fase atual (a mesma que aparece na lista).
    classes_fase = {'Avaliação': 'avaliacao', 'Em produção': 'producao', 'Entrega': 'entrega'}
    if passos[0]['situacao'] == 'recusado':
        encomenda['fase'], encomenda['classe_fase'] = passos[0]['nota'], 'recusada'
    else:
        atual = next((p['nome'] for p in passos if p['situacao'] == 'atual'), 'Entrega')
        encomenda['fase'], encomenda['classe_fase'] = atual, classes_fase[atual]

    return render(
        request,
        'laboratorio/dashboard/encomenda_detalhe.html',
        {
            'encomenda': encomenda,
            'trabalhos': trabalhos,
            'passos': passos,
            'pode_entregar': tipo == 1 and pode_entregar,
            'e_admin': tipo == 1,
            'opcoes_pedido': opcoes_pedido,
            'url_voltar': reverse(LISTA_POR_TIPO.get(tipo, 'entrar')),
        }
    )
    

@requer_tipo(1, 2, 3)
def trabalho_detalhe(request, id):
    tipo = request.session.get('tipo_utilizador_id')
    e_laboratorio = tipo in (1, 2)

    if request.method == 'POST':
        acao = request.POST.get('acao')
        separador = 'notas' if acao == 'nota' else 'informacao'
        try:
            if not e_laboratorio:
                raise ApiError(403, 'Não tens permissões para alterar este trabalho.')

            if acao == 'nota':
                tipo_nota = request.POST.get('tipo_nota')
                if tipo_nota not in ('interna', 'externa'):
                    raise ApiError(400, 'Escolhe se a nota é interna ou externa.')
                anexos = request.FILES.getlist('anexos')
                if len(anexos) > MAXIMO_ANEXOS_NOTA:
                    raise ApiError(400, f'Uma nota pode levar no máximo {MAXIMO_ANEXOS_NOTA} ficheiros.')
                nota = api('POST', f'/trabalhos/{id}/notas/criar/', request, json={
                    'texto': request.POST.get('texto', '').strip(),
                    'visivel_cliente': tipo_nota == 'externa',
                })
                # A nota já ficou gravada: um anexo que falhe só dá aviso.
                erros = []
                for ficheiro in anexos:
                    try:
                        api('POST', f'/trabalhos/{id}/ficheiros/enviar/', request,
                            json={'categoria': 'ficheiros', 'id_nota': nota.get('id')},
                            ficheiros={'ficheiro': ficheiro})
                    except ApiError as erro:
                        erros.append(f'{ficheiro.name}: {erro.detalhe}')
                guardados = len(anexos) - len(erros)
                if guardados:
                    messages.success(request, f'Nota {tipo_nota} criada com {guardados} ficheiro'
                                              f'{"s" if guardados > 1 else ""}.')
                else:
                    messages.success(request, f'Nota {tipo_nota} criada.')
                if erros:
                    messages.warning(request, 'Alguns ficheiros da nota não foram guardados — '
                                              + '; '.join(erros))

            elif acao in ('assumir', 'espera', 'concluir_etapa', 'concluir_trabalho'):
                trabalho = api('GET', f'/trabalhos/{id}/', request)
                etapas = trabalho.get('etapas', [])
                escolhida = next(
                    (e for e in etapas if str(e['id']) == request.POST.get('id_etapa', '')), None
                )

                if acao == 'assumir':
                    if escolhida is None:
                        raise ApiError(400, 'Escolhe a etapa a assumir.')
                    # A API confirma a regra da ordem das etapas e que só o
                    # administrador encaminha (para um colaborador ativo).
                    dados = {'id_etapa': escolhida['id']}
                    if request.POST.get('destino') == 'colaborador':
                        id_colaborador = request.POST.get('id_colaborador', '')
                        if not id_colaborador.isdigit():
                            raise ApiError(400, 'Escolhe o colaborador para quem encaminhar a etapa.')
                        dados['id_colaborador'] = int(id_colaborador)
                    resposta = api('POST', f'/trabalhos/{id}/assumir/', request, json=dados)
                    if 'id_colaborador' in dados:
                        messages.success(request, (resposta or {}).get(
                            'mensagem', f'Etapa {escolhida["designacao"]} encaminhada.'))
                    else:
                        messages.success(request, f'Assumiste a etapa {escolhida["designacao"]}.')

                elif acao == 'espera':
                    motivo = request.POST.get('motivo', '').strip()
                    if not motivo:
                        raise ApiError(400, 'Indica o motivo da espera.')
                    api('POST', f'/trabalhos/{id}/espera/', request, json={'motivo': motivo})
                    messages.success(request, 'Trabalho colocado em espera.')

                elif acao == 'concluir_etapa':
                    if escolhida is None or escolhida.get('situacao') != 'em_curso':
                        raise ApiError(400, 'Só se pode concluir uma etapa que esteja em curso.')
                    # Concluir e encaminhar: a etapa seguinte fica logo para um
                    # colaborador (a API confirma a regra das etapas).
                    dados = {}
                    if request.POST.get('destino') == 'colaborador':
                        id_colaborador = request.POST.get('id_colaborador', '')
                        id_seguinte = request.POST.get('id_etapa_seguinte', '')
                        if not id_colaborador.isdigit():
                            raise ApiError(400, 'Escolhe o colaborador para quem encaminhar a etapa seguinte.')
                        if not id_seguinte.isdigit():
                            raise ApiError(400, 'Escolhe a etapa a encaminhar.')
                        dados = {'id_colaborador': int(id_colaborador),
                                 'id_etapa_seguinte': int(id_seguinte)}
                    resposta = api('POST', f'/execucoes/{escolhida["id_execucao"]}/finalizar/',
                                   request, json=dados)
                    if dados:
                        messages.success(request, f'Etapa {escolhida["designacao"]} concluída. '
                                         + (resposta or {}).get('mensagem', '').replace('Etapa concluída. ', ''))
                    else:
                        messages.success(request, f'Etapa {escolhida["designacao"]} concluída.')

                else:
                    # Conclui o trabalho todo: a API fecha também as etapas em curso.
                    api('POST', f'/trabalhos/{id}/concluir/', request, json={})
                    messages.success(request, 'Trabalho concluído.')
        except ApiError as erro:
            if erro.status == 401:
                return _sessao_invalida(request)
            messages.error(request, erro.detalhe)
        # Assumir a partir do painel do administrador: volta ao painel.
        if request.POST.get('voltar') == 'painel' and tipo == 1:
            return redirect('dashboard_admin')
        return redirect(f"{reverse('trabalho_detalhe', args=[id])}?separador={separador}")

    try:
        trabalho = api('GET', f'/trabalhos/{id}/', request)
    except ApiError as erro:
        if erro.status == 401:
            return _sessao_invalida(request)
        messages.error(request, erro.detalhe)
        return redirect(LISTA_POR_TIPO.get(tipo, 'entrar'))

    # O endpoint do trabalho não devolve o estado de aceitação da encomenda.
    # Usa o detalhe da encomenda já existente na API para mostrar as ações.
    trabalho['encomenda_aceite'] = False
    try:
        encomenda = api(
            'GET',
            f"/encomendas/{trabalho['id_encomenda']}/detalhe/",
            request,
        )
        trabalho['encomenda_aceite'] = bool(
            encomenda.get('data_aceitacao') or encomenda.get('aceite_por')
        )
    except ApiError:
        pass

    trabalho['referencia'] = f"#TRB-{str(trabalho['id_encomenda']).zfill(3)}"
    trabalho['classe_estado'] = _classe_estado(trabalho.get('estado'))
    passo = _passo_trabalho(trabalho.get('id_estado'))
    concluido = passo == 5
    em_espera = 'espera' in (trabalho.get('estado') or '').lower()

    etapas = _etapas_do_trabalho(trabalho.pop('etapas', []), em_espera)
    em_curso = [e for e in etapas if e.get('situacao') == 'em_curso']
    disponiveis = [e for e in etapas if e.get('situacao') == 'disponivel']
    assumiveis = [e for e in etapas if e['pode_assumir']]

    # Uma etapa em curso com outra pessoa (assumida ou encaminhada) põe o
    # trabalho no domínio dela: os outros, admin incluído, ficam com os botões
    # bloqueados até ela concluir a etapa. A API confirma o mesmo.
    eu = getattr(request, 'id_utilizador', None)
    minhas_em_curso = [e for e in em_curso if e.get('id_responsavel') in (None, eu)]
    de_outros = [e for e in em_curso
                 if e.get('id_responsavel') is not None and e.get('id_responsavel') != eu]
    com_outra_pessoa = (
        f"Este trabalho está com {de_outros[0].get('responsavel') or 'outra pessoa'} "
        f"(etapa {de_outros[0]['designacao']}): só essa pessoa lhe pode mexer até concluir a etapa."
        if de_outros else ''
    )

    # Caixa "Etapa atual": a primeira em curso ou, se não houver, a primeira disponível.
    atual = (em_curso or disponiveis or [None])[0]
    if atual:
        if em_espera:
            atual['descricao'] = 'Trabalho em espera'
        elif atual.get('situacao') == 'em_curso':
            atual['descricao'] = ' · '.join(
                parte for parte in (f"Em curso · {atual.get('responsavel') or 'Sem responsável'}",
                                    f"desde {atual['quando']}" if atual['quando'] else '') if parte
            )
        else:
            atual['descricao'] = 'Disponível para atribuição'
        outras = [e['designacao'] for e in (em_curso if atual in em_curso else disponiveis) if e is not atual]
        if outras:
            atual['outras'] = ('Também em curso: ' if atual in em_curso else 'Também disponível: ') + ', '.join(outras)

    dentes = _dentes(trabalho.get('dentes'))

    _preparar_ficheiros(
        trabalho.get('ficheiros', []),
        lambda id_ficheiro: reverse('descarregar_ficheiro', args=[trabalho['id'], id_ficheiro]),
        lambda id_ficheiro: reverse('ver_ficheiro', args=[trabalho['id'], id_ficheiro]),
    )

    for nota in trabalho.get('notas', []):
        nota['quando'] = _quando(nota.get('data'))
        _preparar_ficheiros(
            nota.get('ficheiros', []),
            lambda id_ficheiro: reverse('descarregar_ficheiro', args=[trabalho['id'], id_ficheiro]),
            lambda id_ficheiro: reverse('ver_ficheiro', args=[trabalho['id'], id_ficheiro]),
        )
        for ficheiro in nota.get('ficheiros', []):
            extensao = ficheiro['nome'].rsplit('.', 1)[-1].lower() if '.' in ficheiro['nome'] else ''
            ficheiro['e_foto'] = bool(ficheiro['url_ver']) and extensao in ('jpg', 'jpeg', 'png', 'webp', 'gif')

    pode_mexer = e_laboratorio and trabalho.get('encomenda_aceite') and not concluido
    separador = request.GET.get('separador')

    # Encaminhar: ao assumir só o administrador; ao concluir uma etapa, o
    # administrador e os colaboradores (a etapa seguinte vai para um colaborador).
    colaboradores = []
    if pode_mexer and not de_outros and ((tipo == 1 and assumiveis) or (minhas_em_curso and not em_espera)):
        try:
            colaboradores = api('GET', '/colaboradores/ativos/', request).get('colaboradores', [])
        except ApiError:
            colaboradores = []

    return render(
        request,
        'laboratorio/dashboard/trabalho_detalhe.html',
        {
            'trabalho': trabalho,
            'passos': _passos(PASSOS_TRABALHO, passo),
            'etapas': etapas,
            'atual': atual,
            'etapas_em_curso': minhas_em_curso,
            'ha_etapas_em_curso': bool(em_curso),
            'com_outra_pessoa': com_outra_pessoa,
            'etapas_assumiveis': assumiveis,
            'primeira_assumivel': assumiveis[0]['id'] if assumiveis else None,
            'nome_utilizador': getattr(request, 'nome_utilizador', '') or 'ti',
            'concluido': concluido,
            'em_espera': em_espera,
            'pode_mexer': pode_mexer,
            'pode_concluir_trabalho': pode_mexer and bool(etapas) and all(
                e.get('situacao') == 'concluida' for e in etapas),
            'etapas_por_concluir': sum(1 for e in etapas if e.get('situacao') != 'concluida'),
            # Etapas que podem vir a seguir (ainda não começadas), para encaminhar.
            'etapas_seguintes': [e for e in etapas if e.get('situacao') in ('disponivel', 'bloqueada')],
            'e_laboratorio': e_laboratorio,
            'extensoes_anexo_nota': EXTENSOES_ANEXO_NOTA,
            'maximo_anexos_nota': MAXIMO_ANEXOS_NOTA,
            'e_admin': tipo == 1,
            'colaboradores': colaboradores,
            'dentes': dentes,
            'informacao': [
                ('Tipo de trabalho', trabalho.get('tipo_trabalho')),
                ('Natureza', 'Digital' if trabalho.get('e_digital') else 'Físico'),
                ('Material', trabalho.get('material')),
                ('Origem do material', 'Clínica' if trabalho.get('material_da_clinica') else 'Laboratório'),
                ('Cor', trabalho.get('cor')),
                ('Próxima consulta', _data_curta(trabalho.get('data_proxima_consulta'))),
                ('Prazo de entrega', _data_curta(trabalho.get('prazo'))),
            ],
            'separador': separador if separador in SEPARADORES_TRABALHO else 'informacao',
            'url_voltar': reverse('encomenda_detalhe', args=[trabalho['id_encomenda']]),
        }
    )

@requer_tipo(2)
def encomendas_colaborador(request):
    pesquisa = request.GET.get('pesquisa', '').strip()
    estado_atual = request.GET.get('estado', '').strip()
    params = {}
    if pesquisa:
        params['pesquisa'] = pesquisa
    if estado_atual in ('producao', 'entrega'):
        params['estado'] = estado_atual
    else:
        estado_atual = ''

    try:
        dados = api('GET', '/encomendas/painel/', request, params=params)
    except ApiError as erro:
        if erro.status == 401:
            return _sessao_invalida(request)
        messages.error(request, erro.detalhe)
        dados = {'total': 0, 'estados': [], 'encomendas': []}

    encomendas = dados['encomendas']
    for encomenda in encomendas:
        encomenda['tipo_trabalho'] = encomenda.get('tipos') or '—'
        encomenda['quantidade'] = encomenda.get('pecas', 0)
        encomenda['prazo'] = _data_curta(encomenda.get('data_limite')) or '—'
        encomenda['classe_estado'] = (
            encomenda.get('fase') or _classe_estado(encomenda.get('estado'))
        )

    trabalhos_associados = []
    try:
        trabalhos = api('GET', '/trabalhos/', request)
        if isinstance(trabalhos, list):
            id_colaborador = getattr(request, 'id_utilizador', None)
            for trabalho in trabalhos:
                try:
                    detalhe = api(
                        'GET',
                        f"/trabalhos/{trabalho['id']}/",
                        request,
                    )
                except ApiError:
                    continue

                associado = any(
                    etapa.get('id_responsavel') == id_colaborador
                    for etapa in detalhe.get('etapas', [])
                )
                if not associado:
                    continue

                trabalhos_associados.append({
                    'id': detalhe['id'],
                    'id_encomenda': detalhe['id_encomenda'],
                    'referencia': f"#TRB-{str(detalhe['id_encomenda']).zfill(3)}-{detalhe['id']:02d}",
                    'tipo_trabalho': detalhe.get('tipo_trabalho') or 'Serviço não indicado',
                    'estado': detalhe.get('estado') or '',
                    'classe_estado': _classe_estado(detalhe.get('estado')),
                    'prazo': _data_curta(detalhe.get('prazo')) or 'Sem prazo',
                })
    except ApiError as erro:
        if erro.status == 401:
            return _sessao_invalida(request)

    return render(
        request,
        'laboratorio/dashboard/colaborador/encomendas.html',
        {
            'encomendas': encomendas,
            'trabalhos_associados': trabalhos_associados,
            'total_encomendas': dados['total'],
            'total_meus_trabalhos': len(trabalhos_associados),
            'estados': dados['estados'],
            'pesquisa': pesquisa,
            'estado_atual': estado_atual,
        }
    )

@requer_tipo(3)
def encomendas_cliente(request):
    return render(
        request,
        'laboratorio/dashboard/colaborador/encomendas.html'
    )

# ==============================================================
# UTILIZADORES (administrador)
# ==============================================================

def _converter_data(valor):
    """A API envia as datas em texto; converte para o template as formatar."""
    if not isinstance(valor, str):
        return valor
    return parse_datetime(valor) or parse_date(valor)


def _moradas_do_post(request):
    """Moradas do formulário de edição: [{'id': ..., 'morada': ...}].
    Cada linha traz o id da morada existente (vazio se for nova)."""
    ids = request.POST.getlist('morada_id[]')
    textos = request.POST.getlist('morada[]')
    moradas = []

    for i, texto in enumerate(textos):
        texto = texto.strip()
        if texto:
            moradas.append({
                'id': ids[i].strip() if i < len(ids) and ids[i].strip() else None,
                'morada': texto,
            })

    return moradas

@requer_tipo(1)
def utilizadores_admin(request):

    tipo_atual = request.GET.get('tipo', 'clientes')
    pesquisa = request.GET.get('pesquisa', '').strip()

    erro_formulario = None
    abrir_modal = None
    dados_formulario = {}
    moradas = []

    editar_id = request.GET.get('editar', '')
    editar_id = int(editar_id) if editar_id.isdigit() else None
    erro_edicao = None
    dados_edicao = None

    # EDITAR UTILIZADOR

    if request.method == 'POST' and request.POST.get('acao') == 'editar':

        id_edicao = request.POST.get('id_utilizador', '')
        tipo_atual = (
            'colaboradores'
            if request.POST.get('tipo_lista') == 'colaboradores'
            else 'clientes'
        )
        pesquisa = request.POST.get('pesquisa', '').strip()

        if not id_edicao.isdigit():
            messages.error(request, 'Utilizador inválido.')
            return redirect('utilizadores_admin')

        id_edicao = int(id_edicao)
        dados_edicao = request.POST

        try:
            api(
                'PUT', f'/utilizadores/{id_edicao}/editar/', request,
                json={
                    'nome': request.POST.get('nome', ''),
                    'email': request.POST.get('email', ''),
                    'id_estado': request.POST.get('id_estado', ''),
                    'telefone': request.POST.get('telefone', ''),
                    'nif': request.POST.get('nif', ''),
                    'cargo': request.POST.get('cargo', ''),
                    'moradas': _moradas_do_post(request),
                }
            )

            messages.success(request, 'Utilizador atualizado com sucesso.')

            parametros = {'tipo': tipo_atual}
            if pesquisa:
                parametros['pesquisa'] = pesquisa
            return redirect(f"{reverse('utilizadores_admin')}?{urlencode(parametros)}")

        except ApiError as erro:
            if erro.status == 401:
                return _sessao_invalida(request)
            if erro.status == 404:
                messages.error(request, erro.detalhe)
                return redirect('utilizadores_admin')
            # Erro de validação: volta a abrir o modal com o que foi escrito.
            erro_edicao = erro.detalhe
            editar_id = id_edicao

    # CRIAR UTILIZADOR

    if request.method == 'POST' and request.POST.get('acao') != 'editar':

        tipo = request.POST.get('tipo_utilizador', '').strip()

        dados_formulario = {
            'nome': request.POST.get('nome', '').strip(),
            'email': request.POST.get('email', '').strip(),
            'telefone': request.POST.get('telefone', '').strip(),
            'nif': request.POST.get('nif', '').strip(),
        }

        moradas = [
            morada.strip()
            for morada in request.POST.getlist('morada[]')
            if morada.strip()
        ]

        if tipo not in ('cliente', 'colaborador'):
            messages.error(request, 'Tipo de utilizador inválido.')
            return redirect('utilizadores_admin')

        abrir_modal = tipo
        tipo_atual = 'clientes' if tipo == 'cliente' else 'colaboradores'

        try:
            resposta = api(
                'POST', '/utilizadores/admin/', request,
                json={'tipo': tipo, **dados_formulario, 'moradas': moradas}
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

    # DETALHE DO UTILIZADOR A EDITAR (modal)

    utilizador_edicao = None

    if editar_id:
        try:
            utilizador_edicao = api(
                'GET', f'/utilizadores/{editar_id}/detalhe/', request
            )
        except ApiError as erro:
            if erro.status == 401:
                return _sessao_invalida(request)
            messages.error(request, erro.detalhe)

    if utilizador_edicao:
        utilizador_edicao['data_registo'] = _converter_data(
            utilizador_edicao.get('data_registo')
        )
        utilizador_edicao['data_aprovacao'] = _converter_data(
            utilizador_edicao.get('data_aprovacao')
        )

        # Depois de um erro, mostra o que a pessoa tinha escrito.
        if dados_edicao is not None:
            for campo in ('nome', 'email', 'telefone', 'nif', 'cargo'):
                if campo in dados_edicao:
                    utilizador_edicao[campo] = dados_edicao.get(campo, '')

            if dados_edicao.get('id_estado', '').isdigit():
                utilizador_edicao['id_estado'] = int(dados_edicao['id_estado'])

            if utilizador_edicao['tipo'] == 'cliente':
                utilizador_edicao['moradas'] = (
                    _moradas_do_post(request) or [{'id': '', 'morada': ''}]
                )

    return render(
        request,
        'laboratorio/dashboard/admin/utilizadores.html',
        {
            'utilizador_edicao': utilizador_edicao,
            'erro_edicao': erro_edicao,
            'tipo_atual': tipo_atual,
            'pesquisa': pesquisa,
            'utilizadores': painel['utilizadores'],
            'total_clientes': painel['total_clientes'],
            'total_colaboradores': painel['total_colaboradores'],

            # Dados dos formulários
            'erro_formulario': erro_formulario,
            'abrir_modal': abrir_modal,
            'dados_formulario': dados_formulario,
            'moradas_cliente': moradas or [''],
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
            notificacao['mensagem'] = notificacao.get('descricao', '')
            notificacao['tipo'] = notificacao.get('categoria', '')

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
        api('POST', '/notificacoes/ler-todas/', request)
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

        messages.success(
            request,
            'Palavra-passe alterada com sucesso.',
            extra_tags='login',
        )
        return redirect('alterar_password')

    return render(request, pagina)