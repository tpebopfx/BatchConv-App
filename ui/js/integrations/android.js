import { $, showToast } from '../components/dom.js';
import { discardNativeImport } from '../core/api.js';
import { errorText, state } from '../core/state.js';
import { addFiles, refreshLocalProfiles } from '../modules/converter/queue.js';
import { analyze, loadEncoderCapabilities } from '../modules/encoder/workspace.js';
import { loadHistory } from '../pages/history.js';

function bindAndroid() {
  window.batchConvOnNativeFilesImported = (files, rejected, section) => {
    if (section === 'encoder') {
      if (files[0]) analyze(files[0]);
      files.slice(1).forEach((f) => discardNativeImport(f.import_id));
      if (rejected) showToast(errorText('invalid_file'));
    } else addFiles(files, rejected);
  };

  window.batchConvResume = () => {
    if (!state.token || !state.localProfiles) return;
    if (!$('page-history').hidden) loadHistory();
    for (const i of [...state.items, state.encoder]) i.reconnect?.();
    loadEncoderCapabilities();
    return refreshLocalProfiles();
  };
  window.addEventListener('pageshow', (e) => {
    if (e.persisted) window.batchConvResume();
  });
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) window.batchConvResume();
  });
}

export { bindAndroid };
