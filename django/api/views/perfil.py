from django.contrib.auth.hashers import check_password
from django.core.cache import cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.basedados import atualizar_perfil, obter_perfil, obter_utilizador
from api.views.auth import (
    BLOQUEIO_SEGUNDOS,
    MAX_TENTATIVAS_PASSWORD,
    MENSAGEM_BLOQUEIO,
)


@api_view(['GET', 'PATCH'])
@permission_classes([IsAuthenticated])
def perfil(request):
    """GET: dados do próprio utilizador.
    PATCH: altera email, telefone ou uma morada. Exige sempre a palavra-passe
    atual ('password_atual'), para proteger contra um telemóvel esquecido
    ou um token roubado."""
    id_utilizador = request.user.id

    if request.method == 'GET':
        return Response(obter_perfil(id_utilizador))

    dados = request.data if hasattr(request.data, 'get') else {}
    chave = f'password:{id_utilizador}'   # o mesmo limite do "alterar palavra-passe"

    if cache.get(chave, 0) >= MAX_TENTATIVAS_PASSWORD:
        return Response({'erro': MENSAGEM_BLOQUEIO}, status=429)

    utilizador = obter_utilizador(id_utilizador)

    if not check_password(dados.get('password_atual') or '', utilizador[3] or ''):
        cache.add(chave, 0, BLOQUEIO_SEGUNDOS)
        cache.incr(chave)
        return Response({'erro': 'A palavra-passe atual está errada.'}, status=400)

    try:
        atualizar_perfil(
            id_utilizador,
            email=dados.get('email'),
            telefone=dados.get('telefone'),
            morada=dados.get('morada'),
        )
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)

    cache.delete(chave)

    return Response(obter_perfil(id_utilizador))