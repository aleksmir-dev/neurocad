# core/engine/lib/llm/agents/_52_effect_edit/route.py

"""HTTP routes for the _52_effect_edit agent (edit an existing CSS effect)."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ......auth.dependencies import get_current_user
from neurocad.utils.llm.factory import get_provider
from neurocad.utils.log import Log

from .schema import (
    CoreEngineLibLlmAgentsEffectEditRequest,
    CoreEngineLibLlmAgentsEffectEditResponse,
)
from .service import CoreEngineLibLlmAgentsEffectEditService

router = APIRouter(
    prefix="/_52_effect_edit",
    tags=["core/engine/lib/llm/agents/_52_effect_edit"],
)


@router.post("/generate", response_model=CoreEngineLibLlmAgentsEffectEditResponse)
async def generate_effect_edit(
    data: CoreEngineLibLlmAgentsEffectEditRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
) -> JSONResponse:
    """
    Edit an existing CSS effect.

    Client sends:
      {
        "message": "...",
        "effect_id": "fx-shadow-top-n",
        "effect_css": ".core-engine-lib-word-blocks .fx-shadow-top-n { ... }",
        "effect_label": "Тень сверху",
        "existing_effect_ids": ["fx-pulse", "fx-neon-glow"]
      }

    Returns:
      {"success": true, "data": {"css": "...", "effect_id": "...",
                                 "new_id": null, "new_label": null,
                                 "message": "Готово.", "events": [...]}}

    Or:
      {"success": false, "error": "..."}
    """
    log: Log = getattr(request.app.state, "log", None)

    try:
        provider = await get_provider()
    except Exception as e:
        if log:
            await log.log_error(
                target="llm._52_effect_edit",
                message=f"provider init failed: {e}",
            )
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Провайдер LLM недоступен: {e}"},
        )

    try:
        result = await CoreEngineLibLlmAgentsEffectEditService.generate(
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
    except Exception as e:
        if log:
            await log.log_error(
                target="llm._52_effect_edit",
                message=f"generation failed: {e}",
            )
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Ошибка генерации: {e}"},
        )

    return JSONResponse(result.model_dump())