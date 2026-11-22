# core/engine/lib/llm/agents/_54_policy/route.py

"""HTTP routes for the _54_policy agent (generate privacy policy)."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ......auth.dependencies import get_current_user
from neurocad.utils.llm.factory import get_provider
from neurocad.utils.log import Log

from .schema import (
    CoreEngineLibLlmAgentsPolicyRequest,
    CoreEngineLibLlmAgentsPolicyResponse,
)
from .service import CoreEngineLibLlmAgentsPolicyService

router = APIRouter(
    prefix="/_54_policy",
    tags=["core/engine/lib/llm/agents/_54_policy"],
)


@router.post("/generate", response_model=CoreEngineLibLlmAgentsPolicyResponse)
async def generate_policy(
    data: CoreEngineLibLlmAgentsPolicyRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
) -> JSONResponse:
    """
    Generate a privacy policy (markdown) for a site.

    Client sends:
      {
        "owner_name": "Иван Иванов",
        "home_title": "Кофейня Утро",
        "home_desc": "Свежая обжарка кофе",
        "home_text": "Видимый текст главной страницы...",
        "site_host": "coffee.example.com"
      }

    Server responds:
      {"success": true, "data": {"text": "# Политика обработки...", "error": null}}

    Or, on failure:
      {"success": true, "data": {"text": null, "error": "<reason>"}}

    The text is NOT saved here — the caller (frontend) previews it
    and decides whether to save it.
    """
    log: Log = getattr(request.app.state, "log", None)

    try:
        provider = await get_provider()
    except Exception as e:
        if log:
            await log.log_error(
                target="llm._54_policy",
                message=f"provider init failed: {e}",
            )
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Провайдер LLM недоступен: {e}"},
        )

    try:
        result = await CoreEngineLibLlmAgentsPolicyService.generate(
            provider=provider,
            owner_name=data.owner_name,
            home_title=data.home_title,
            home_desc=data.home_desc,
            home_text=data.home_text,
            site_host=data.site_host,
            emit=None,
            log=log,
        )
    except PermissionError as e:
        return JSONResponse(
            status_code=403,
            content={"success": False, "error": str(e)},
        )
    except ValueError as e:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": str(e)},
        )
    except Exception as e:
        if log:
            await log.log_error(
                target="llm._54_policy",
                message=f"generation failed: {e}",
            )
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Ошибка генерации: {e}"},
        )

    return JSONResponse({"success": True, "data": result})