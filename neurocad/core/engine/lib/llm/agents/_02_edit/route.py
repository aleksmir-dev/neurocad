# core/engine/lib/llm/agents/_02_edit/route.py

"""HTTP routes for the _02_edit agent (edit the selected element).

One POST = one step. The client passes `run_id` to continue the same
run, and `state` is carried inside Run.state_json on the server
(the route does not accept `state` directly — unlike _04_personal /
_05_create, where the client owns the state).
"""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from ......auth.dependencies import get_current_user
from neurocad.utils.llm.factory import get_provider
from .schema import (
    CoreEngineLibLlmAgentsEditRequest,
    CoreEngineLibLlmAgentsEditResponse,
)
from .service import CoreEngineLibLlmAgentsEditService

router = APIRouter(
    prefix="/_02_edit",
    tags=["core/engine/lib/llm/agents/_02_edit"],
)


@router.post("/generate", response_model=CoreEngineLibLlmAgentsEditResponse)
async def generate_edit(
    data: CoreEngineLibLlmAgentsEditRequest,
    current_user: dict = Depends(get_current_user),
) -> JSONResponse:
    """
    Edit the selected element (source="chat") or one CSS effect
    (source="panel").

    One call = one step (brief → analysis → patch → done). The client
    sends `run_id` to continue the same run; the server keeps the
    state in Run.state_json.

    - source="chat":  selection + current_html / current_css required.
    - source="panel": effect_id + effect_css required.
    """
    try:
        provider = await get_provider()
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Провайдер LLM недоступен: {e}"},
        )

    try:
        result = await CoreEngineLibLlmAgentsEditService.generate(
            provider=provider,
            request=data,
            user=current_user,
            emit=None,
            log=None,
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
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Ошибка генерации: {e}"},
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Ошибка генерации: {e}"},
        )

    return JSONResponse({"success": True, "data": result})