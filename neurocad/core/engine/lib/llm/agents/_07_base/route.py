# core/engine/lib/llm/agents/_07_base/route.py

"""HTTP routes for the _07_base agent (base template generator)."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from ......auth.dependencies import get_current_user
from neurocad.utils.llm.factory import get_provider
from .schema import (
    CoreEngineLibLlmAgentsBaseRequest,
    CoreEngineLibLlmAgentsBaseResponse,
)
from .service import CoreEngineLibLlmAgentsBaseService

router = APIRouter(
    prefix="/_07_base",
    tags=["core/engine/lib/llm/agents/_07_base"],
)


@router.post("/generate", response_model=CoreEngineLibLlmAgentsBaseResponse)
async def generate_base_template(
    data: CoreEngineLibLlmAgentsBaseRequest,
    current_user: dict = Depends(get_current_user),
) -> JSONResponse:
    """
    Generate a base template (HTML + CSS) by stage.

    - stage="brief":   диалог, возвращает {question, ready, state}.
    - stage="base":    макет всех выбранных секций (header / sidebar /
                       content / footer). `content` — слот (<main
                       data-slot="content">), возвращает {html, css,
                       css_by_section, sections, state}.
    - stage="section": одна секция (header / sidebar / footer), НЕ
                       content. Возвращает {html, css, section, state}.
                       content пропускается (это слот).
    - stage="done":    финальная сборка, возвращает {html, css,
                       css_by_section, state}.

    Клиент передаёт `state` из предыдущего ответа.
    """
    try:
        provider = await get_provider()
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Провайдер LLM недоступен: {e}"},
        )

    try:
        result = await CoreEngineLibLlmAgentsBaseService.generate(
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