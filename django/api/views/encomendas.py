from django.db import transaction
from django.http import Http404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.basedados import (
    TIPO_CLIENTE,
    autorizar_encomenda,
    criar_encomenda,
    entregar_encomenda,
    inserir_pedido_trabalho,
    listar_encomendas,
    obter_encomenda,
    obter_id_cliente_por_utilizador,
    recusar_encomenda,
    listar_encomendas_resumo,
    listar_trabalhos_da_encomenda,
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

        with transaction.atomic():

            id_encomenda = criar_encomenda(
                request.user.id,
                id_cliente,
                dados.get('cliente_nome_avulso'),
                dados.get('morada_avulsa'),
                dados['medico_nome'],
                dados['paciente_identificador'],
                dados['paciente_sexo'],
                dados['paciente_idade'],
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
                    trabalho.get('data_proxima_consulta'),
                    id_encomenda,
                    trabalho['id_tipo_trabalho'],
                    4,
                    trabalho.get('id_material')
                )

        return Response({
            'mensagem': 'Encomenda criada com sucesso.',
            'id': id_encomenda
        }, status=201)

    except KeyError as erro:
        return Response({
            'erro': f'O campo {erro.args[0]} é obrigatório.'
        }, status=400)

    except ValueError as erro:
        return Response({
            'erro': str(erro)
        }, status=400)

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
    # O prazo em dias úteis é obrigatório (sp_aceitar_encomenda).
    try:
        prazo = int(request.data.get('prazo_dias_uteis'))

        if prazo < 1:
            raise ValueError

    except (TypeError, ValueError):
        return Response({
            'erro': 'Indica o prazo em dias úteis (número inteiro maior que 0).'
        }, status=400)

    try:
        autorizar_encomenda(id, request.user.id, prazo)

        return Response({
            'mensagem': 'Encomenda autorizada com sucesso.'
        })

    except Exception as erro:
        # A 1.ª linha é a mensagem do RAISE EXCEPTION do procedimento.
        return Response({'erro': str(erro).split('\n')[0]}, status=400)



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