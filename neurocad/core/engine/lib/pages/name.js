// app/core/engine/lib/pages/name.js

/**
 * "✨ Генерировать" button for the page form.
 *
 * Registered as `extraButtons: [ makeNameGeneratorButton() ]` on the
 * `description` field in fields.js (same mechanism as the logo
 * generator on the `logo` field).
 *
 * On click:
 *   1. Reads the current title / description from the form.
 *   2. POSTs them + page_id to the _57_name agent.
 *   3. Writes the generated title / description back into the same
 *      fields via ctx.setValueByKey().
 *
 * What about page_text?
 * ---------------------
 * The catalog form (BaseCardsEdit) does NOT hold the page HTML — that
 * lives in the editor (word/). So page_text is sent empty here.
 *
 * Instead, the button sends `page_id` (from ctx.pageId — the id of the
 * page being edited). The _57_name route loads Page.content from the
 * DB, strips HTML to text, and passes it to the model as page_text.
 * This is the only way the catalog form can give the model the actual
 * page content.
 *
 * If page_id is null (e.g. the "create" form — page does not exist
 * yet), the route falls back to title / description only — the model
 * reformulates them. That is expected and acceptable.
 *
 * Response shape (see _57_name/route.py):
 *
 *   HTTP 200, success: true
 *     { "success": true,
 *       "data": { "title": "...", "description": "...", "error": null } }
 *   HTTP 200, success: true but LLM failed
 *     { "success": true,
 *       "data": { "title": null, "description": null,
 *                 "error": "<reason>" } }
 *   HTTP 4xx / 5xx
 *     { "success": false, "error": "<reason>" }
 *
 * So three error cases to distinguish:
 *   - network / non-2xx           → throw Error(resp.statusText or body.error)
 *   - 200 with data.error != null → showError(data.error)
 *   - 200 with data.title/desc    → setValueByKey + clearError
 */
//: Field that receives the result and shows the error, per mode.
const MODE_TARGET = {
    title: 'title',
    description: 'description',
};

/**
 * Build one of the two name-generator buttons.
 *
 * @param {"title"|"description"} [mode="both"]
 *   - "title"       — «Генерировать наименование» (field `title`);
 *   - "description" — «Генерировать описание» (field `description`);
 *   - omitted/"both" — legacy combined button (writes both fields).
 */
export function makeNameGeneratorButton(mode = 'both') {
    const isTitle = mode === 'title';
    const isDesc = mode === 'description';
    const targetKey = MODE_TARGET[mode] || 'description';

    return {
        label: isTitle
            ? 'Генерировать наименование'
            : isDesc
                ? 'Генерировать описание'
                : '✨ Генерировать',
        className: 'edit-media-btn-generate',
        title: isTitle
            ? 'Сгенерировать наименование'
            : isDesc
                ? 'Сгенерировать описание'
                : 'Сгенерировать название и описание',
        onClick: async (ctx) => {
            const { title = '', description = '' } = ctx.getAllValues();
            const pageId = (typeof ctx.pageId === 'number' && ctx.pageId > 0)
                ? ctx.pageId
                : null;

            const btn = ctx.button;
            const prevLabel = btn.textContent;
            btn.disabled = true;
            btn.textContent = 'Генерирую…';
            ctx.clearErrorByKey(targetKey);

            try {
                const resp = await fetch(
                    '/core/engine/lib/llm/agents/_57_name/generate',
                    {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        credentials: 'same-origin',
                        body: JSON.stringify({
                            page_title: title || '',
                            page_desc: description || '',
                            page_text: '',
                            page_id: pageId,
                            site_host: window.location.host || '',
                        }),
                    },
                );

                // Non-2xx — hard HTTP error.
                if (!resp.ok) {
                    let msg = `HTTP ${resp.status}`;
                    try {
                        const err = await resp.json();
                        if (err && typeof err.error === 'string' && err.error) {
                            msg = err.error;
                        }
                    } catch (_) { /* ignore non-JSON body */ }
                    throw new Error(msg);
                }

                const payload = await resp.json();

                // Envelope-level failure (success: false) — should not
                // happen with 2xx, but be defensive.
                if (!payload || payload.success !== true) {
                    throw new Error(
                        (payload && payload.error) || 'Не удалось сгенерировать',
                    );
                }

                const data = payload.data || {};

                // Soft LLM failure: success: true but data.error set.
                if (data.error) {
                    ctx.showErrorByKey(targetKey, String(data.error));
                    return;
                }

                // Success — write back whatever we got.
                // Write back only what this button is responsible for.
                if (isTitle) {
                    if (data.title) {
                        ctx.setValueByKey('title', String(data.title));
                    } else {
                        ctx.showErrorByKey('title', 'Модель не вернула наименование');
                    }
                } else if (isDesc) {
                    if (data.description) {
                        ctx.setValueByKey('description', String(data.description));
                    } else {
                        ctx.showErrorByKey('description', 'Модель не вернула описание');
                    }
                } else {
                    if (data.title) {
                        ctx.setValueByKey('title', String(data.title));
                    }
                    if (data.description) {
                        ctx.setValueByKey('description', String(data.description));
                    }
                    if (!data.title && !data.description) {
                        ctx.showErrorByKey(
                            'description',
                            'Модель не вернула название и описание',
                        );
                    }
                }
            } catch (e) {
                console.error('[makeNameGeneratorButton] generate failed:', e);
                ctx.showErrorByKey(
                    targetKey,
                    e?.message || 'Не удалось сгенерировать',
                );
            } finally {
                btn.disabled = false;
                btn.textContent = prevLabel;
            }
        },
    };
}