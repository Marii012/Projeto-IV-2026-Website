from django.db import DatabaseError
from django.http import FileResponse, Http404
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.basedados import (
    TIPO_CLIENTE,
    assumir_etapa,
    criar_nota_trabalho,
    guardar_ficheiro_trabalho,
    obter_ficheiro_para_descarregar,
    obter_id_cliente_por_utilizador,
    obter_trabalho_detalhe,
    colocar_em_espera,
    colocar_em_prova,
    concluir_trabalho,
    finalizar_etapa,
    listar_pedidos_trabalho,
    listar_pedidos_trabalho_cliente,
    obter_pedido_trabalho,
    obter_pedido_trabalho_cliente,
)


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

    etapa = next((e for e in trabalho['etapas'] if str(e['id']) == str(id_etapa)), None)
    em_espera = 'espera' in (trabalho.get('estado') or '').lower()
    if etapa is None:
        return Response({'erro': 'Esta etapa não pertence ao serviço deste trabalho.'}, status=400)
    if etapa['situacao'] == 'concluida':
        return Response({'erro': f"A etapa {etapa['designacao']} já está concluída."}, status=400)
    if etapa['situacao'] == 'em_curso' and not em_espera:
        return Response({'erro': f"A etapa {etapa['designacao']} já foi assumida."}, status=400)
    if etapa['situacao'] == 'bloqueada':
        if etapa.get('e_administrativa'):
            motivo = ('é uma etapa administrativa, por isso primeiro é preciso concluir '
                      f"todas as etapas anteriores (falta {etapa['bloqueada_por']})")
        else:
            motivo = f"primeiro é preciso concluir a etapa administrativa {etapa['bloqueada_por']}"
        return Response({
            'erro': f"A etapa {etapa['designacao']} ainda não pode começar: {motivo}."
        }, status=400)

    try:
        id_execucao = assumir_etapa(
            id,
            id_etapa,
            request.user.id
        )

        return Response({
            'mensagem': 'Etapa assumida com sucesso.',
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

    try:
        finalizar_etapa(id, request.user.id)
        return Response({'mensagem': 'Etapa finalizada com sucesso.'})
    except Exception as erro:
        return Response({'erro': str(erro)}, status=400)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def concluir(request, id):
    if request.user.tipo_utilizador not in [1, 2]:
        return Response(
            {'erro': 'Não tens permissões para realizar esta operação.'},
            status=403
        )

    try:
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
        trabalho['ficheiros'] = [f for f in trabalho['ficheiros'] if f['visivel_cliente']]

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

    try:
        id_ficheiro = guardar_ficheiro_trabalho(
            id, ficheiro, request.data.get('categoria', 'ficheiros'), request.user.id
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
