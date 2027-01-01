import { state } from './state.js';

const apiBase = location.origin;
async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  headers.set('X-App-Token', state.token);
  if (options.json !== undefined) {
    headers.set('Content-Type', 'application/json');
    options.body = JSON.stringify(options.json);
    delete options.json;
  }
  const abort = new AbortController();
  const limit = setTimeout(() => abort.abort(), options.method === 'POST' ? 180000 : 20000);
  try {
    const response = await fetch(`${apiBase}${path}`, {
      ...options,
      signal: abort.signal,
      headers,
      cache: 'no-store',
      credentials: 'same-origin',
    });
    const type = response.headers.get('content-type') || '';
    const payload = type.includes('application/json') ? await response.json() : null;
    if (!response.ok) {
      const error = new Error(payload?.error || `http_${response.status}`);
      error.status = response.status;
      throw error;
    }
    return payload;
  } catch (err) {
    if (!err.status) throw new Error('connection_failed');
    throw err;
  } finally {
    clearTimeout(limit);
  }
}

function discardNativeImport(importId) {
  if (!importId || !state.token) return;
  api(`/api/imports/${encodeURIComponent(importId)}`, { method: 'DELETE' }).catch(() => {});
}

function probeVideo(file) {
  if (file.import_id)
    return api('/api/encoder/analyze/import', {
      method: 'POST', json: { import_id: file.import_id, original_name: file.name },
    });
  const form = new FormData();
  form.set('file', file);
  return api('/api/encoder/analyze', { method: 'POST', body: form });
}

export { api, apiBase, discardNativeImport, probeVideo };
