# core/engine/lib/llm/agents/_06_doc/route.py

"""HTTP routes for the _06_doc agent (documentation page generator)."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from ......auth.dependencies import get_current_user
from neurocad.utils.llm.factory import get_provider
from .schema import (
    CoreEngineLibLlmAgentsDocRequest,
    CoreEngineLibLlmAgentsDocResponse,
)
from .service import CoreEngineLibLlmAgentsDocService

router = APIRouter(
    prefix="/_06_doc",
    tags=["core/engine/lib/llm/agents/_06_doc"],
)


@router.post("/generate", response_model=CoreEngineLibLlmAgentsDocResponse)
async def generate_documentation_page(
    data: CoreEngineLibLlmAgentsDocRequest,
    current_user: dict = Depends(get_current_user),
) -> JSONResponse:
    """
    Generate a documentation page (HTML + CSS) by stage.

    - stage="brief":   диалог, возвращает {question, ready, state}.
    - stage="base":    макет всех выбранных секций,
                       возвращает {html, css, css_by_section,
                       sections, state}.
    - stage="section": одна секция (наполнение: текст, код, SVG,
                       эффекты), возвращает {html, css, section,
                       state}.
    - stage="done":    финальная сборка, возвращает {html, css,
                       css_by_section, state}.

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
        result = await CoreEngineLibLlmAgentsDocService.generate(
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