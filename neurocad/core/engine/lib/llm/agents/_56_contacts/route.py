# core/engine/lib/llm/agents/_56_contacts/route.py

"""HTTP routes for the _56_contacts agent (generate privacy policy)."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ......auth.dependencies import get_current_user
from neurocad.utils.llm.factory import get_provider
from neurocad.utils.log import Log

from .schema import (
    CoreEngineLibLlmAgentsContactsRequest,
    CoreEngineLibLlmAgentsContactsResponse,
)
from .service import CoreEngineLibLlmAgentsContactsService

router = APIRouter(
    prefix="/_56_contacts",
    tags=["core/engine/lib/llm/agents/_56_contacts"],
)


@router.post("/generate", response_model=CoreEngineLibLlmAgentsContactsResponse)
async def generate_policy(
    data: CoreEngineLibLlmAgentsContactsRequest,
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
                target="llm._56_contacts",
                message=f"provider init failed: {e}",
            )
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Провайдер LLM недоступен: {e}"},
        )

    try:
        result = await CoreEngineLibLlmAgentsContactsService.generate(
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
                target="llm._56_contacts",
                message=f"generation failed: {e}",
            )
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Ошибка генерации: {e}"},
        )

    return JSONResponse({"success": True, "data": result})