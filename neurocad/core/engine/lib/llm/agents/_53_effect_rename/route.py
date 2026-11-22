# core/engine/lib/llm/agents/_53_effect_rename/route.py

"""HTTP routes for the _53_effect_rename agent (rename a CSS effect)."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ......auth.dependencies import get_current_user
from neurocad.utils.llm.factory import get_provider
from neurocad.utils.log import Log

from .schema import (
    CoreEngineLibLlmAgentsEffectRenameRequest,
    CoreEngineLibLlmAgentsEffectRenameResponse,
)
from .service import CoreEngineLibLlmAgentsEffectRenameService

router = APIRouter(
    prefix="/_53_effect_rename",
    tags=["core/engine/lib/llm/agents/_53_effect_rename"],
)


@router.post("/generate", response_model=CoreEngineLibLlmAgentsEffectRenameResponse)
async def generate_effect_rename(
    data: CoreEngineLibLlmAgentsEffectRenameRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
) -> JSONResponse:
    """
    Propose a new label + SVG icon for an existing CSS effect.

    The effect id and CSS are NOT changed — both are returned as
    received. Only `new_label` and `new_media` are new.

    Client sends:
      {
        "message": "...",
        "effect_id": "fx-rotating-globe",
        "effect_css": ".core-engine-lib-word-blocks .fx-rotating-globe { ... }",
        "effect_label": "Вращающийся глобус"
      }

    Returns:
      {"success": true, "data": {"css": "<same as received>",
                                 "effect_id": "fx-rotating-globe",
                                 "new_label": "Короткое название",
                                 "new_media": "<svg ...>...</svg>",
                                 "message": "Готово.",
                                 "events": [...]}}

    Or:
      {"success": false, "error": "..."}
    """
    log: Log = getattr(request.app.state, "log", None)

    try:
        provider = await get_provider()
    except Exception as e:
        if log:
            await log.log_error(
                target="llm._53_effect_rename",
                message=f"provider init failed: {e}",
            )
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Провайдер LLM недоступен: {e}"},
        )

    try:
        result = await CoreEngineLibLlmAgentsEffectRenameService.generate(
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
                target="llm._53_effect_rename",
                message=f"generation failed: {e}",
            )
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Ошибка генерации: {e}"},
        )

    return JSONResponse(result.model_dump())