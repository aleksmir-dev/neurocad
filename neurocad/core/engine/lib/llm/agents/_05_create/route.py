# core/engine/lib/llm/agents/_05_create/route.py

"""HTTP routes for the _05_create agent (landing page generator)."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from ......auth.dependencies import get_current_user
from neurocad.utils.llm.factory import get_provider
from .schema import (
    CoreEngineLibLlmAgentsCreateRequest,
    CoreEngineLibLlmAgentsCreateResponse,
)
from .service import CoreEngineLibLlmAgentsCreateService

router = APIRouter(
    prefix="/_05_create",
    tags=["core/engine/lib/llm/agents/_05_create"],
)


@router.post("/generate", response_model=CoreEngineLibLlmAgentsCreateResponse)
async def generate_landing_page(
    data: CoreEngineLibLlmAgentsCreateRequest,
    current_user: dict = Depends(get_current_user),
) -> JSONResponse:
    """
    Generate a landing page (HTML + CSS) by stage.

    - stage="brief":   диалог, возвращает {question, ready, state}.
    - stage="base":    макет всех выбранных секций,
                       возвращает {html, css, css_by_section,
                       sections, state}.
    - stage="section": одна секция (наполнение: текст, SVG,
                       эффекты), возвращает {html, css, section,
                       state}.
    - stage="done":    финальная сборка, возвращает {html, css,
                       css_by_section, state}.

    Клиент передаёт `state` из предыдущего ответа — сервер не
    хранит состояние между запросами. Если `state` нет, но есть
    `run_id`, сервер загрузит state из Run (пока не реализовано
    в service — передаётся только state).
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
        result = await CoreEngineLibLlmAgentsCreateService.generate(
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