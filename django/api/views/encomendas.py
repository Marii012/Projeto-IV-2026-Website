from django.db import DatabaseError, IntegrityError, transaction
from django.http import Http404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.basedados import (
    notificar_nova_encomenda,
    TIPO_ADMINISTRADOR,
    TIPO_CLIENTE,
    aprovar_encomenda,
    listar_pedidos_encomendas,
    contar_encomendas,
    criar_encomenda,
    entregar_encomenda,
    inserir_pedido_trabalho,
    listar_encomendas,
    listar_encomendas_painel,
    listar_estados_das_encomendas,
    obter_encomenda,
    obter_id_cliente_por_utilizador,
    obter_ou_criar_cliente_nao_registado,
    recusar_encomenda,
    listar_encomendas_resumo,
    listar_trabalhos_da_encomenda,
    obter_encomenda_detalhe,
)
from api.permissions import AdministradorOuColaborador, ApenasAdministrador


@api_view(['GET'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def listar(request):
    encomendas = listar_encomendas()

    resultado = []

    for encomenda in encomendas:
        resultado.append({
            'id': encomenda[0],
            'cliente_nome_avulso': encomenda[1],
            'morada_avulsa': encomenda[2],
            'medico_nome': encomenda[3],
            'paciente_idade': encomenda[4],
            'observacoes_cliente': encomenda[5],
            'motivo_standby': encomenda[6],
            'data_criacao': encomenda[7],
            'data_aceitacao': encomenda[8],
            'prazo_dias_uteis': encomenda[9],
            'data_limite': encomenda[10],
            'data_finalizacao': encomenda[11],
            'id_cliente': encomenda[12],
            'id_paciente': encomenda[13],
            'id_criado_por': encomenda[14],
            'id_aceite_por': encomenda[15],
            'id_estado': encomenda[16],
            'id_encomenda_origem': encomenda[17]
        })

    return Response(resultado)


@api_view(['GET'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def painel(request):
    """Lista de encomendas do site, com pesquisa (?pesquisa=) e filtro por
    estado (?estado=<id>)."""
    pesquisa = request.query_params.get('pesquisa', '').strip()[:100]
    # ?estado=producao|entrega (fase da encomenda)
    fase = request.query_params.get('estado', '').strip() or None

    return Response({
        'total': contar_encomendas(),
        'estados': listar_estados_das_encomendas(),
        'encomendas': listar_encomendas_painel(pesquisa, fase),
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def obter(request, id):
    encomenda = obter_encomenda(id)

    if encomenda is None:
        raise Http404('Encomenda não encontrada.')

    resultado = {
        'id': encomenda[0],
        'cliente_nome_avulso': encomenda[1],
        'morada_avulsa': encomenda[2],
        'medico_nome': encomenda[3],
        'paciente_idade': encomenda[4],
        'observacoes_cliente': encomenda[5],
        'motivo_standby': encomenda[6],
        'data_criacao': encomenda[7],
        'data_aceitacao': encomenda[8],
        'prazo_dias_uteis': encomenda[9],
        'data_limite': encomenda[10],
        'data_finalizacao': encomenda[11],
        'id_cliente': encomenda[12],
        'id_paciente': encomenda[13],
        'id_criado_por': encomenda[14],
        'id_aceite_por': encomenda[15],
        'id_estado': encomenda[16],
        'id_encomenda_origem': encomenda[17]
    }

    return Response(resultado)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def criar(request):
    dados = request.data

    try:
        trabalhos = dados['trabalhos']

        if not isinstance(trabalhos, list) or not trabalhos:
            raise ValueError('Adiciona pelo menos um trabalho à encomenda.')

        # Um cliente só pode criar encomendas para si próprio.
        if request.user.tipo_utilizador == TIPO_CLIENTE:
            id_cliente = obter_id_cliente_por_utilizador(request.user.id)

            if id_cliente is None:
                return Response({
                    'erro': 'O teu utilizador não está associado a nenhum cliente.'
                }, status=403)
        else:
            id_cliente = dados['id_cliente']

        validar_dados_encomenda(
            dados, trabalhos,
            validar_cliente=request.user.tipo_utilizador != TIPO_CLIENTE
        )

        cliente_nome_avulso = dados.get('cliente_nome_avulso')

        with transaction.atomic():

            # Cliente não registado: passa a ter um id de cliente (sem data de
            # aprovação nem utilizador), e a encomenda fica ligada a esse id.
            # Se a BD ainda não aceitar clientes sem conta (id_utilizador ou
            # nif NOT NULL, nif UNIQUE), a encomenda fica como antes: só com
            # o nome do cliente (cliente_nome_avulso).
            if not id_cliente and (cliente_nome_avulso or '').strip():
                try:
                    with transaction.atomic():
                        id_cliente = obter_ou_criar_cliente_nao_registado(
                            cliente_nome_avulso,
                            dados.get('cliente_nif'),
                            dados.get('cliente_telefone'),
                        )
                    cliente_nome_avulso = None
                except IntegrityError:
                    id_cliente = None

            id_encomenda = criar_encomenda(
                request.user.id,
                id_cliente,
                cliente_nome_avulso,
                dados.get('morada_avulsa'),
                dados['medico_nome'].strip(),
                dados['paciente_identificador'].strip(),
                dados['paciente_sexo'],
                int(dados['paciente_idade']),
                dados.get('observacoes')
            )

            for trabalho in trabalhos:
                inserir_pedido_trabalho(
                    trabalho.get('e_digital'),
                    trabalho.get('material_da_clinica'),
                    trabalho.get('material_desc'),
                    trabalho.get('material_qtd'),
                    trabalho.get('material_obs'),
                    trabalho.get('cor'),
                    trabalho.get('dentes'),
                    trabalho.get('data_proxima_consulta') or None,
                    id_encomenda,
                    # Opcional enquanto não existir a página dos serviços.
                    trabalho.get('id_tipo_trabalho'),
                    4,
                    trabalho.get('id_material')
                )

            # Criada pelo administrador: não passa pela avaliação, segue logo
            # para produção. Colaboradores e clientes esperam a aprovação
            # (página Pedidos) e só depois aparecem na lista de encomendas.
            data_limite = None
            if request.user.tipo_utilizador == TIPO_ADMINISTRADOR:
                data_limite = aprovar_encomenda(id_encomenda, request.user.id)

        # Fica à espera de aprovação: os administradores são notificados.
        if data_limite is None:
            notificar_nova_encomenda(id_encomenda, request.user.id, request.user.nome)

        return Response({
            'mensagem': 'Encomenda criada com sucesso.',
            'id': id_encomenda,
            'aprovada': data_limite is not None,
            'data_limite': data_limite,
        }, status=201)

    except KeyError as erro:
        return Response({
            'erro': f'O campo {erro.args[0]} é obrigatório.'
        }, status=400)

    except ValueError as erro:
        return Response({
            'erro': str(erro)
        }, status=400)

    except DatabaseError as erro:
        # Nada fica gravado (transação). A 1.ª linha é a mensagem da BD
        # (por exemplo, o RAISE EXCEPTION do sp_criar_encomenda).
        return Response({
            'erro': 'Não foi possível criar a encomenda: ' + str(erro).split('\n')[0]
        }, status=400)


SEXOS_PACIENTE = ('M', 'F', 'O')


def validar_dados_encomenda(dados, trabalhos, validar_cliente=True):
    """Confirma os dados da encomenda antes de os gravar.
    Levanta ValueError com a mensagem a mostrar."""
    if (validar_cliente and not dados.get('id_cliente')
            and not (dados.get('cliente_nome_avulso') or '').strip()):
        raise ValueError('Escolhe um cliente ou indica o nome do cliente não registado.')

    if not (dados.get('morada_avulsa') or '').strip():
        raise ValueError('Indica a morada da encomenda.')

    if not (dados.get('medico_nome') or '').strip():
        raise ValueError('Indica o nome do médico.')

    if not (dados.get('paciente_identificador') or '').strip():
        raise ValueError('Indica o nome do paciente.')

    if len(dados['paciente_identificador'].strip()) > 60:
        raise ValueError('O nome do paciente não pode ultrapassar 60 caracteres.')

    if dados.get('paciente_sexo') not in SEXOS_PACIENTE:
        raise ValueError('Escolhe o sexo do paciente.')

    try:
        idade = int(dados.get('paciente_idade'))
    except (TypeError, ValueError):
        raise ValueError('A idade do paciente tem de ser um número.')
    if not 0 <= idade <= 130:
        raise ValueError('A idade do paciente não é válida.')

    for i, trabalho in enumerate(trabalhos, start=1):
        if not isinstance(trabalho, dict):
            raise ValueError(f'O trabalho {i} não é válido.')
        if not (trabalho.get('dentes') or '').strip():
            raise ValueError(f'Escolhe os dentes do trabalho {i}.')
        # Regra da BD (ck_material_clinica): material da clínica tem de ser descrito.
        if trabalho.get('material_da_clinica') and not (trabalho.get('material_desc') or '').strip():
            raise ValueError(f'No trabalho {i} o material vem da clínica: descreve o material.')


@api_view(['POST'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def recusar(request, id):
    try:
        recusar_encomenda(id, request.user.id)

        return Response({
            'mensagem': 'Encomenda recusada com sucesso.'
        })

    except Exception:
        return Response({
            'erro': 'Não foi possível recusar a encomenda. Verifica se existe e se está em avaliação.'
        }, status=400)

@api_view(['POST'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def entregar(request, id):
    try:
        entregar_encomenda(id, request.user.id)

        return Response({
            'mensagem': 'Encomenda entregue com sucesso.'
        })

    except Exception:
        return Response({
            'erro': 'Não foi possível entregar a encomenda. Verifica se existe e se está concluída.'
        }, status=400)

@api_view(['POST'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def autorizar(request, id):
    """Aprova uma encomenda criada por um colaborador ou cliente. O prazo
    (dias úteis) é opcional: por omissão são 5, contados da data de criação."""
    prazo = request.data.get('prazo_dias_uteis')
    try:
        prazo = 5 if prazo in (None, '') else int(prazo)
        if not 1 <= prazo <= 365:
            raise ValueError
    except (TypeError, ValueError):
        return Response({
            'erro': 'Indica o prazo em dias úteis (número inteiro entre 1 e 365).'
        }, status=400)

    if obter_encomenda(id) is None:
        return Response({'erro': 'Encomenda não encontrada.'}, status=404)

    try:
        with transaction.atomic():
            data_limite = aprovar_encomenda(id, request.user.id, prazo)
    except DatabaseError as erro:
        # A 1.ª linha é a mensagem do RAISE EXCEPTION do procedimento.
        return Response({'erro': str(erro).split('\n')[0]}, status=400)

    return Response({
        'mensagem': 'Encomenda aprovada com sucesso.',
        'data_limite': data_limite,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def pendentes(request):
    """Encomendas de colaboradores e clientes (página Pedidos).
    ?situacao=pendentes (omissão) | autorizados | nao_autorizados | todos"""
    situacao = request.query_params.get('situacao', 'pendentes')
    return Response({'encomendas': listar_pedidos_encomendas(situacao)})


@api_view(['GET'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def resumo(request):
    """Encomendas com nomes (cliente, estado, tipos de trabalho) e o nº de trabalhos."""
    return Response(listar_encomendas_resumo())


@api_view(['GET'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def trabalhos_da_encomenda(request, id):
    """Os trabalhos de uma encomenda, com o nome do tipo e do estado."""
    if obter_encomenda(id) is None:
        raise Http404('Encomenda não encontrada.')

    return Response(listar_trabalhos_da_encomenda(id))

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def detalhe(request, id):
    """Encomenda com os trabalhos, para a página de detalhe (admin,
    colaboradores e o cliente dono da encomenda)."""
    encomenda = obter_encomenda_detalhe(id)
    if encomenda is None:
        return Response({'erro': 'Encomenda não encontrada.'}, status=404)

    # Um cliente só vê as suas encomendas.
    if request.user.tipo_utilizador == TIPO_CLIENTE:
        if encomenda['id_cliente'] != obter_id_cliente_por_utilizador(request.user.id):
            return Response({'erro': 'Encomenda não encontrada.'}, status=404)

    encomenda['trabalhos'] = listar_trabalhos_da_encomenda(id)
    return Response(encomenda)
