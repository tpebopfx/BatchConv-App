import { $, showToast } from './js/components/dom.js';
import { bindPanels } from './js/components/panels.js';
import { api, discardNativeImport } from './js/core/api.js';
import { control } from './js/core/jobs.js';
import { switchTab } from './js/core/navigation.js';
import { renderLanguage, setPref } from './js/core/preferences.js';
import { I18N, bridge, errorText, loadMessages, state } from './js/core/state.js';
import { bindAndroid } from './js/integrations/android.js';
import { handoff } from './js/integrations/colab.js';
import { createZip } from './js/integrations/exports.js';
import { refreshHandoffs } from './js/integrations/selection.js';
import { choose, compatible, configureProfiles, reconcileProfile } from './js/modules/converter/profiles.js';
import { addFiles, renderQueue, startBatch } from './js/modules/converter/queue.js';
import { analyze, loadEncoderCapabilities, renderEncoder, startEncoderJob } from './js/modules/encoder/workspace.js';
import { clearHistory, loadHistory } from './js/pages/history.js';

async function init() {
  await loadMessages();
  state.token = bridge ? bridge.getApiToken() : (await (await fetch('/api/dev-config')).json()).token;
  const data = await api('/api/formats');
  configureProfiles(data);
  $('app-version').textContent = 'BATCHCONV / ' + data.app_version;
  document.querySelector('.build-label').textContent = 'BatchConv · ' + data.app_version;
  $('runtime').textContent = JSON.stringify(data.runtime, null, 2);
  state.limit = data.max_batch_files;
  state.max = data.max_file_bytes;
  $('supported-inputs').textContent = [...new Set(state.profiles.flatMap((p) => p.input_extensions))]
    .sort()
    .join(' · ');
  bindEvents();
  renderLanguage();
  if (!$('hide-welcome').checked) {
    $('welcome').showModal();
    document.documentElement.classList.add('dialog-open');
  }
  bridge?.uiReady();
  loadEncoderCapabilities();
}

function bindEvents() {
  bindPanels();
  document.querySelectorAll('[data-tab]').forEach((n) => (n.onclick = () => switchTab(n.dataset.tab)));
  document.querySelector('.brand').onclick = () => switchTab('converter');
  $('language-button').onclick = () => setPref('lang', state.lang === 'ru' ? 'en' : 'ru');
  $('theme-button').onclick = () => setPref('theme', state.theme === 'dark' ? 'light' : 'dark');
  $('file-input').onchange = (e) => {
    addFiles([...e.target.files]);
    e.target.value = '';
  };
  $('drop-zone').ondragover = (e) => e.preventDefault();
  $('drop-zone').ondrop = (e) => {
    e.preventDefault();
    addFiles([...e.dataTransfer.files]);
  };
  $('encoder-file-input').onchange = (e) => {
    if (e.target.files[0]) analyze(e.target.files[0]);
    e.target.value = '';
  };
  $('clear-button').onclick = () => {
    state.items.forEach((i) => discardNativeImport(i.nativeImportId));
    state.items = [];
    state.skipped = 0;
    renderQueue();
  };
  $('start-button').onclick = startBatch;
  $('zip-button').onclick = createZip;
  $('converter-provider').onchange = (event) => {
    state.remote = event.target.value === 'colab';
    state.profiles = state.remote ? state.portable : state.localProfiles;
    $('supported-inputs').textContent = [...new Set(state.profiles.flatMap((p) => p.input_extensions))]
      .sort()
      .join(' · ');
    $('profile-hint').dataset.i18n = state.remote ? 'portableHint' : 'profileHint';
    for (const i of state.items.filter((i) => !i.jobId)) {
      reconcileProfile(i);
    }
    renderLanguage();
  };
  $('profile-select').onchange = (e) => {
    for (const item of state.items.filter(
      (i) => !i.jobId && (!e.target.value || compatible(i).some((p) => p.id === e.target.value)),
    ))
      choose(item, e.target.value);
    renderQueue();
  };
  $('cancel-button').onclick = () => {
    state.cancel = true;
    state.items.forEach((i) => control(i, 'cancel'));
  };
  $('pause-button').onclick = () =>
    state.items.forEach((i) => {
      if (i.can_pause || i.can_resume) control(i, i.can_resume ? 'resume' : 'pause');
    });
  $('refresh-history').onclick = () => loadHistory();
  $('clear-history').onclick = clearHistory;
  $('encoder-start').onclick = startEncoderJob;
  $('encoder-pause').onclick = () => control(state.encoder, state.encoder.can_resume ? 'resume' : 'pause');
  $('encoder-cancel').onclick = () => control(state.encoder, 'cancel');
  $('clear-source').onclick = () => {
    discardNativeImport(state.encoder.inputId);
    state.encoder = {};
    $('pack-video').checked = false;
    renderEncoder();
  };
  $('encoder-colab-open').onclick = () => handoff(false);
  $('pack-video').onchange = renderQueue;
  $('page-encoder').addEventListener('input', refreshHandoffs);
  $('queue-colab').onclick = () => handoff(true);
  document.querySelectorAll('#page-encoder select,#page-encoder input:not([type=file])').forEach(
    (n) =>
      (n.onchange = () => {
        if (n.id === 'encoder-resolution') state.encoder.resolution = n.value;
        state.encoder.error = null;
        renderEncoder();
      }),
  );
}

bindAndroid();
init().catch(() => {
  if (I18N) showToast(errorText('startup_failed'));
});
