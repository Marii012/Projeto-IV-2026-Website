from django.contrib.auth.hashers import check_password
from django.core.cache import cache
from django.db import DatabaseError, transaction
from django.http import Http404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.permissions import AdministradorOuColaborador, ApenasAdministrador
from api.views.auth import BLOQUEIO_SEGUNDOS, MAX_TENTATIVAS_PASSWORD, MENSAGEM_BLOQUEIO
from api.basedados import (
    atualizar_perfil,
    obter_perfil,
    atualizar_utilizador,
    atualizar_utilizador_admin,
    contar_utilizadores,
    criar_utilizador_admin,
    decidir_conta,
    eliminar_utilizador,
    inserir_utilizador,
    limpar,
    listar_clientes_painel,
    listar_colaboradores_ativos,
    listar_colaboradores_painel,
    listar_contas_pendentes,
    listar_utilizadores,
    obter_utilizador,
    obter_utilizador_detalhe,
    obter_utilizador_por_email,
)


@api_view(['GET'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def listar(request):

    dados = listar_utilizadores()

    utilizadores = []

    for utilizador in dados:
        utilizadores.append({
            'id': utilizador[0],
            'nome': utilizador[1],
            'email': utilizador[2],
            'cargo': utilizador[4],
            'data_registo': utilizador[5],
            'id_tipo_utilizador': utilizador[6],
            'id_estado': utilizador[7]
        })

    return Response({
        'utilizadores': utilizadores
    })

@api_view(['GET'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def obter(request, id):

    utilizador = obter_utilizador(id)

    if utilizador is None:
        raise Http404("Utilizador não encontrado.")

    dados = {
        'id': utilizador[0],
        'nome': utilizador[1],
        'email': utilizador[2],
        'cargo': utilizador[4],
        'data_registo': utilizador[5],
        'id_tipo_utilizador': utilizador[6],
        'id_estado': utilizador[7]
    }

    return Response(dados)


@api_view(['POST'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def criar(request):

    dados = request.data

    try:
        email = dados['email']

        utilizador_existente = obter_utilizador_por_email(email)

        if utilizador_existente is not None:
            return Response({
                'erro': 'Já existe um utilizador registado com este email.'
            }, status=400)

        id = inserir_utilizador(
            dados['nome'],
            email,
            dados['password'],
            dados.get('cargo'),
            dados['id_tipo_utilizador'],
            dados['id_estado']
        )

        return Response({
            'mensagem': 'Utilizador criado com sucesso.',
            'id': id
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
@permission_classes([IsAuthenticated, ApenasAdministrador])
def atualizar(request, id):

    dados = request.data

    try:
        email = dados['email']

        utilizador_existente = obter_utilizador_por_email(email)

        if utilizador_existente is not None and utilizador_existente[0] != id:
            return Response({
                'erro': 'Este email já está associado a outro utilizador.'
            }, status=400)

        resultado = atualizar_utilizador(
            id,
            dados['nome'],
            email,
            dados.get('password'),
            dados.get('cargo'),
            dados['id_tipo_utilizador'],
            dados['id_estado']
        )

        if resultado == 0:
            return Response({
                'erro': 'Utilizador não encontrado.'
            }, status=404)

        return Response({
            'mensagem': 'Utilizador atualizado com sucesso.'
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
@permission_classes([IsAuthenticated, ApenasAdministrador])
def eliminar(request, id):

    resultado = eliminar_utilizador(id)

    if resultado == 0:
        return Response({
            'erro': 'Utilizador não encontrado.'
        }, status=404)

    return Response({
        'mensagem': 'Utilizador eliminado com sucesso.'
    }, status=200)


@api_view(['GET'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def painel(request):
    """Dados da página de utilizadores do administrador.

    Query: ?tipo=clientes|colaboradores&pesquisa=texto
    """
    tipo = (
        'colaboradores'
        if request.query_params.get('tipo') == 'colaboradores'
        else 'clientes'
    )
    pesquisa = limpar(request.query_params.get('pesquisa'))

    if tipo == 'colaboradores':
        utilizadores = listar_colaboradores_painel(pesquisa)
    else:
        utilizadores = listar_clientes_painel(pesquisa)

    total_clientes, total_colaboradores = contar_utilizadores()

    return Response({
        'tipo': tipo,
        'total_clientes': total_clientes,
        'total_colaboradores': total_colaboradores,
        'utilizadores': utilizadores
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def criar_admin(request):
    """O administrador cria um cliente ou um colaborador já ativo.
    Devolve uma palavra-passe temporária para entregar à pessoa."""
    dados = request.data

    try:
        id_utilizador, password = criar_utilizador_admin(
            tipo=dados.get('tipo'),
            nome=dados.get('nome'),
            email=dados.get('email'),
            telefone=dados.get('telefone'),
            nif=dados.get('nif'),
            morada=dados.get('morada'),
            moradas=dados.get('moradas'),
        )
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)

    return Response({
        'mensagem': 'Utilizador criado com sucesso.',
        'id': id_utilizador,
        'password_temporaria': password
    }, status=201)


@api_view(['GET'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def detalhe_admin(request, id):
    """Toda a informação de um cliente ou colaborador (modal de edição)."""
    detalhe = obter_utilizador_detalhe(id)

    if detalhe is None:
        return Response({'erro': 'Utilizador não encontrado.'}, status=404)

    return Response(detalhe)


@api_view(['PUT'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def editar_admin(request, id):
    """O administrador edita um cliente ou colaborador (nome, email, estado,
    e ainda telefone, NIF e moradas no caso dos clientes, ou cargo nos colaboradores)."""
    dados = request.data

    try:
        encontrado = atualizar_utilizador_admin(
            id,
            nome=dados.get('nome'),
            email=dados.get('email'),
            id_estado=dados.get('id_estado'),
            telefone=dados.get('telefone'),
            nif=dados.get('nif'),
            moradas=dados.get('moradas'),
            cargo=dados.get('cargo'),
        )
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)

    if not encontrado:
        return Response({'erro': 'Utilizador não encontrado.'}, status=404)

    return Response({'mensagem': 'Utilizador atualizado com sucesso.'})

# ==============================================================
# CONTAS À ESPERA DE APROVAÇÃO (página Pedidos do admin)
# ==============================================================

@api_view(['GET'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def pendentes(request):
    """Contas de clientes e colaboradores no estado Pendente."""
    return Response({'contas': listar_contas_pendentes()})


@api_view(['POST'])
@permission_classes([IsAuthenticated, ApenasAdministrador])
def decidir(request, id):
    """Aprova ({"aprovar": true}) ou recusa ({"aprovar": false}) uma conta."""
    aprovar = request.data.get('aprovar')
    if not isinstance(aprovar, bool):
        return Response({'erro': 'Indica se a conta é aprovada (true/false).'}, status=400)

    try:
        with transaction.atomic():
            existe = decidir_conta(id, request.user.id, aprovar)
    except DatabaseError as erro:
        return Response({'erro': str(erro).split('\n')[0]}, status=400)

    if not existe:
        return Response({'erro': 'Conta não encontrada ou já decidida.'}, status=404)

    return Response({
        'mensagem': 'Conta aprovada.' if aprovar else 'Conta não autorizada.'
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated, AdministradorOuColaborador])
def colaboradores_ativos(request):
    """Colaboradores ativos (sem quem pede), para encaminhar etapas."""
    return Response({'colaboradores': [
        c for c in listar_colaboradores_ativos() if c['id'] != request.user.id
    ]})


# ==============================================================
# O MEU PERFIL (qualquer utilizador, só a sua própria conta)
# ==============================================================

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def perfil(request):
    """Os dados da conta de quem faz o pedido."""
    dados = obter_perfil(request.user.id)
    if dados is None:
        return Response({'erro': 'Utilizador não encontrado.'}, status=404)
    return Response(dados)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def editar_perfil(request):
    """A própria pessoa altera a sua conta. Pede sempre a palavra-passe atual
    (protege contra um token roubado), com o mesmo limite de tentativas do
    "alterar palavra-passe". Administrador e colaborador: email. Cliente:
    email, NIF, telefone e moradas."""
    dados = request.data
    chave = f'password:{request.user.id}'

    if cache.get(chave, 0) >= MAX_TENTATIVAS_PASSWORD:
        return Response({'erro': MENSAGEM_BLOQUEIO}, status=429)

    utilizador = obter_utilizador(request.user.id)
    if not check_password(dados.get('password_atual') or '', (utilizador or [None] * 4)[3] or ''):
        cache.add(chave, 0, BLOQUEIO_SEGUNDOS)
        cache.incr(chave)
        return Response({'erro': 'A palavra-passe atual está errada.'}, status=400)
    cache.delete(chave)

    try:
        if request.user.tipo_utilizador == 3:
            atualizar_perfil(
                request.user.id, dados.get('email'),
                telefone=dados.get('telefone'), nif=dados.get('nif'),
                moradas=dados.get('moradas'),
            )
        else:
            atualizar_perfil(request.user.id, dados.get('email'))
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)

    return Response({'mensagem': 'Dados atualizados com sucesso.'})
