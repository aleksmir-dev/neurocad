# core/engine/lib/llm/agents/_51_effect/route.py

"""HTTP routes for the _51_effect agent (generate a CSS effect draft)."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ......auth.dependencies import get_current_user
from neurocad.utils.llm.factory import get_provider
from neurocad.utils.log import Log

from .schema import (
    CoreEngineLibLlmAgentsEffectRequest,
    CoreEngineLibLlmAgentsEffectResponse,
)
from .service import CoreEngineLibLlmAgentsEffectService

router = APIRouter(
    prefix="/_51_effect",
    tags=["core/engine/lib/llm/agents/_51_effect"],
)


@router.post("/generate", response_model=CoreEngineLibLlmAgentsEffectResponse)
async def generate_effect(
    data: CoreEngineLibLlmAgentsEffectRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
) -> JSONResponse:
    """
    Generate / refine a CSS effect draft.

    Client sends:
      {
        "message": "...",
        "previous_draft": {"id": "...", "label": "...", "css": "...", "media": null} | null,
        "existing_effect_ids": ["pulse", "neon-glow"]
      }

    Returns:
      {"success": true, "data": {"draft": {...}, "events": [...]}}

    Or:
      {"success": false, "error": "..."}
    """
    log: Log = getattr(request.app.state, "log", None)

    try:
        provider = await get_provider()
    except Exception as e:
        if log:
            await log.log_error(
                target="llm._51_effect",
                message=f"provider init failed: {e}",
            )
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Провайдер LLM недоступен: {e}"},
        )

    try:
        result = await CoreEngineLibLlmAgentsEffectService.generate(
            provider=provider,
            request=data,
            user=current_user,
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
    except RuntimeError as e:
        if "CONFLICT" in str(e):
            return JSONResponse(
                status_code=409,
                content={"success": False, "error": "Шаг уже выполняется, повторите"},
            )
        if log:
            await log.log_error(
                target="llm._51_effect",
                message=f"generation failed: {e}",
            )
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Ошибка генерации: {e}"},
        )
    except Exception as e:
        if log:
            await log.log_error(
                target="llm._51_effect",
                message=f"generation failed: {e}",
            )
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Ошибка генерации: {e}"},
        )

    return JSONResponse(result.model_dump())