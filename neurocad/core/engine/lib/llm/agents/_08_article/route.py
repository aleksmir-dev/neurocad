# core/engine/lib/llm/agents/_08_article/route.py

"""HTTP routes for the _08_article agent (article / longread)."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from ......auth.dependencies import get_current_user
from neurocad.utils.llm.factory import get_provider
from .schema import (
    CoreEngineLibLlmAgentsArticleRequest,
    CoreEngineLibLlmAgentsArticleResponse,
)
from .service import CoreEngineLibLlmAgentsArticleService

router = APIRouter(
    prefix="/_08_article",
    tags=["core/engine/lib/llm/agents/_08_article"],
)


@router.post("/generate", response_model=CoreEngineLibLlmAgentsArticleResponse)
async def generate_article_page(
    data: CoreEngineLibLlmAgentsArticleRequest,
    current_user: dict = Depends(get_current_user),
) -> JSONResponse:
    """
    Generate an article (HTML + CSS) by stage.

    - stage="brief":   диалог, возвращает {question, ready, state}.
    - stage="base":    скелет статьи (одна секция `article`),
                       возвращает {html, css, css_by_section,
                       sections, state}.
    - stage="section": наполнение статьи реальным текстом,
                       возвращает {html, css, section, state}.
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
        result = await CoreEngineLibLlmAgentsArticleService.generate(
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