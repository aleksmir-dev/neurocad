# core/engine/lib/llm/agents/_09_update/route.py

"""HTTP routes for the _09_update agent (update the whole page)."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from ......auth.dependencies import get_current_user
from neurocad.utils.llm.factory import get_provider
from .schema import (
    CoreEngineLibLlmAgentsUpdateRequest,
    CoreEngineLibLlmAgentsUpdateResponse,
)
from .service import CoreEngineLibLlmAgentsUpdateService

router = APIRouter(
    prefix="/_09_update",
    tags=["core/engine/lib/llm/agents/_09_update"],
)


@router.post("/generate", response_model=CoreEngineLibLlmAgentsUpdateResponse)
async def generate_page_update(
    data: CoreEngineLibLlmAgentsUpdateRequest,
    current_user: dict = Depends(get_current_user),
) -> JSONResponse:
    """
    Обновить существующую страницу (HTML + CSS) по шагам.

    - stage="brief":   диалог, возвращает {question, ready, state}.
    - stage="detect":  какие слои и секции менять, возвращает
                       {layers, sections, state}.
    - stage="styles":  новый глобальный CSS, возвращает {css, state}.
    - stage="effects": секция + её новый CSS, возвращает
                       {html, css, layer, section, state}.
    - stage="content": новая секция с переписанными текстами,
                       возвращает {html, layer, section, state}.
    - stage="svg":     секция с inline SVG, возвращает
                       {html, layer, section, state}.
    - stage="next":    один шаг по очереди внутри сервиса.
    - stage="done":    финальная сборка, возвращает {html, css, state}.

    Клиент передаёт `state` из предыдущего ответа — сервер не
    хранит состояние между запросами.
    """
    # 1. LLM provider
    try:
        provider = await get_provider()
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Провайдер LLM недоступен: {e}"},
        )

    # 2. Service
    try:
        result = await CoreEngineLibLlmAgentsUpdateService.generate(
            provider=provider,
            request=data,
            user=current_user,
        )
    except ValueError as e:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": str(e)},
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Ошибка генерации: {e}"},
        )

    return JSONResponse({"success": True, "data": result})
