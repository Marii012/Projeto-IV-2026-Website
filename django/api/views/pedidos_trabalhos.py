from django.db import DatabaseError, transaction
from django.http import FileResponse, Http404
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.permissions import AdministradorOuColaborador

from api.basedados import (
    TIPO_ADMINISTRADOR,
    TIPO_CLIENTE,
    assumir_etapa,
    listar_colaboradores_ativos,
    criar_nota_trabalho,
    guardar_ficheiro_trabalho,
    obter_ficheiro_para_descarregar,
    obter_id_cliente_por_utilizador,
    obter_trabalho_da_execucao,
    obter_trabalho_detalhe,
    painel_trabalhos,
    colocar_em_espera,
    colocar_em_prova,
    concluir_trabalho,
    finalizar_etapa,
    listar_pedidos_trabalho,
    listar_pedidos_trabalho_cliente,
    obter_pedido_trabalho,
    obter_pedido_trabalho_cliente,
)


def _situacao_no_painel(trabalho):
    """Em que situação está o trabalho no painel e qual a etapa a mostrar:
    em_espera, em_curso (alguém tem uma etapa), disponivel (há etapa para
    assumir), por_concluir (todas as etapas feitas) ou bloqueado."""
    etapas = trabalho['etapas']
    for numero, etapa in enumerate(etapas, start=1):
        etapa['numero'] = numero
    em_curso = [e for e in etapas if e['situacao'] == 'em_curso']
    disponiveis = [e for e in etapas if e['situacao'] == 'disponivel']

    if 'espera' in (trabalho.get('estado') or '').lower():
        return 'em_espera', (em_curso or disponiveis or [None])[0], em_curso
    if em_curso:
        return 'em_curso', em_curso[0], em_curso
    if disponiveis:
        return 'disponivel', disponiveis[0], disponiveis
    if etapas and all(e['situacao'] == 'concluida' for e in etapas):
        return 'por_concluir', None, []
    return 'bloqueado', None, []


@api_view(['GET'])
@permission_classes([AdministradorOuColaborador])
def painel(request):
    """Painel do laboratório: totais (disponíveis, em curso, em espera e
    etapas concluídas hoje) e os trabalhos ativos com a etapa a mostrar."""
    inicio_do_dia = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    trabalhos, concluidas_hoje = painel_trabalhos(inicio_do_dia)

    def etapa_resumo(etapa):
        if etapa is None:
            return None
        return {
            'id': etapa['id'],
            'designacao': etapa['designacao'],
            'numero': etapa['numero'],
            'responsavel': etapa.get('responsavel'),
            'id_responsavel': etapa.get('id_responsavel'),
            'data_inicio': etapa.get('data_inicio'),
        }

    resultado = []
    totais = {'disponiveis': 0, 'em_curso': 0, 'em_espera': 0, 'concluidas_hoje': concluidas_hoje}
    for trabalho in trabalhos:
        situacao, etapa, etapas_da_situacao = _situacao_no_painel(trabalho)
        if situacao == 'disponivel':
            totais['disponiveis'] += 1
        elif situacao in ('em_curso', 'em_espera'):
            totais[situacao] += 1
        resultado.append({
            'id': trabalho['id'],
            'id_encomenda': trabalho['id_encomenda'],
            'numero': trabalho['numero'],
            'id_tipo_trabalho': trabalho['id_tipo_trabalho'],
            'tipo_trabalho': trabalho['tipo_trabalho'],
            'estado': trabalho['estado'],
            'dentes': trabalho['dentes'],
            'cliente': trabalho['cliente'],
            'paciente': trabalho['paciente'],
            'medico': trabalho['medico'],
            'prazo': trabalho['prazo'],
            'situacao': situacao,
            'etapa': etapa_resumo(etapa),
            # As etapas que se podem escolher (disponíveis) ou que estão em curso.
            'etapas': [etapa_resumo(e) for e in etapas_da_situacao],
        })

    return Response({'totais': totais, 'trabalhos': resultado})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def listar(request):
    if request.user.tipo_utilizador == 3:
        trabalhos = listar_pedidos_trabalho_cliente(request.user.id)
    else:
        trabalhos = listar_pedidos_trabalho()

    resultado = []

    for trabalho in trabalhos:
        resultado.append({
            'id': trabalho[0],
            'e_digital': trabalho[1],
            'material_da_clinica': trabalho[2],
            'material_desc': trabalho[3],
            'material_qtd': trabalho[4],
            'material_obs': trabalho[5],
            'cor': trabalho[6],
            'dentes': trabalho[7],
            'data_proxima_consulta': trabalho[8],
            'id_encomenda': trabalho[9],
            'id_tipo_trabalho': trabalho[10],
            'id_estado': trabalho[11],
            'id_material': trabalho[12]
        })

    return Response(resultado)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def obter(request, id):
    if request.user.tipo_utilizador == 3:
        trabalho = obter_pedido_trabalho_cliente(id, request.user.id)
    else:
        trabalho = obter_pedido_trabalho(id)

    if trabalho is None:
        raise Http404('Trabalho não encontrado.')

    resultado = {
        'id': trabalho[0],
        'e_digital': trabalho[1],
        'material_da_clinica': trabalho[2],
        'material_desc': trabalho[3],
        'material_qtd': trabalho[4],
        'material_obs': trabalho[5],
        'cor': trabalho[6],
        'dentes': trabalho[7],
        'data_proxima_consulta': trabalho[8],
        'id_encomenda': trabalho[9],
        'id_tipo_trabalho': trabalho[10],
        'id_estado': trabalho[11],
        'id_material': trabalho[12]
    }

    return Response(resultado)

def _etapa_para_assumir(trabalho, id_etapa):
    """(etapa, None) se a etapa pode ser assumida agora; (etapa ou None, erro)
    se não pode. Regra: as administrativas seguem a ordem; as de produção
    podem ser feitas em qualquer ordem depois das administrativas anteriores."""
    etapa = next((e for e in trabalho['etapas'] if str(e['id']) == str(id_etapa)), None)
    em_espera = 'espera' in (trabalho.get('estado') or '').lower()
    if etapa is None:
        return None, 'Esta etapa não pertence ao serviço deste trabalho.'
    if etapa['situacao'] == 'concluida':
        return etapa, f"A etapa {etapa['designacao']} já está concluída."
    if etapa['situacao'] == 'em_curso' and not em_espera:
        return etapa, f"A etapa {etapa['designacao']} já foi assumida."
    if etapa['situacao'] == 'bloqueada':
        if etapa.get('e_administrativa'):
            motivo = ('é uma etapa administrativa, por isso primeiro é preciso concluir '
                      f"todas as etapas anteriores (falta {etapa['bloqueada_por']})")
        else:
            motivo = f"primeiro é preciso concluir a etapa administrativa {etapa['bloqueada_por']}"
        return etapa, f"A etapa {etapa['designacao']} ainda não pode começar: {motivo}."
    return etapa, None


def _etapas_de_outros(trabalho, id_utilizador):
    """Etapas em curso com outra pessoa. Enquanto houver alguma, o trabalho
    está no domínio dessa pessoa e os outros não lhe mexem (nem o admin)."""
    return [
        e for e in trabalho['etapas']
        if e['situacao'] == 'em_curso'
        and e.get('id_responsavel') is not None
        and e['id_responsavel'] != id_utilizador
    ]


def _erro_dominio(trabalho, id_utilizador):
    """Response 403 se o trabalho está com outra pessoa; None se não está."""
    outras = _etapas_de_outros(trabalho, id_utilizador)
    if not outras:
        return None
    etapa = outras[0]
    return Response({
        'erro': (f"O trabalho está com {etapa['responsavel']} (etapa {etapa['designacao']}): "
                 "só essa pessoa pode mexer-lhe até concluir a etapa.")
    }, status=403)


def _colaborador_ativo(id_colaborador):
    """O colaborador ativo com este id (dict com id e nome), ou None."""
    return next(
        (c for c in listar_colaboradores_ativos() if str(c['id']) == str(id_colaborador)),
        None
    )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def assumir(request, id):
    if request.user.tipo_utilizador not in [1, 2]:
        return Response(
            {'erro': 'Não tens permissões para assumir etapas.'},
            status=403
        )

    id_etapa = request.data.get('id_etapa')

    if not id_etapa:
        return Response(
            {'erro': 'É necessário indicar a etapa.'},
            status=400
        )

    # Regra das etapas: as administrativas seguem a ordem; as de produção
    # podem ser feitas em qualquer ordem depois das administrativas anteriores.
    trabalho = obter_trabalho_detalhe(id)
    if trabalho is None:
        return Response({'erro': 'Trabalho não encontrado.'}, status=404)

    bloqueio = _erro_dominio(trabalho, request.user.id)
    if bloqueio:
        return bloqueio

    etapa, erro = _etapa_para_assumir(trabalho, id_etapa)
    if erro:
        return Response({'erro': erro}, status=400)

    # Encaminhar: só o administrador pode atribuir a etapa a um colaborador
    # (ativo). Sem id_colaborador, a etapa fica para quem a assume.
    id_colaborador = request.data.get('id_colaborador')
    responsavel = request.user.id
    colaborador = None
    if id_colaborador not in (None, ''):
        if request.user.tipo_utilizador != TIPO_ADMINISTRADOR:
            return Response(
                {'erro': 'Só o administrador pode encaminhar etapas.'}, status=403
            )
        colaborador = _colaborador_ativo(id_colaborador)
        if colaborador is None:
            return Response(
                {'erro': 'Escolhe um colaborador ativo para encaminhar a etapa.'}, status=400
            )
        responsavel = colaborador['id']

    try:
        id_execucao = assumir_etapa(
            id,
            id_etapa,
            responsavel
        )

        return Response({
            'mensagem': (f"Etapa {etapa['designacao']} encaminhada para {colaborador['nome']}."
                         if colaborador else 'Etapa assumida com sucesso.'),
            'id_execucao': id_execucao
        })

    except Exception as erro:
        return Response({'erro': str(erro)}, status=400)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def espera(request, id):

    if request.user.tipo_utilizador not in [1, 2]:
        return Response(
            {'erro': 'Não tens permissões para colocar trabalhos em espera.'},
            status=403
        )

    motivo = request.data.get('motivo')

    if not motivo:
        return Response(
            {'erro': 'É necessário indicar o motivo da espera.'},
            status=400
        )

    trabalho = obter_trabalho_detalhe(id)
    if trabalho is None:
        return Response({'erro': 'Trabalho não encontrado.'}, status=404)
    bloqueio = _erro_dominio(trabalho, request.user.id)
    if bloqueio:
        return bloqueio

    try:
        colocar_em_espera(id, motivo, request.user.id)

        return Response({
            'mensagem': 'Trabalho colocado em espera com sucesso.'
        })

    except Exception as erro:
        return Response({'erro': str(erro)}, status=400)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def prova(request, id):
    if request.user.tipo_utilizador not in [1, 2]:
        return Response(
            {'erro': 'Não tens permissões para realizar esta operação.'},
            status=403
        )

    try:
        colocar_em_prova(id, request.user.id)
        return Response({'mensagem': 'Trabalho colocado em prova com sucesso.'})
    except Exception as erro:
        return Response({'erro': str(erro)}, status=400)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def finalizar(request, id):
    if request.user.tipo_utilizador not in [1, 2]:
        return Response(
            {'erro': 'Não tens permissões para realizar esta operação.'},
            status=403
        )

    # Encaminhar (administrador ou colaborador): ao concluir esta etapa, a
    # etapa seguinte escolhida fica logo atribuída a um colaborador ativo.
    id_colaborador = request.data.get('id_colaborador')
    colaborador = None
    if id_colaborador not in (None, ''):
        colaborador = _colaborador_ativo(id_colaborador)
        if colaborador is None:
            return Response(
                {'erro': 'Escolhe um colaborador ativo para encaminhar a etapa seguinte.'},
                status=400
            )
        if not request.data.get('id_etapa_seguinte'):
            return Response({'erro': 'Escolhe a etapa a encaminhar.'}, status=400)

    # Só quem tem a etapa em curso a pode concluir.
    id_trabalho = obter_trabalho_da_execucao(id)
    trabalho = obter_trabalho_detalhe(id_trabalho) if id_trabalho else None
    if trabalho is None:
        return Response({'erro': 'Etapa não encontrada.'}, status=404)
    etapa_atual = next((e for e in trabalho['etapas'] if e.get('id_execucao') == id), None)
    if (etapa_atual and etapa_atual.get('id_responsavel') is not None
            and etapa_atual['id_responsavel'] != request.user.id):
        return Response({
            'erro': (f"A etapa {etapa_atual['designacao']} está com {etapa_atual['responsavel']}: "
                     "só essa pessoa a pode concluir.")
        }, status=403)

    try:
        with transaction.atomic():
            finalizar_etapa(id, request.user.id)
            if colaborador is None:
                return Response({'mensagem': 'Etapa finalizada com sucesso.'})

            # A regra das etapas vê-se já com esta etapa concluída.
            trabalho = obter_trabalho_detalhe(id_trabalho)
            seguinte, erro = _etapa_para_assumir(trabalho, request.data['id_etapa_seguinte'])
            if erro:
                raise ValueError(erro)
            assumir_etapa(id_trabalho, seguinte['id'], colaborador['id'])

        return Response({
            'mensagem': (f"Etapa concluída. A etapa {seguinte['designacao']} "
                         f"foi encaminhada para {colaborador['nome']}.")
        })
    except Exception as erro:
        # Nada fica gravado: nem a conclusão nem o encaminhamento.
        return Response({'erro': str(erro)}, status=400)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def concluir(request, id):
    if request.user.tipo_utilizador not in [1, 2]:
        return Response(
            {'erro': 'Não tens permissões para realizar esta operação.'},
            status=403
        )

    trabalho = obter_trabalho_detalhe(id)
    if trabalho is None:
        return Response({'erro': 'Trabalho não encontrado.'}, status=404)
    bloqueio = _erro_dominio(trabalho, request.user.id)
    if bloqueio:
        return bloqueio

    try:
        # O trabalho fica concluído como um todo: as etapas que estão em curso
        # são concluídas antes (tudo ou nada).
        with transaction.atomic():
            for etapa in trabalho['etapas']:
                if etapa['situacao'] == 'em_curso' and etapa.get('id_execucao'):
                    finalizar_etapa(etapa['id_execucao'], request.user.id)
            concluir_trabalho(id, request.user.id)
        return Response({'mensagem': 'Trabalho concluído com sucesso.'})
    except Exception as erro:
        return Response({'erro': str(erro)}, status=400)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def detalhe(request, id):
    """Trabalho com as etapas, as notas e os ficheiros, para a página do
    trabalho (admin, colaboradores e o cliente dono da encomenda)."""
    trabalho = obter_trabalho_detalhe(id)
    if trabalho is None:
        return Response({'erro': 'Trabalho não encontrado.'}, status=404)

    # O cliente só vê os trabalhos das suas encomendas, e só o que é para ele.
    if request.user.tipo_utilizador == TIPO_CLIENTE:
        if trabalho['id_cliente'] != obter_id_cliente_por_utilizador(request.user.id):
            return Response({'erro': 'Trabalho não encontrado.'}, status=404)
        trabalho['notas'] = [n for n in trabalho['notas'] if n['visivel_cliente']]
        for nota in trabalho['notas']:
            nota['ficheiros'] = [f for f in nota.get('ficheiros', []) if f['visivel_cliente']]
        trabalho['ficheiros'] = [f for f in trabalho['ficheiros'] if f['visivel_cliente']]
        for etapa in trabalho['etapas']:
            etapa.pop('id_responsavel', None)

    return Response(trabalho)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def criar_nota(request, id):
    """Nota interna (só o laboratório vê) ou externa (o cliente também vê)."""
    if request.user.tipo_utilizador not in [1, 2]:
        return Response(
            {'erro': 'Não tens permissões para criar notas.'},
            status=403
        )

    visivel = request.data.get('visivel_cliente')
    if not isinstance(visivel, bool):
        return Response({'erro': 'Indica se a nota é interna ou externa.'}, status=400)

    try:
        id_nota = criar_nota_trabalho(id, request.data.get('texto'), visivel, request.user.id)
    except LookupError as erro:
        return Response({'erro': str(erro)}, status=404)
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)
    except DatabaseError as erro:
        # A 1.ª linha é a mensagem da BD (por exemplo, uma regra da tabela nota).
        return Response({
            'erro': 'Não foi possível criar a nota: ' + str(erro).split('\n')[0]
        }, status=400)

    return Response({'mensagem': 'Nota criada com sucesso.', 'id': id_nota}, status=201)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser])     # só esta rota recebe ficheiros (o resto da API é JSON)
def enviar_ficheiro(request, id):
    """Anexo de um trabalho (do criar encomenda): grava o ficheiro e regista-o
    na tabela ficheiro. Admin e colaboradores; o cliente só nos seus trabalhos."""
    trabalho = obter_trabalho_detalhe(id)
    if trabalho is None:
        return Response({'erro': 'Trabalho não encontrado.'}, status=404)

    if request.user.tipo_utilizador == TIPO_CLIENTE:
        if trabalho['id_cliente'] != obter_id_cliente_por_utilizador(request.user.id):
            return Response({'erro': 'Trabalho não encontrado.'}, status=404)
    elif request.user.tipo_utilizador not in [1, 2]:
        return Response({'erro': 'Não tens permissões para anexar ficheiros.'}, status=403)

    ficheiro = request.FILES.get('ficheiro')
    if ficheiro is None:
        return Response({'erro': 'Escolhe o ficheiro a anexar.'}, status=400)

    # Anexo de uma nota: só o laboratório (quem cria as notas).
    id_nota = request.data.get('id_nota') or None
    if id_nota is not None:
        if request.user.tipo_utilizador not in [1, 2]:
            return Response({'erro': 'Não tens permissões para anexar ficheiros a notas.'}, status=403)
        try:
            id_nota = int(id_nota)
        except (TypeError, ValueError):
            return Response({'erro': 'Nota inválida.'}, status=400)

    try:
        id_ficheiro = guardar_ficheiro_trabalho(
            id, ficheiro, request.data.get('categoria', 'ficheiros'), request.user.id,
            id_nota=id_nota,
        )
    except LookupError as erro:
        return Response({'erro': str(erro)}, status=404)
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)
    except DatabaseError as erro:
        return Response({
            'erro': 'Não foi possível guardar o ficheiro: ' + str(erro).split('\n')[0]
        }, status=400)

    return Response({'mensagem': 'Ficheiro guardado.', 'id': id_ficheiro}, status=201)


# Tipos que o browser pode abrir para ver (?ver=1). Os outros (STL, ZIP,
# HEIC...) são sempre descarregados.
TIPOS_PARA_VER = {
    '.pdf': 'application/pdf',
    '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
    '.png': 'image/png', '.webp': 'image/webp', '.gif': 'image/gif',
}


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def descarregar_ficheiro(request, id):
    """Devolve o conteúdo de um ficheiro. O cliente só descarrega os ficheiros
    das suas encomendas que estão visíveis para ele. Com ?ver=1, PDF e imagens
    abrem no browser em vez de serem descarregados."""
    ficheiro = obter_ficheiro_para_descarregar(id)
    nao_encontrado = Response({'erro': 'Ficheiro não encontrado.'}, status=404)
    if ficheiro is None:
        return nao_encontrado

    if request.user.tipo_utilizador == TIPO_CLIENTE:
        if (not ficheiro['visivel_cliente']
                or ficheiro['id_cliente'] != obter_id_cliente_por_utilizador(request.user.id)):
            return nao_encontrado

    if ficheiro['caminho_disco'] is None:
        return Response({'erro': 'O ficheiro já não está disponível no servidor.'}, status=404)

    extensao = ficheiro['caminho_disco'].suffix.lower()
    ver = request.query_params.get('ver') == '1' and extensao in TIPOS_PARA_VER
    resposta = FileResponse(
        open(ficheiro['caminho_disco'], 'rb'),
        as_attachment=not ver,
        filename=ficheiro['nome'],
        content_type=TIPOS_PARA_VER[extensao] if ver else None,
    )
    resposta['X-Content-Type-Options'] = 'nosniff'
    return resposta
