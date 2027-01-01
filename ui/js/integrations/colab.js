import { $, action, el, showToast } from '../components/dom.js';
import { api } from '../core/api.js';
import { bridge, errorText, state, t } from '../core/state.js';
import { handoffSelection } from './selection.js';
import { renderQueue } from '../modules/converter/queue.js';
import { encoderOptions } from '../modules/encoder/options.js';
import { renderEncoder } from '../modules/encoder/workspace.js';

function saveHandoffPair(region, open, manifest, notebook) {
  const pair = region.pair;
  pair.open = open;
  pair.pending = true;
  pair.notice = el('p', 'hint', t('handoff.previous'));
  pair.notice.dataset.i18n = 'handoff.previous';
  pair.notice.hidden = true;
  region.append(pair.notice);
  const status = el('p', 'hint');
  const retry = action('', () => {
    if (state.packing || !region.contains(retry)) return;
    save();
  });
  let jsonSaved = false, notebookSaved = false;
  function save() {
    state.packing = true;
    open.disabled = true;
    retry.hidden = true;
    status.dataset.i18n = 'export.saving';
    status.textContent = t(status.dataset.i18n);
    renderQueue();
    renderEncoder();
    const done = (ok, json = ok, book = ok, cancelled = false) => {
      if (window.batchConvHandoffSaved !== done) return;
      delete window.batchConvHandoffSaved;
      jsonSaved ||= json;
      notebookSaved ||= book;
      const complete = jsonSaved && notebookSaved;
      const partial = jsonSaved !== notebookSaved;
      pair.pending = !complete && partial;
      open.disabled = !complete || !!pair.stale;
      if (complete && pair.stale) {
        region.replaceChildren();
        delete region.pair;
      }
      status.dataset.i18n = complete ? 'savedPair'
        : partial ? 'error_handoff_partial'
        : cancelled ? 'export.cancelled' : 'error_export_failed';
      status.textContent = t(status.dataset.i18n);
      retry.hidden = complete;
      retry.dataset.i18n = partial ? (jsonSaved ? 'handoff.retryNotebook' : 'handoff.retryManifest')
        : 'common.retry';
      retry.textContent = t(retry.dataset.i18n);
      state.packing = false;
      renderQueue();
      renderEncoder();
    };
    window.batchConvHandoffSaved = done;
    try {
      if (jsonSaved) bridge.retryColabFile(false, notebook);
      else if (notebookSaved) bridge.retryColabFile(true, manifest);
      else bridge.saveColabHandoff(manifest, notebook);
    } catch {
      done(false);
    }
  }
  region.prepend(status);
  region.append(retry);
  save();
}

async function handoff(queue) {
  if (state.packing) return;
  state.packing = true;
  const region = $(queue ? 'queue-handoff' : 'encoder-handoff'),
    e = state.encoder;
  const selection = handoffSelection(queue);
  delete region.pair;
  region.replaceChildren(el('p', 'hint', t('export.saving')));
  renderEncoder();
  renderQueue();
  try {
    let response;
    if (queue) {
      await Promise.all(state.items.map((i) => i.probe));
      const form = new FormData();
      const items = state.items
        .filter((i) => i.profileId)
        .map((i, k) => {
          if (!i.nativeImportId) form.append(String(k), i.file);
          return { name: i.file.name, import_id: i.nativeImportId, profile_id: i.profileId };
        });
      if (state.remote && $('pack-video').checked && e.inputId) {
        items.push({
          name: e.portableName || e.originalName,
          import_id: e.inputId,
          job_type: $('encoder-mode').value,
          options: encoderOptions(),
        });
      }
      form.append('request', JSON.stringify({ items, locale: state.lang }));
      response = await api('/api/handoffs/colab', { method: 'POST', body: form });
    } else {
      response = await api('/api/encoder/colab-manifest', {
        method: 'POST',
        json: {
          input_id: e.inputId,
          original_name: e.portableName || e.originalName,
          job_type: $('encoder-mode').value,
          options: encoderOptions(),
        },
      });
    }
    const notebook = await fetch('/api/handoffs/colab/notebook', { headers: { 'X-App-Token': state.token } });
    if (!notebook.ok) throw new Error('encoder_notebook_unavailable');
    const text = await notebook.text(),
      manifest = JSON.stringify(response.manifest, null, 2);
    if (response.notebook_sha256) {
      const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
      if (
        Array.from(new Uint8Array(hash), (b) => b.toString(16).padStart(2, '0')).join('') !==
        response.notebook_sha256
      )
        throw new Error('notebook_mismatch');
    }
    if (selection !== handoffSelection(queue)) {
      region.replaceChildren();
      state.packing = false;
      return;
    }
    region.pair = { selection };
    region.replaceChildren(el('p', 'hint', t('encoderColabHow')));
    region.firstElementChild.dataset.i18n = 'encoderColabHow';
    const open = action(t('confirmed'), () => {
      if (!window.confirm(t('confirmFiles'))) return;
      if (bridge) bridge.openColabNotebook();
      else window.open('https://colab.research.google.com/#create=true', '_blank', 'noopener,noreferrer');
    });
    if (bridge) {
      saveHandoffPair(region, open, manifest, text);
    } else {
      for (const [name, content] of [
        ['BatchConv.ipynb', text],
        ['BatchConv.json', manifest],
      ]) {
        region.append(
          action(name, () => {
            const a = el('a', '');
            a.href = URL.createObjectURL(new Blob([content]));
            a.download = name;
            a.click();
            setTimeout(() => URL.revokeObjectURL(a.href), 30000);
            showToast(t('export.browser'));
          }),
        );
      }
    }
    open.dataset.i18n = 'confirmed';
    region.append(open);
  } catch (err) {
    region.replaceChildren(el('p', 'hint', errorText(err.message)));
    state.packing = false;
  } finally {
    if (!bridge) state.packing = false;
    renderQueue();
    renderEncoder();
  }
}

export { handoff };
