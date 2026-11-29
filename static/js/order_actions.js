// Give native form submissions immediate feedback without changing their data.
(() => {
    const desk = document.getElementById('orderTabsContent');
    const feedback = document.getElementById('order-action-feedback');
    if (!desk || !feedback) return;

    let pending = false;
    const originalLabels = new Map();

    desk.addEventListener('submit', event => {
        const form = event.target;
        if (event.defaultPrevented || form.method.toLowerCase() !== 'post') return;
        if (pending) {
            event.preventDefault();
            return;
        }
        const button = event.submitter || form.querySelector('button[type="submit"]');
        if (button?.dataset.confirm && !window.confirm(button.dataset.confirm)) {
            event.preventDefault();
            return;
        }

        pending = true;
        form.setAttribute('aria-busy', 'true');
        const label = button?.dataset.pendingLabel || 'Saving…';
        feedback.textContent = `${label} Please wait for the updated orders.`;
        feedback.hidden = false;
        desk.querySelectorAll('button[type="submit"]').forEach(control => {
            originalLabels.set(control, control.textContent);
            control.disabled = true;
        });
        if (button) button.textContent = label;
        // Keep inputs enabled: disabled fields are omitted from form submissions.
    });

    // Restore controls when the browser returns to this page from its back cache.
    window.addEventListener('pageshow', () => {
        pending = false;
        originalLabels.forEach((label, control) => {
            control.textContent = label;
            control.disabled = false;
        });
        originalLabels.clear();
        desk.querySelectorAll('form[aria-busy]').forEach(form => form.removeAttribute('aria-busy'));
        feedback.hidden = true;
    });

    // Optional Finished Bike Inventory lookup on Contacted pickup forms.
    if (typeof fetch === 'function') {
        const timers = new WeakMap();
        desk.addEventListener('change', event => {
            const checkbox = event.target;
            if (!checkbox || checkbox.name !== 'create_inventory') return;
            const fields = checkbox.closest('.bike-tag-create-wrap')?.querySelector('.bike-tag-create-fields');
            if (fields) fields.hidden = !checkbox.checked;
        });

        desk.addEventListener('input', event => {
            const input = event.target;
            if (!input || input.name !== 'bike_tag') return;
            const form = input.closest('.desk-pickup-form');
            if (!form) return;
            const box = form.querySelector('.bike-tag-suggestions');
            const status = form.querySelector('.bike-tag-status');
            const createWrap = form.querySelector('.bike-tag-create-wrap');
            const createBox = createWrap?.querySelector('input[name="create_inventory"]');
            const createFields = createWrap?.querySelector('.bike-tag-create-fields');
            if (!box || !status || !createWrap) return;

            clearTimeout(timers.get(input));
            const raw = (input.value || '').trim().replace(/^0+/, '');
            if (!raw || !/^\d+$/.test(raw)) {
                box.hidden = true;
                box.replaceChildren();
                status.textContent = '';
                createWrap.hidden = true;
                if (createBox) createBox.checked = false;
                if (createFields) createFields.hidden = true;
                return;
            }

            timers.set(input, setTimeout(async () => {
                try {
                    const response = await fetch(`/api/search_inventory_tags?q=${encodeURIComponent(raw)}`);
                    if (!response.ok) return;
                    const payload = await response.json();
                    const items = Array.isArray(payload) ? payload : (payload.results || []);
                    const exactPickedUp = Boolean(!Array.isArray(payload) && payload.exact_picked_up);
                    const current = (input.value || '').trim().replace(/^0+/, '');
                    if (current !== raw) return;
                    const exact = Array.isArray(items) && items.find(item => String(item.bike_tag) === raw);
                    if (exact) {
                        const details = [exact.shop_location, exact.make, exact.model, exact.colour, exact.wheel_size, exact.bike_type].filter(Boolean).join(' · ');
                        status.textContent = details ? `Available in inventory: ${details}` : 'Available in Finished Bike Inventory.';
                        createWrap.hidden = true;
                        if (createBox) createBox.checked = false;
                        if (createFields) createFields.hidden = true;
                    } else if (exactPickedUp) {
                        status.textContent = 'Already recorded on a completed order.';
                        createWrap.hidden = true;
                        if (createBox) createBox.checked = false;
                        if (createFields) createFields.hidden = true;
                    } else {
                        status.textContent = 'New tag — not in Finished Bike Inventory yet.';
                        createWrap.hidden = false;
                    }
                    if (!Array.isArray(items) || items.length === 0 || (items.length === 1 && exact)) {
                        box.hidden = true;
                        box.replaceChildren();
                        return;
                    }
                    box.replaceChildren(...items.map(item => {
                        const btn = document.createElement('button');
                        btn.type = 'button';
                        btn.className = 'list-group-item list-group-item-action text-start py-1 px-2';
                        const summary = [item.shop_location, item.make, item.model, item.colour, item.bike_type].filter(Boolean).join(' · ');
                        btn.textContent = summary ? `#${item.bike_tag} — ${summary}` : `#${item.bike_tag}`;
                        btn.addEventListener('mousedown', e => {
                            e.preventDefault();
                            input.value = String(item.bike_tag);
                            box.hidden = true;
                            box.replaceChildren();
                            status.textContent = summary ? `Available in inventory: ${summary}` : 'Available in Finished Bike Inventory.';
                            createWrap.hidden = true;
                            if (createBox) createBox.checked = false;
                            if (createFields) createFields.hidden = true;
                        });
                        return btn;
                    }));
                    box.hidden = false;
                } catch (_) { /* Manual bike tag entry always remains available. */ }
            }, 220));
        });

        desk.addEventListener('click', event => {
            if (event.target?.name === 'bike_tag' || event.target?.closest?.('.bike-tag-suggestions')) return;
            desk.querySelectorAll('.bike-tag-suggestions').forEach(box => {
                box.hidden = true;
                box.replaceChildren();
            });
        });
    }
})();
