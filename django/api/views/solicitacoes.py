from django.db import DatabaseError, transaction
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.basedados import (
    reabrir_trabalhos_da_solicitacao,
    notificar_nova_solicitacao,
    listar_solicitacoes,
    obter_solicitacao,
    listar_solicitacoes_cliente,
    obter_solicitacao_cliente,
    criar_solicitacao,
    decidir_solicitacao,
    listar_pedidos_solicitacoes,
    listar_trabalhos_da_encomenda,
    obter_encomenda_detalhe,
    obter_fase_encomenda,
    obter_id_cliente_por_utilizador,
    opcoes_solicitacao,
    solicitacao_pendente,
)
from api.permissions import ApenasAdministrador
# Listar solicitações
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def listar(request):

    if request.user.tipo_utilizador in [1, 2]:
        solicitacoes = listar_solicitacoes()

    elif request.user.tipo_utilizador == 3:
        solicitacoes = listar_solicitacoes_cliente(request.user.id)

    else:
        return Response(
            {'erro': 'Não tens permissões para realizar esta operação.'},
            status=403
        )

    dados = []

    for s in solicitacoes:
        dados.append({
            'id': s[0],
            'descricao': s[1],
            'data_pedido': s[2],
            'data_decisao': s[3],
            'id_encomenda': s[4],
            'id_solicitante': s[5],
            'id_decisor': s[6],
            'id_tipo_solicitacao': s[7],
            'id_motivo': s[8],
            'id_estado': s[9]
        })

    return Response(dados)


# Obter solicitação
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def obter(request, id):

    if request.user.tipo_utilizador in [1, 2]:
        solicitacao = obter_solicitacao(id)

    elif request.user.tipo_utilizador == 3:
        solicitacao = obter_solicitacao_cliente(id, request.user.id)

    else:
        return Response(
            {'erro': 'Não tens permissões para realizar esta operação.'},
            status=403
        )

    if solicitacao is None:
        return Response(
            {'erro': 'Solicitação não encontrada.'},
            status=404
        )

    dados = {
        'id': solicitacao[0],
        'descricao': solicitacao[1],
        'data_pedido': solicitacao[2],
        'data_decisao': solicitacao[3],
        'id_encomenda': solicitacao[4],
        'id_solicitante': solicitacao[5],
        'id_decisor': solicitacao[6],
        'id_tipo_solicitacao': solicitacao[7],
        'id_motivo': solicitacao[8],
        'id_estado': solicitacao[9]
    }

    return Response(dados)


# Criar solicitação
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def criar(request):

    if request.user.tipo_utilizador not in [1, 3]:
        return Response(
            {'erro': 'Não tens permissões para realizar esta operação.'},
            status=403
        )

    # A encomenda tem de existir e, para um cliente, ser dele; os trabalhos
    # indicados têm de pertencer a essa encomenda.
    id_encomenda = request.data.get('id_encomenda')
    encomenda = obter_encomenda_detalhe(id_encomenda) if isinstance(id_encomenda, int) else None
    if encomenda is None or (
        request.user.tipo_utilizador == 3
        and encomenda['id_cliente'] != obter_id_cliente_por_utilizador(request.user.id)
    ):
        return Response({'erro': 'Encomenda não encontrada.'}, status=404)

    # Reabertura: só quando a encomenda já está concluída (fase Entrega).
    tipos = opcoes_solicitacao()
    if (
        'reabertura' in tipos
        and request.data.get('id_tipo_solicitacao') == tipos['reabertura']['id_tipo']
        and obter_fase_encomenda(id_encomenda) != 'entrega'
    ):
        return Response({
            'erro': 'Só é possível pedir a reabertura de uma encomenda concluída (fase Entrega).'
        }, status=400)

    trabalhos = request.data.get('trabalhos', [])
    ids_da_encomenda = {t['id'] for t in listar_trabalhos_da_encomenda(id_encomenda)}
    if not isinstance(trabalhos, list) or not all(
        isinstance(t, int) and t in ids_da_encomenda for t in trabalhos
    ):
        return Response({'erro': 'Os trabalhos indicados não pertencem a esta encomenda.'}, status=400)

    try:
        id_solicitacao = criar_solicitacao(
            request.data.get('id_encomenda'),
            request.user.id,
            request.data.get('id_tipo_solicitacao'),
            request.data.get('id_motivo'),
            request.data.get('descricao'),
            request.data.get('trabalhos', [])
        )

        # Os administradores recebem uma notificação do novo pedido.
        notificar_nova_solicitacao(
            id_solicitacao, id_encomenda, request.user.id,
            request.data.get('id_tipo_solicitacao'),
            request.data.get('id_motivo'),
            request.data.get('descricao'),
        )

        return Response({
            'mensagem': 'Solicitação criada com sucesso.',
            'id_solicitacao': id_solicitacao
        }, status=201)

    except Exception as erro:
        return Response({'erro': str(erro)}, status=400)


# Decidir solicitação
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def decidir(request, id):

    if request.user.tipo_utilizador != 1:
        return Response(
            {'erro': 'Não tens permissões para realizar esta operação.'},
            status=403
        )

    try:
        with transaction.atomic():
            resultado = decidir_solicitacao(
                id,
                request.user.id,
                request.data.get('aprovar')
            )
            # Reabertura autorizada: os trabalhos voltam ao início.
            if request.data.get('aprovar') is True:
                reabrir_trabalhos_da_solicitacao(id)

        return Response({
            'mensagem': 'Solicitação decidida com sucesso.',
            'resultado': resultado
        })

    except Exception as erro:
        return Response({'erro': str(erro)}, status=400)


# Solicitações para a página Pedidos do admin
@api_view(['GET'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def painel(request):
    """?tipo=reabertura|cancelamentos  ?situacao=pendentes|autorizados|nao_autorizados|todos"""
    try:
        solicitacoes = listar_pedidos_solicitacoes(
            request.query_params.get('tipo', ''),
            request.query_params.get('situacao', 'pendentes')
        )
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)
    return Response({'solicitacoes': solicitacoes})


# Autorizar / não autorizar a partir da página Pedidos
@api_view(['POST'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def decidir_painel(request, id):
    aprovar = request.data.get('aprovar')
    if not isinstance(aprovar, bool):
        return Response({'erro': 'Indica se o pedido é autorizado (true/false).'}, status=400)

    if not solicitacao_pendente(id):
        return Response({'erro': 'Pedido não encontrado ou já decidido.'}, status=404)

    try:
        with transaction.atomic():
            decidir_solicitacao(id, request.user.id, aprovar)
            # Reabertura autorizada: os trabalhos voltam ao início.
            reabertos = reabrir_trabalhos_da_solicitacao(id) if aprovar else []
    except DatabaseError as erro:
        return Response({'erro': str(erro).split('\n')[0]}, status=400)
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)

    if reabertos:
        n = len(reabertos)
        mensagem = (f'Reabertura autorizada: {n} '
                    f"{'trabalho voltou' if n == 1 else 'trabalhos voltaram'} ao início.")
    else:
        mensagem = 'Pedido autorizado.' if aprovar else 'Pedido não autorizado.'

    return Response({'mensagem': mensagem})



# Tipos (reabertura/cancelamento) e motivos, para o formulário do pedido
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def opcoes(request):
    return Response(opcoes_solicitacao())
