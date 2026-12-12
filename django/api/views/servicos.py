"""Serviços (tipo_trabalho) e as suas etapas — página Configurações do admin."""
from django.db import DatabaseError, IntegrityError, transaction
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.permissions import ApenasAdministrador
from api.basedados import (
    adicionar_etapa_servico,
    criar_servico,
    editar_etapa_servico,
    editar_servico,
    eliminar_etapa_servico,
    eliminar_servico,
    listar_servicos_com_etapas,
    mover_etapa_servico,
)


def _texto(dados, campo, obrigatorio=True):
    valor = dados.get(campo)
    if valor is None:
        if obrigatorio:
            raise ValueError(f'O campo {campo} é obrigatório.')
        return None
    if not isinstance(valor, str):
        raise ValueError(f'O campo {campo} não é válido.')
    valor = valor.strip()
    return valor or (None if not obrigatorio else '')


def _booleano(dados, campo, omissao=False):
    valor = dados.get(campo, omissao)
    if not isinstance(valor, bool):
        raise ValueError(f'O campo {campo} não é válido.')
    return valor


def _erro_bd(erro, acao):
    return Response({
        'erro': f'Não foi possível {acao}: ' + str(erro).split('\n')[0]
    }, status=400)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def listar(request):
    """Todos os serviços com as etapas. Com ?ativos=1 só os ativos
    (é o que aparece na lista de serviços ao criar uma encomenda)."""
    apenas_ativos = request.query_params.get('ativos') == '1'
    return Response({'servicos': listar_servicos_com_etapas(apenas_ativos)})


@api_view(['POST'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def criar(request):
    try:
        descricao = _texto(request.data, 'descricao')
        detalhe = _texto(request.data, 'detalhe', obrigatorio=False)
        with transaction.atomic():
            id_servico = criar_servico(descricao, detalhe)
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)
    except DatabaseError as erro:
        return _erro_bd(erro, 'criar o serviço')

    return Response({'mensagem': 'Serviço criado com sucesso.', 'id': id_servico}, status=201)


@api_view(['PATCH'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def editar(request, id):
    try:
        descricao = _texto(request.data, 'descricao')
        detalhe = _texto(request.data, 'detalhe', obrigatorio=False)
        ativo = _booleano(request.data, 'ativo', omissao=True)
        with transaction.atomic():
            existe = editar_servico(id, descricao, detalhe, ativo)
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)
    except DatabaseError as erro:
        return _erro_bd(erro, 'alterar o serviço')

    if not existe:
        return Response({'erro': 'Serviço não encontrado.'}, status=404)
    return Response({'mensagem': 'Serviço alterado com sucesso.'})


@api_view(['DELETE'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def eliminar(request, id):
    try:
        with transaction.atomic():
            existe = eliminar_servico(id)
    except IntegrityError:
        return Response({
            'erro': 'Este serviço já foi usado em encomendas e não pode ser eliminado. '
                    'Podes desativá-lo para deixar de aparecer nas novas encomendas.'
        }, status=409)
    except DatabaseError as erro:
        return _erro_bd(erro, 'eliminar o serviço')

    if not existe:
        return Response({'erro': 'Serviço não encontrado.'}, status=404)
    return Response({'mensagem': 'Serviço eliminado com sucesso.'})


@api_view(['POST'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def criar_etapa(request, id):
    try:
        designacao = _texto(request.data, 'designacao')
        e_administrativa = _booleano(request.data, 'e_administrativa')
        with transaction.atomic():
            id_etapa = adicionar_etapa_servico(id, designacao, e_administrativa)
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)
    except DatabaseError as erro:
        return _erro_bd(erro, 'adicionar a etapa')

    if id_etapa is None:
        return Response({'erro': 'Serviço não encontrado.'}, status=404)
    return Response({'mensagem': 'Etapa adicionada com sucesso.', 'id': id_etapa}, status=201)


@api_view(['PATCH'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def editar_etapa(request, id):
    try:
        designacao = _texto(request.data, 'designacao')
        e_administrativa = _booleano(request.data, 'e_administrativa')
        with transaction.atomic():
            existe = editar_etapa_servico(id, designacao, e_administrativa)
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)
    except DatabaseError as erro:
        return _erro_bd(erro, 'alterar a etapa')

    if not existe:
        return Response({'erro': 'Etapa não encontrada.'}, status=404)
    return Response({'mensagem': 'Etapa alterada com sucesso.'})


@api_view(['POST'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def mover_etapa(request, id):
    direcao = request.data.get('direcao')
    if direcao not in ('cima', 'baixo'):
        return Response({'erro': 'A direção tem de ser "cima" ou "baixo".'}, status=400)
    try:
        with transaction.atomic():
            existe = mover_etapa_servico(id, direcao)
    except DatabaseError as erro:
        return _erro_bd(erro, 'mudar a ordem da etapa')

    if not existe:
        return Response({'erro': 'Etapa não encontrada.'}, status=404)
    return Response({'mensagem': 'Ordem alterada.'})


@api_view(['DELETE'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def eliminar_etapa(request, id):
    try:
        with transaction.atomic():
            existe = eliminar_etapa_servico(id)
    except IntegrityError:
        return Response({
            'erro': 'Esta etapa já foi usada em trabalhos e não pode ser eliminada.'
        }, status=409)
    except DatabaseError as erro:
        return _erro_bd(erro, 'eliminar a etapa')

    if not existe:
        return Response({'erro': 'Etapa não encontrada.'}, status=404)
    return Response({'mensagem': 'Etapa eliminada com sucesso.'})
