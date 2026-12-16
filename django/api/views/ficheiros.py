from django.http import Http404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.permissions import AdministradorOuColaborador
from api.basedados import (
    atualizar_ficheiro,
    eliminar_ficheiro,
    inserir_ficheiro,
    listar_ficheiros,
    obter_ficheiro,
)


@api_view(['GET'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def listar(request):

    dados = listar_ficheiros()

    ficheiros = []

    for ficheiro in dados:
        ficheiros.append({
            'id': ficheiro[0],
            'caminho': ficheiro[1],
            'versao': ficheiro[2],
            'visivel_cliente': ficheiro[3],
            'data': ficheiro[4],
            'id_encomenda': ficheiro[5],
            'id_nota': ficheiro[6],
            'id_enviado_por': ficheiro[7],
            'id_tipo_ficheiro': ficheiro[8],
            'id_estado': ficheiro[9]
        })

    return Response({
        'ficheiros': ficheiros
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def obter(request, id):

    ficheiro = obter_ficheiro(id)

    if ficheiro is None:
        raise Http404("Ficheiro não encontrado.")

    dados = {
        'id': ficheiro[0],
        'caminho': ficheiro[1],
        'versao': ficheiro[2],
        'visivel_cliente': ficheiro[3],
        'data': ficheiro[4],
        'id_encomenda': ficheiro[5],
        'id_nota': ficheiro[6],
        'id_enviado_por': ficheiro[7],
        'id_tipo_ficheiro': ficheiro[8],
        'id_estado': ficheiro[9]
    }

    return Response(dados)


@api_view(['POST'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def criar(request):

    dados = request.data

    try:
        id = inserir_ficheiro(
            dados['caminho'],
            dados['versao'],
            dados.get('visivel_cliente', False),
            dados.get('id_encomenda'),
            dados.get('id_nota'),
            request.user.id,
            dados['id_tipo_ficheiro'],
            dados['id_estado']
        )

        return Response({
            'mensagem': 'Ficheiro criado com sucesso.'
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

    ficheiro = obter_ficheiro(id)

    if ficheiro is None:
        return Response({
            'erro': 'Ficheiro não encontrado.'
        }, status=404)

    try:
        atualizar_ficheiro(
            id,
            dados['caminho'],
            dados['versao'],
            dados.get('visivel_cliente', False),
            dados.get('id_encomenda'),
            dados.get('id_nota'),
            request.user.id,
            dados['id_tipo_ficheiro'],
            dados['id_estado']
        )

        return Response({
            'mensagem': 'Ficheiro atualizado com sucesso.'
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

    ficheiro = obter_ficheiro(id)

    if ficheiro is None:
        return Response({
            'erro': 'Ficheiro não encontrado.'
        }, status=404)

    eliminar_ficheiro(id)

    return Response({
        'mensagem': 'Ficheiro eliminado com sucesso.'
    }, status=200)
