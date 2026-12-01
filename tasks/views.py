"""Views do app tasks — frontend e endpoint REST para organização de tarefas.

Disponibiliza a interface web na raiz (/) e o endpoint POST /api/organizar/
que recebe uma lista de tarefas em JSON e retorna a estrutura consolidada
conforme contrato SDD.
"""

import json
import logging
from typing import Any

from django.db import OperationalError, connection
from django.http import JsonResponse, HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_GET

from tasks.organizer import organizar_tarefas

logger = logging.getLogger(__name__)


@require_GET
def index_view(request: HttpRequest) -> HttpResponse:
    """Página principal do TaskFlow — interface de gestão de tarefas.

    Args:
        request: Requisição HTTP GET.

    Returns:
        Renderização do template HTML com a interface completa.
    """
    return render(request, "tasks/index.html")


@csrf_exempt
@require_POST
def organizar_tarefas_view(request: HttpRequest) -> JsonResponse:
    """Endpoint para organização e consolidação de tarefas.

    Recebe via POST um JSON com a seguinte estrutura:

        {
            "tarefas": [ ... ],
            "data_referencia": "2026-11-18T12:00:00"  // opcional
        }

    Retorna a estrutura consolidada com agrupamento por status,
    carga por responsável, tarefas atrasadas e taxa de conclusão.

    Args:
        request: Requisição HTTP com body JSON.

    Returns:
        JsonResponse com o resultado da organização ou mensagem de erro.
    """
    try:
        body: dict[str, Any] = json.loads(request.body)
    except (json.JSONDecodeError, ValueError) as exc:
        logger.error("JSON inválido recebido: %s", exc)
        return JsonResponse(
            {"erro": "Corpo da requisição deve ser um JSON válido."},
            status=400,
        )

    tarefas: list[dict[str, Any]] = body.get("tarefas", [])
    data_referencia: str | None = body.get("data_referencia", None)

    if not isinstance(tarefas, list):
        return JsonResponse(
            {"erro": "O campo 'tarefas' deve ser uma lista."},
            status=400,
        )

    try:
        resultado = organizar_tarefas(tarefas, data_referencia)
    except ValueError as exc:
        logger.warning("Validação falhou: %s", exc)
        return JsonResponse({"erro": str(exc)}, status=422)

    return JsonResponse(resultado, status=200, json_dumps_params={"ensure_ascii": False})


@require_GET
def health_view(request: HttpRequest) -> JsonResponse:
    """Endpoint de liveness probe para Docker e Kubernetes."""
    return JsonResponse({"status": "ok"}, status=200)


@require_GET
def ready_view(request: HttpRequest) -> JsonResponse:
    """Endpoint de readiness probe verificando conectividade com o banco."""
    try:
        connection.ensure_connection()
    except OperationalError as exc:
        logger.error("Falha na verificação de prontidão do banco: %s", exc)
        return JsonResponse(
            {"status": "unavailable", "database": "error"},
            status=503,
        )
    return JsonResponse({"status": "ready", "database": "ok"}, status=200)
