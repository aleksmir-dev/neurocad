// app/core/engine/lib/base/cards/edit/edit.js

/**
 * Universal form for creating/editing cards.
 * Generated from field descriptions in a JSON config.
 *
 * Layout for checkbox fields:
 *   .edit-group--checkbox
 *     └── label.edit-label-checkbox
 *         ├── input[type=checkbox]
 *         └── span (field label)
 *   → checkbox on the LEFT, label text on the RIGHT.
 *
 * Layout for media fields:
 *   .edit-group--media
 *     ├── actions (Выбрать / [extraButtons] / Очистить)  ← LEFT
 *     └── preview (img or placeholder)                   ← RIGHT
 *   → click "Выбрать" opens BaseAssets picker.
 *   → selected src is stored in this.values[key].
 *
 * Other field types keep the standard label-above-input layout.
 *
 * extraButtons (all field types except checkbox)
 * ----------------------------------------------
 * Any field except `checkbox` may declare:
 *
 *     extraButtons: [{ label, className?, title?, onClick }]
 *
 *   - media fields:   buttons are rendered between "Выбрать" and
 *                     "Очистить" (as before).
 *   - other fields:   buttons are rendered in a flex row next to
 *                     the field's <label> (label left, buttons
 *                     right), wrapped in `.edit-label-row`.
 *
 * `onClick` receives the same context in both cases:
 *
 *     {
 *       field,           — the field descriptor
 *       getValue,        — () => current value of THIS field
 *       getAllValues,    — () => snapshot of ALL current form values
 *       setValue,        — (v) => update THIS field's value
 *                          (media fields also update the preview)
 *       setValueByKey,   — (key, v) => update ANY field's value
 *       showError,       — (msg) => show an error under THIS field
 *       showErrorByKey,  — (key, msg) => show an error under ANY field
 *       clearError,      — () => clear the error under THIS field
 *       clearErrorByKey, — (key) => clear the error under ANY field
 *       button,          — the DOM node (for busy state, disable, ...)
 *       pageId,          — the id of the card being edited, or null
 *                          for the "create" form. Useful for
 *                          server-side actions that need the page
 *                          content (e.g. "✨ Генерировать" name /
 *                          description from the actual page HTML).
 *     }
 *
 * This is the ONLY extension point for field-level action buttons.
 * BaseCardsEdit knows nothing about logos, LLM, or HTTP — callers
 * provide the behaviour through this list.
 *
 * Entity-type marker on the form
 * ------------------------------
 * On render, the .edit-body element is tagged with one of:
 *
 *     edit-body--folder    — when values.card_type === 'folder'
 *     edit-body--page      — otherwise
 *
 * The values come from `initialData` (BaseCards.initialData or
 * the caller's override). This lets consumer stylesheets scope
 * rules to "folder form only" or "page form only" without having
 * to know field names. Example (pages.css):
 *
 *     .edit-body--folder .edit-group:has([data-field="url"]) {
 *         display: none;
 *     }
 *
 * The tag is purely additive: when there is no `card_type` field
 * (a non-pages consumer), the class defaults to `--page` and no
 * existing rules change.
 *
 * Media sources
 * -------------
 * A media field may declare which picker sources to show:
 *
 *   mediaSources: ['media', 'logos']   — tabs in the picker
 *   mediaSources: ['logos']            — logos only
 *   mediaSource:  'logos'              — same, legacy single-value form
 *
 * Default (no declaration): ['media'] — current behavior.
 *
 *   mediaSource: 'logos'               — which tab opens first
 *
 * Structured submission errors
 * ----------------------------
 * When onSubmit() throws, this form renders the error at the top of
 * the body. Two error shapes are supported:
 *
 *   1. Plain Error — { message: "..." }
 *      The message is rendered as-is. Block auto-removes after 3 s.
 *
 *   2. Structured error — the server returns
 *
 *          { "detail": { "code": "...", "message": "...",
 *                        "action": { "label": "...", "href": "..." } } }
 *
 *      and fetchJson turns that into an Error whose `detail` field
 *      holds the original object (and whose `message` is the
 *      fallback). We read:
 *
 *          - detail.message → the human-readable text;
 *          - detail.action  → optional { label, href } for a
 *                             follow-up link-button.
 *
 *      When `action` is present, the block does NOT auto-remove —
 *      the follow-up link should stay until the user clicks it or
 *      submits again.
 *
 * This form has NO knowledge of specific error codes / tariffs.
 * Business logic (what "pages_exhausted" means, where the balance
 * page lives) is built on the backend, which is where tariffs are
 * understood. The form is a generic renderer for that payload.
 */
export class BaseCardsEdit {
    constructor(props = {}) {
        this.props = props;
        this.fields = props.fields || [];
        this.title = props.title || 'Форма';
        this.entityType = props.entityType || 'элемент';
        this.onSubmit = props.onSubmit || null;
        this.onCancel = props.onCancel || null;
        this.onClose = props.onClose || null;
        this.initialData = props.initialData || null;
        this.isEdit = !!props.initialData?.id;

        // State
        this.values = {};
        this.errors = {};
        this.isSubmitting = false;
        this.modalOverlay = null;
        this.modalContent = null;

        // Load CSS
        this._loadCSS();

        // Initialize values
        this._initValues();
    }

    /**
     * Load CSS
     */
    _loadCSS() {
        if (window.coreEngine && typeof window.coreEngine.loadCSS === 'function') {
            window.coreEngine.loadCSS('core/engine/lib/base/cards/edit/edit.css');
        }
    }

    /**
     * Initialize values from data
     */
    _initValues() {
        this.fields.forEach(field => {
            const key = field.key;
            if (this.initialData && this.initialData[key] !== undefined) {
                this.values[key] = this.initialData[key];
            } else if (field.default !== undefined) {
                this.values[key] = field.default;
            } else {
                this.values[key] = field.type === 'checkbox' ? false : '';
            }
        });
    }

    /**
     * Open form in a modal
     */
    open() {
        this._createModal();
        this._renderForm();
        this._bindEvents();
        this._showModal();
    }

    /**
     * Close form
     */
    close() {
        this._hideModal();
        if (this.onClose) {
            this.onClose();
        }
    }

    /**
     * Create modal
     */
    _createModal() {
        const existing = document.querySelector('.core-engine-lib-base-cards-edit');
        if (existing) {
            existing.remove();
        }

        const overlay = document.createElement('div');
        overlay.className = 'core-engine-lib-base-cards-edit';
        overlay.innerHTML = `
            <div class="edit-overlay" data-js="edit-overlay"></div>
            <div class="edit-content" data-js="edit-content">
                <div class="edit-header">
                    <span class="edit-title">${this.isEdit ? 'Редактировать' : 'Создать'} ${this.entityType}</span>
                    <button class="edit-close" data-js="edit-close">✕</button>
                </div>
                <div class="edit-body" data-js="edit-body"></div>
                <div class="edit-footer">
                    <button class="edit-btn edit-btn-cancel" data-js="edit-cancel">Отмена</button>
                    <button class="edit-btn edit-btn-submit" data-js="edit-submit">
                        ${this.isEdit ? 'Сохранить' : 'Создать'}
                    </button>
                </div>
            </div>
        `;

        document.body.appendChild(overlay);
        this.modalOverlay = overlay;
        this.modalContent = overlay.querySelector('[data-js="edit-content"]');
        this.editBody = overlay.querySelector('[data-js="edit-body"]');
    }

    /**
     * Render form
     */
    _renderForm() {
        if (!this.editBody) return;

        const form = document.createElement('form');
        form.className = 'edit-form';
        form.setAttribute('data-js', 'edit-form');

        this.fields.forEach(field => {
            const group = this._createFieldGroup(field);
            form.appendChild(group);
        });

        this.editBody.innerHTML = '';
        this.editBody.appendChild(form);

        this.form = form;

        const cardType = this.values?.card_type;
        this.editBody.classList.toggle(
            'edit-body--folder',
            cardType === 'folder'
        );
        this.editBody.classList.toggle(
            'edit-body--page',
            cardType !== 'folder'
        );
    }

    /**
     * Create field group.
     *
     * Three layouts:
     *   - checkbox: label with embedded input (no extraButtons)
     *   - media:    actions on the left (with extraButtons), preview
     *               on the right
     *   - others:   label on top, input below (standard). When the
     *               field declares `extraButtons`, they are rendered
     *               in a flex row next to the label.
     */
    _createFieldGroup(field) {
        if (field.type === 'checkbox') {
            return this._createCheckboxGroup(field);
        }
        if (field.type === 'media') {
            return this._createMediaGroup(field);
        }

        // ===== STANDARD layout =====
        const group = document.createElement('div');
        group.className = 'edit-group';

        const hasExtras = Array.isArray(field.extraButtons)
            && field.extraButtons.length > 0;

        if (hasExtras) {
            // Label + action buttons share one flex row.
            const row = document.createElement('div');
            row.className = 'edit-label-row';

            const label = document.createElement('label');
            label.className = 'edit-label';
            label.textContent = field.label || field.key;
            if (field.required) {
                const req = document.createElement('span');
                req.className = 'edit-required';
                req.textContent = ' *';
                label.appendChild(req);
            }
            row.appendChild(label);

            for (const btnSpec of field.extraButtons) {
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.className = 'edit-label-action ' + (btnSpec.className || '');
                btn.textContent = btnSpec.label || 'Действие';
                if (btnSpec.title) btn.title = btnSpec.title;

                btn.addEventListener('click', async () => {
                    if (typeof btnSpec.onClick !== 'function') return;
                    try {
                        await btnSpec.onClick(this._buildExtraContext(field, btn));
                    } catch (err) {
                        console.error('[BaseCardsEdit] extraButtons onClick error:', err);
                        this._setError(field.key, err?.message || 'Ошибка');
                    }
                });

                row.appendChild(btn);
            }

            group.appendChild(row);
        } else {
            // Plain label (no action buttons).
            const label = document.createElement('label');
            label.className = 'edit-label';
            label.textContent = field.label || field.key;
            if (field.required) {
                const req = document.createElement('span');
                req.className = 'edit-required';
                req.textContent = ' *';
                label.appendChild(req);
            }
            group.appendChild(label);
        }

        // Input
        const input = this._createInput(field);
        group.appendChild(input);

        // Error
        const error = document.createElement('span');
        error.className = 'edit-error';
        error.setAttribute('data-js', `error-${field.key}`);
        group.appendChild(error);

        return group;
    }

    /**
     * Build the context object passed to extraButtons.onClick.
     *
     * Universal across field types: `setValue` updates THIS field
     * (media also updates the preview), `setValueByKey` updates ANY
     * field in the form. Same for showError / clearError.
     *
     * `pageId` is the id of the card being edited (`initialData.id`),
     * or null for the "create" form. Callers that need the actual
     * page content server-side (e.g. "✨ Генерировать" name /
     * description) can forward it to the backend.
     *
     * @param {Object} field
     * @param {HTMLButtonElement} button
     * @returns {Object}
     */
    _buildExtraContext(field, button) {
        return {
            field,
            getValue: () => this.values[field.key],
            getAllValues: () => ({ ...this.values }),
            setValue: (v) => this._setMediaValue(field, v),
            setValueByKey: (key, v) => this._setAnyFieldValue(key, v),
            showError: (msg) => this._setError(field.key, msg),
            showErrorByKey: (key, msg) => this._setError(key, msg),
            clearError: () => this._clearError(field.key),
            clearErrorByKey: (key) => this._clearError(key),
            button,
            pageId: this.initialData?.id ?? null,
        };
    }

    /**
     * Set any field's value and update the DOM. Used by extraButtons
     * via setValueByKey(key, value) — for non-media fields.
     *
     * For media fields, prefer _setMediaValue (also updates preview).
     *
     * @param {string} key
     * @param {*} value
     */
    _setAnyFieldValue(key, value) {
        this.values[key] = value;

        const inputEl = this.editBody?.querySelector(`[data-js="field-${key}"]`);
        if (inputEl) {
            if (inputEl.type === 'checkbox') {
                inputEl.checked = !!value;
            } else {
                inputEl.value = value;
            }
        }

        this._clearError(key);
    }

    /**
     * Create checkbox field group.
     *
     * `extraButtons` are NOT rendered for checkboxes — the checkbox
     * layout has no place for them, and no consumer needs that.
     */
    _createCheckboxGroup(field) {
        const group = document.createElement('div');
        group.className = 'edit-group edit-group--checkbox';

        const label = document.createElement('label');
        label.className = 'edit-label-checkbox';

        const input = document.createElement('input');
        input.type = 'checkbox';
        input.className = 'edit-checkbox';
        input.checked = !!this.values[field.key];
        input.setAttribute('data-js', `field-${field.key}`);
        input.setAttribute('data-field', field.key);
        label.appendChild(input);

        const text = document.createElement('span');
        text.className = 'edit-label-text';
        text.textContent = field.label || field.key;
        if (field.required) {
            const req = document.createElement('span');
            req.className = 'edit-required';
            req.textContent = ' *';
            text.appendChild(req);
        }
        label.appendChild(text);

        group.appendChild(label);

        const error = document.createElement('span');
        error.className = 'edit-error';
        error.setAttribute('data-js', `error-${field.key}`);
        group.appendChild(error);

        input.addEventListener('change', () => {
            this._onFieldChange(field, input);
        });

        return group;
    }

    /**
     * Create media field group.
     *
     * Actions (LEFT): Выбрать / [extraButtons] / Очистить.
     * Preview (RIGHT): img or placeholder.
     */
    _createMediaGroup(field) {
        const group = document.createElement('div');
        group.className = 'edit-group edit-group--media';

        const value = this.values[field.key] || '';

        const label = document.createElement('label');
        label.className = 'edit-label';
        label.textContent = field.label || field.key;
        if (field.required) {
            const req = document.createElement('span');
            req.className = 'edit-required';
            req.textContent = ' *';
            label.appendChild(req);
        }
        group.appendChild(label);

        const media = document.createElement('div');
        media.className = 'edit-media';

        const actions = document.createElement('div');
        actions.className = 'edit-media-actions';

        const pickBtn = document.createElement('button');
        pickBtn.type = 'button';
        pickBtn.className = 'edit-media-btn edit-media-btn-pick';
        pickBtn.textContent = 'Выбрать';
        pickBtn.addEventListener('click', () => {
            this._openMediaPicker(field);
        });
        actions.appendChild(pickBtn);

        if (Array.isArray(field.extraButtons)) {
            for (const btnSpec of field.extraButtons) {
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.className = 'edit-media-btn ' + (btnSpec.className || '');
                btn.textContent = btnSpec.label || 'Действие';
                if (btnSpec.title) btn.title = btnSpec.title;

                btn.addEventListener('click', async () => {
                    if (typeof btnSpec.onClick !== 'function') return;
                    try {
                        await btnSpec.onClick(this._buildExtraContext(field, btn));
                    } catch (err) {
                        console.error('[BaseCardsEdit] extraButtons onClick error:', err);
                        this._setError(field.key, err?.message || 'Ошибка');
                    }
                });

                actions.appendChild(btn);
            }
        }

        const clearBtn = document.createElement('button');
        clearBtn.type = 'button';
        clearBtn.className = 'edit-media-btn edit-media-btn-clear';
        clearBtn.textContent = 'Очистить';
        clearBtn.addEventListener('click', () => {
            this._setMediaValue(field, '');
        });
        actions.appendChild(clearBtn);

        media.appendChild(actions);

        const preview = document.createElement('div');
        preview.className = 'edit-media-preview';
        preview.setAttribute('data-js', `preview-${field.key}`);
        if (value) {
            const img = document.createElement('img');
            img.src = value;
            img.alt = '';
            preview.appendChild(img);
        } else {
            const placeholder = document.createElement('span');
            placeholder.className = 'edit-media-placeholder';
            placeholder.textContent = field.placeholder || 'Не выбрано';
            preview.appendChild(placeholder);
        }
        media.appendChild(preview);

        group.appendChild(media);

        const hidden = document.createElement('input');
        hidden.type = 'hidden';
        hidden.setAttribute('data-js', `field-${field.key}`);
        hidden.setAttribute('data-field', field.key);
        hidden.value = value;
        group.appendChild(hidden);

        const error = document.createElement('span');
        error.className = 'edit-error';
        error.setAttribute('data-js', `error-${field.key}`);
        group.appendChild(error);

        return group;
    }

    /**
     * Open the media picker (BaseAssets) and update the field value.
     */
    async _openMediaPicker(field) {
        const version = window.coreEngine?.static_version || Date.now();

        let sources = ['media'];
        if (Array.isArray(field.mediaSources) && field.mediaSources.length) {
            sources = field.mediaSources.filter(s => s === 'media' || s === 'logos');
            if (!sources.length) sources = ['media'];
        } else if (field.mediaSource === 'logos') {
            sources = ['logos'];
        }

        const initialSource = sources.includes(field.mediaSource)
            ? field.mediaSource
            : sources[0];

        try {
            const { BaseAssets } = await import(
                `/static/core/engine/lib/base/assets/assets.js?v=${version}`
            );

            BaseAssets.open({
                sources,
                initialSource,
                onSelect: (src) => {
                    this._setMediaValue(field, src);
                },
            });
        } catch (e) {
            console.warn('[BaseCardsEdit] BaseAssets unavailable:', e);

            try {
                const { createModal } = await import(
                    `/static/core/engine/lib/base/modal/index.js?v=${version}`
                );
                const modal = await createModal('message');
                if (modal) {
                    modal.setOnOk(() => modal.destroy());
                    modal.open('Не удалось открыть медиатеку', 'Ошибка');
                    return;
                }
            } catch (_) { /* ignore */ }

            window.alert('Не удалось открыть медиатеку');
        }
    }

    /**
     * Set the value of a media field:
     *   - update this.values[key]
     *   - update hidden input
     *   - update preview
     *   - clear error
     */
    _setMediaValue(field, src) {
        this.values[field.key] = src;

        const hidden = this.editBody.querySelector(`[data-js="field-${field.key}"]`);
        if (hidden) {
            hidden.value = src;
        }

        const preview = this.editBody.querySelector(`[data-js="preview-${field.key}"]`);
        if (preview) {
            preview.innerHTML = '';
            if (src) {
                const img = document.createElement('img');
                img.src = src;
                img.alt = '';
                preview.appendChild(img);
            } else {
                const placeholder = document.createElement('span');
                placeholder.className = 'edit-media-placeholder';
                placeholder.textContent = field.placeholder || 'Не выбрано';
                preview.appendChild(placeholder);
            }
        }

        this._clearError(field.key);
    }

    /**
     * Create input (for non-checkbox, non-media fields)
     */
    _createInput(field) {
        const value = this.values[field.key] || '';
        const input = document.createElement('div');
        input.className = 'edit-input-wrapper';

        let el;

        switch (field.type) {
            case 'textarea':
                el = document.createElement('textarea');
                el.className = 'edit-input edit-textarea';
                el.rows = field.rows || 3;
                el.placeholder = field.placeholder || '';
                el.value = value;
                break;

            case 'select':
                el = document.createElement('select');
                el.className = 'edit-input edit-select';
                const emptyOpt = document.createElement('option');
                emptyOpt.value = '';
                emptyOpt.textContent = field.placeholder || 'Выберите...';
                el.appendChild(emptyOpt);

                const optionsList = typeof field.options === 'function'
                    ? field.options()
                    : field.options;

                if (optionsList) {
                    optionsList.forEach(opt => {
                        const option = document.createElement('option');
                        option.value = opt.value;
                        option.textContent = opt.label || opt.value;
                        if (value === opt.value) {
                            option.selected = true;
                        }
                        el.appendChild(option);
                    });
                }
                break;

            case 'date':
                el = document.createElement('input');
                el.type = 'date';
                el.className = 'edit-input';
                el.placeholder = field.placeholder || '';
                el.value = value;
                break;

            case 'time':
                el = document.createElement('input');
                el.type = 'time';
                el.className = 'edit-input';
                el.placeholder = field.placeholder || '';
                el.value = value;
                break;

            case 'number':
                el = document.createElement('input');
                el.type = 'number';
                el.className = 'edit-input';
                el.placeholder = field.placeholder || '';
                el.value = value;
                if (field.min !== undefined) el.min = field.min;
                if (field.max !== undefined) el.max = field.max;
                if (field.step !== undefined) el.step = field.step;
                break;

            case 'text':
            default:
                el = document.createElement('input');
                el.type = 'text';
                el.className = 'edit-input';
                el.placeholder = field.placeholder || '';
                el.value = value;
                break;
        }

        el.setAttribute('data-js', `field-${field.key}`);
        el.setAttribute('data-field', field.key);
        el.required = field.required || false;

        input.appendChild(el);

        el.addEventListener('change', () => {
            this._onFieldChange(field, el);
        });

        el.addEventListener('input', () => {
            this._onFieldChange(field, el);
            this._clearError(field.key);
        });

        return input;
    }

    /**
     * Handle field change
     */
    _onFieldChange(field, el) {
        let value;

        if (field.type === 'checkbox') {
            value = el.checked;
        } else {
            value = el.value;
        }

        this.values[field.key] = value;
    }

    /**
     * Form validation
     */
    _validate() {
        let isValid = true;
        this.errors = {};

        this.fields.forEach(field => {
            const value = this.values[field.key];

            if (field.required) {
                if (field.type === 'checkbox') {
                    if (!value) {
                        this.errors[field.key] = 'Обязательное поле';
                        isValid = false;
                    }
                } else if (!value || String(value).trim() === '') {
                    this.errors[field.key] = 'Обязательное поле';
                    isValid = false;
                }
            }

            if (field.minLength && value && String(value).length < field.minLength) {
                this.errors[field.key] = `Минимум ${field.minLength} символов`;
                isValid = false;
            }

            if (field.maxLength && value && String(value).length > field.maxLength) {
                this.errors[field.key] = `Максимум ${field.maxLength} символов`;
                isValid = false;
            }
        });

        this._showErrors();
        return isValid;
    }

    /**
     * Show errors
     */
    _showErrors() {
        this.fields.forEach(field => {
            const errorEl = this.editBody.querySelector(`[data-js="error-${field.key}"]`);
            if (errorEl) {
                if (this.errors[field.key]) {
                    errorEl.textContent = this.errors[field.key];
                    errorEl.style.display = 'block';
                } else {
                    errorEl.textContent = '';
                    errorEl.style.display = 'none';
                }
            }

            const inputEl = this.editBody.querySelector(`[data-js="field-${field.key}"]`);
            if (inputEl) {
                if (this.errors[field.key]) {
                    inputEl.classList.add('error');
                } else {
                    inputEl.classList.remove('error');
                }
            }
        });
    }

    /**
     * Show an error under a field.
     *
     * Counterpart to _clearError(). Used by extraButtons handlers
     * to report failures.
     *
     * @param {string} key — field key
     * @param {string} msg — error message; empty string clears
     */
    _setError(key, msg) {
        if (!msg) {
            this._clearError(key);
            return;
        }

        this.errors[key] = msg;

        const errorEl = this.editBody.querySelector(`[data-js="error-${key}"]`);
        if (errorEl) {
            errorEl.textContent = msg;
            errorEl.style.display = 'block';
        }

        const inputEl = this.editBody.querySelector(`[data-js="field-${key}"]`);
        if (inputEl) {
            inputEl.classList.add('error');
        }
    }

    /**
     * Clear field error
     */
    _clearError(key) {
        const errorEl = this.editBody.querySelector(`[data-js="error-${key}"]`);
        if (errorEl) {
            errorEl.textContent = '';
            errorEl.style.display = 'none';
        }

        const inputEl = this.editBody.querySelector(`[data-js="field-${key}"]`);
        if (inputEl) {
            inputEl.classList.remove('error');
        }

        delete this.errors[key];
    }

    /**
     * Get form data
     */
    getData() {
        const data = {};
        this.fields.forEach(field => {
            const key = field.key;
            if (this.values[key] !== undefined) {
                data[key] = this.values[key];
            }
        });
        return data;
    }

    /**
     * Render a submission error in the form.
     *
     * Two error shapes are supported — see the class docstring for
     * the full description:
     *
     *   1. Plain Error — { message: "..." }
     *   2. Structured error — { detail: { code, message, action? } }
     *
     * This method has NO knowledge of specific error codes or
     * tariffs. Business logic (what "pages_exhausted" means, where
     * the balance page lives) is built on the backend, which
     * understands tariffs. This form is a generic renderer for the
     * payload shape.
     *
     * @param {Error} error — the error thrown by onSubmit
     */
    _showSubmitError(error) {
        const detail = error?.detail;

        let text = 'Ошибка сохранения';
        if (detail && typeof detail === 'object' && detail.message) {
            text = String(detail.message);
        } else if (error?.message) {
            text = String(error.message);
        }

        let action = null;
        if (detail && typeof detail === 'object' && detail.action) {
            const a = detail.action;
            if (a && typeof a.label === 'string' && typeof a.href === 'string') {
                action = { label: a.label, href: a.href };
            }
        }

        const box = document.createElement('div');
        box.className = 'edit-global-error';

        const textEl = document.createElement('div');
        textEl.className = 'edit-global-error__text';
        textEl.textContent = text;
        box.appendChild(textEl);

        if (action) {
            const link = document.createElement('a');
            link.className = 'edit-global-error__action';
            link.href = action.href;
            link.textContent = action.label;
            box.appendChild(link);
        }

        this.editBody.prepend(box);

        if (!action) {
            setTimeout(() => box.remove(), 3000);
        }
    }

    /**
     * Handle form submit
     */
    async _handleSubmit(e) {
        e.preventDefault();

        if (this.isSubmitting) return;

        if (!this._validate()) {
            const firstError = this.fields.find(f => this.errors[f.key]);
            if (firstError) {
                const el = this.editBody.querySelector(`[data-js="field-${firstError.key}"]`);
                if (el) {
                    el.focus();
                }
            }
            return;
        }

        this.isSubmitting = true;
        const submitBtn = this.modalContent.querySelector('[data-js="edit-submit"]');
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.textContent = 'Сохранение...';
        }

        try {
            const data = this.getData();
            if (this.isEdit && this.initialData) {
                data.id = this.initialData.id;
            }

            if (this.onSubmit) {
                await this.onSubmit(data);
            }

            this.close();
        } catch (error) {
            console.error('[BaseCardsEdit] Submit error:', error);
            this._showSubmitError(error);
        }

        this.isSubmitting = false;
        if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = this.isEdit ? 'Сохранить' : 'Создать';
        }
    }

    /**
     * Bind events
     */
    _bindEvents() {
        const closeBtn = this.modalContent.querySelector('[data-js="edit-close"]');
        if (closeBtn) {
            closeBtn.addEventListener('click', () => this.close());
        }

        const cancelBtn = this.modalContent.querySelector('[data-js="edit-cancel"]');
        if (cancelBtn) {
            cancelBtn.addEventListener('click', () => {
                if (this.onCancel) {
                    this.onCancel();
                }
                this.close();
            });
        }

        const submitBtn = this.modalContent.querySelector('[data-js="edit-submit"]');
        if (submitBtn) {
            submitBtn.addEventListener('click', (e) => this._handleSubmit(e));
        }

        if (this.form) {
            this.form.addEventListener('submit', (e) => this._handleSubmit(e));
        }

        const overlay = this.modalOverlay.querySelector('[data-js="edit-overlay"]');
        if (overlay) {
            overlay.addEventListener('click', () => this.close());
        }

        this._escapeHandler = (e) => {
            if (e.key === 'Escape') {
                this.close();
            }
        };
        document.addEventListener('keydown', this._escapeHandler);
    }

    /**
     * Show modal
     */
    _showModal() {
        if (this.modalOverlay) {
            this.modalOverlay.classList.add('active');
            setTimeout(() => {
                const firstInput = this.editBody?.querySelector('.edit-input, .edit-checkbox');
                if (firstInput) {
                    firstInput.focus();
                }
            }, 100);
        }
    }

    /**
     * Hide modal
     */
    _hideModal() {
        if (this.modalOverlay) {
            this.modalOverlay.classList.remove('active');
            setTimeout(() => {
                if (this.modalOverlay) {
                    this.modalOverlay.remove();
                    this.modalOverlay = null;
                    this.modalContent = null;
                    this.editBody = null;
                    this.form = null;
                }
                if (this._escapeHandler) {
                    document.removeEventListener('keydown', this._escapeHandler);
                    this._escapeHandler = null;
                }
            }, 300);
        }
    }

    /**
     * Destroy
     */
    destroy() {
        this._hideModal();
    }
}