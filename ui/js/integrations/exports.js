import { showToast } from '../components/dom.js';
import { api, apiBase } from '../core/api.js';
import { bridge, errorText, state, t } from '../core/state.js';

async function downloadItem(localId) {
  const item = state.items.find((candidate) => candidate.localId === localId);
  if (!item || !item.jobId) return;
  if (window.AndroidBridge) {
    window.AndroidBridge.exportResult(
      item.jobId,
      item.outputName || 'BatchConv_Result.bin',
      item.mime || 'application/octet-stream',
    );
    showToast(t('exportStarted'));
    return;
  }
  try {
    await browserDownload(`/api/jobs/${encodeURIComponent(item.jobId)}/result`, item.outputName);
  } catch (error) {
    showToast(errorText(error.message));
  }
}
async function createZip() {
  const ids = state.items
    .filter((item) => item.status === 'completed' && item.jobId)
    .map((item) => item.jobId);
  if (!ids.length) return showToast(t('noCompleted'));
  try {
    const result = await api('/api/archives', { method: 'POST', json: { job_ids: ids } });
    if (window.AndroidBridge) {
      window.AndroidBridge.exportArchive(result.archive_id, result.output_name);
      showToast(t('exportStarted'));
    } else {
      await browserDownload(
        `/api/archives/${encodeURIComponent(result.archive_id)}/result`,
        result.output_name,
      );
    }
    showToast(t('zipReady'));
  } catch (error) {
    showToast(errorText(error.message));
  }
}
async function browserDownload(path, filename) {
  const response = await fetch(`${apiBase}${path}`, {
    headers: { 'X-App-Token': state.token },
    cache: 'no-store',
  });
  if (!response.ok) {
    let code = `http_${response.status}`;
    try {
      code = (await response.json()).error || code;
    } catch (_) {}
    throw new Error(code);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename || 'BatchConv_Result.bin';
  anchor.hidden = true;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 15000);
}

function saveResult(id, name) {
  const mime =
    state.localProfiles.find((p) => name.toLowerCase().endsWith('.' + p.output))?.mime ||
    {
      mkv: 'video/x-matroska',
      mp4: 'video/mp4',
      webm: 'video/webm',
      png: 'image/png',
      jpg: 'image/jpeg',
      bmp: 'image/bmp',
      webp: 'image/webp',
      flac: 'audio/flac',
      wav: 'audio/wav',
      mp3: 'audio/mpeg',
      aac: 'audio/aac',
      ogg: 'audio/ogg',
    }[name.split('.').pop().toLowerCase()] ||
    'application/octet-stream';
  if (bridge) bridge.exportResult(id, name, mime);
  else browserDownload('/api/jobs/' + id + '/result', name).catch((e) => showToast(errorText(e.message)));
}

export { createZip, downloadItem, saveResult };
