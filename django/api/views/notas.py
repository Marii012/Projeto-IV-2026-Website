from django.http import Http404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.permissions import AdministradorOuColaborador
from api.basedados import (
    atualizar_nota,
    eliminar_nota,
    inserir_nota,
    listar_notas,
    obter_nota,
)


@api_view(['GET'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def listar(request):

    dados = listar_notas()

    notas = []

    for nota in dados:
        notas.append({
            'id': nota[0],
            'texto': nota[1],
            'visivel_cliente': nota[2],
            'data': nota[3],
            'id_encomenda': nota[4],
            'id_execucao_etapa': nota[5],
            'id_autor': nota[6]
        })

    return Response({
        'notas': notas
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def obter(request, id):

    nota = obter_nota(id)

    if nota is None:
        raise Http404("Nota não encontrada.")

    dados = {
        'id': nota[0],
        'texto': nota[1],
        'visivel_cliente': nota[2],
        'data': nota[3],
        'id_encomenda': nota[4],
        'id_execucao_etapa': nota[5],
        'id_autor': nota[6]
    }

    return Response(dados)


@api_view(['POST'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def criar(request):

    dados = request.data

    try:
        if not dados.get('id_encomenda') and not dados.get('id_execucao_etapa'):
            return Response({
                'erro': 'É necessário associar a nota a uma encomenda ou execução.'
            }, status=400)

        inserir_nota(
            dados['texto'],
            dados.get('visivel_cliente', False),
            dados.get('id_encomenda'),
            dados.get('id_execucao_etapa'),
            request.user.id
        )

        return Response({
            'mensagem': 'Nota criada com sucesso.'
        }, status=201)

    except KeyError as erro:
        return Response({
            'erro': f'Campo obrigatório em falta: {erro}'
        }, status=400)

    except ValueError as erro:
        return Response({
            'erro': str(erro)
        }, status=400)


@api_view(['PUT'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def atualizar(request, id):

    dados = request.data

    nota = obter_nota(id)

    if nota is None:
        return Response({
            'erro': 'Nota não encontrada.'
        }, status=404)

    try:
        if not dados.get('id_encomenda') and not dados.get('id_execucao_etapa'):
            return Response({
                'erro': 'É necessário associar a nota a uma encomenda ou execução.'
            }, status=400)

        atualizar_nota(
            id,
            dados['texto'],
            dados.get('visivel_cliente', False),
            dados.get('id_encomenda'),
            dados.get('id_execucao_etapa'),
            request.user.id
        )

        return Response({
            'mensagem': 'Nota atualizada com sucesso.'
        }, status=200)

    except KeyError as erro:
        return Response({
            'erro': f'Campo obrigatório em falta: {erro}'
        }, status=400)

    except ValueError as erro:
        return Response({
            'erro': str(erro)
        }, status=400)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def eliminar(request, id):

    nota = obter_nota(id)

    if nota is None:
        return Response({
            'erro': 'Nota não encontrada.'
        }, status=404)

    eliminar_nota(id)

    return Response({
        'mensagem': 'Nota eliminada com sucesso.'
    }, status=200)
