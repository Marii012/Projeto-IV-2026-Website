from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.basedados import (
    contar_notificacoes_nao_lidas,
    listar_notificacoes_utilizador,
    marcar_notificacao_lida,
    marcar_todas_notificacoes_lidas,
)


# Cada utilizador só vê e altera as suas próprias notificações.
# As notificações são criadas pela base de dados (sp_notificar).

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def listar(request):
    """Query opcional: ?filtro=nao_lidas"""
    apenas_nao_lidas = request.query_params.get('filtro') == 'nao_lidas'

    linhas = listar_notificacoes_utilizador(request.user.id, apenas_nao_lidas)

    return Response([
        {
            'id': linha[0],
            'titulo': linha[1],
            'descricao': linha[2],
            'lida': linha[3],
            'data': linha[4],
            'id_encomenda': linha[5],
            'categoria': linha[6],
        }
        for linha in linhas
    ])


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def contar(request):
    return Response({
        'nao_lidas': contar_notificacoes_nao_lidas(request.user.id)
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def ler(request, id):
    if marcar_notificacao_lida(id, request.user.id) == 0:
        return Response({'erro': 'Notificação não encontrada.'}, status=404)

    return Response({'mensagem': 'Notificação marcada como lida.'})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def ler_todas(request):
    marcadas = marcar_todas_notificacoes_lidas(request.user.id)

    return Response({
        'mensagem': 'Notificações marcadas como lidas.',
        'marcadas': marcadas
    })
