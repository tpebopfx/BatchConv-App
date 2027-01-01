import { $, action, el, showToast } from '../components/dom.js';
import { api, discardNativeImport } from '../core/api.js';
import { comparison, formatSize } from '../core/format.js';
import { errorText, state, t, terminal, uid } from '../core/state.js';
import { saveResult } from '../integrations/exports.js';
import { renderQueue } from '../modules/converter/queue.js';
import { renderEncoder } from '../modules/encoder/workspace.js';

async function loadHistory(before = '') {
  const list = $('history-list'),
    seq = (state.historySeq = uid());
  try {
    const result = await api(
      '/api/history?limit=50' + (before ? '&before=' + encodeURIComponent(before) : ''),
    );
    if (state.historySeq !== seq) return;
    if (!before) list.replaceChildren();
    $('next-page')?.remove();
    if (!result.items.length && !before) list.append(el('div', 'empty-state', t('noHistory')));
    for (const r of result.items) {
      const card = el('div', 'history-card'),
        copy = el('div', 'history-copy');
      copy.append(
        el('strong', '', r.output_name || r.original_name),
        el('span', '', t(r.status) + ' · ' + formatSize(r.output_bytes)),
      );
      if (r.error_code) copy.append(el('span', '', errorText(r.error_code)));
      const report = r.result_metadata;
      if (report?.input || report?.size_reduction_percent != null)
        copy.append(el('span', '', comparison(report)));
      card.append(copy);
      if (r.result_available)
        card.append(action(t('common.save'), () => saveResult(r.job_id, r.output_name)));
      list.append(card);
    }
    if (result.next_cursor) {
      const next = action(t('more'), () => loadHistory(result.next_cursor));
      next.id = 'next-page';
      list.append(next);
    }
  } catch (e) {
    showToast(errorText(e.message));
  }
}
async function clearHistory() {
  if (!window.confirm(t('confirmClearHistory'))) return;
  try {
    await api('/api/history/terminal', { method: 'DELETE' });
    for (const i of state.items) if (terminal(i.status)) discardNativeImport(i.nativeImportId);
    state.items = state.items.filter((i) => !terminal(i.status));
    state.encoder.results = [];
    renderEncoder();
    renderQueue();
    await loadHistory();
  } catch (e) {
    showToast(errorText(e.message));
  }
}

export { clearHistory, loadHistory };
