'use strict';
const $ = (id) => document.getElementById(id);
const bridge = window.AndroidBridge;
const apiBase = location.origin;
const pref = (key, fallback) => {
  try {
    return bridge?.getPreference(key) || localStorage.getItem('batchconv.' + key) || fallback;
  } catch {
    return fallback;
  }
};
const state = {
  lang: pref('lang', 'ru'),
  theme: pref('theme', 'dark'),
  profiles: [],
  items: [],
  encoder: {},
  limit: 20,
  skipped: 0,
};
const terminal = (s) => ['completed', 'failed', 'cancelled'].includes(s);
const uid = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (v) => v.toString(16).padStart(2, '0')).join('');
let I18N;
const t = (key, values = {}) =>
  (I18N[state.lang][key] || I18N[state.lang].genericError).replace(/\{(\w+)\}/g, (_, k) => values[k] ?? '');
const errorText = (code) => t('error_' + code);
const el = (tag, cls, text = '') => {
  const n = document.createElement(tag);
  n.className = cls;
  n.textContent = text;
  return n;
};
const action = (text, fn, cls = 'text-button') => {
  const n = el('button', cls, text);
  n.type = 'button';
  n.onclick = fn;
  return n;
};
const number = (v) => new Intl.NumberFormat(state.lang, { maximumFractionDigits: 2 }).format(v);
const formatSize = (b) => {
  if (!Number.isFinite(b) || b < 0) return '—';
  const i = b >= 1e9 ? 3 : b >= 1e6 ? 2 : b >= 1000 ? 1 : 0;
  return (
    number(b / 1000 ** i) + ' ' + (state.lang === 'ru' ? ['Б', 'КБ', 'МБ', 'ГБ'] : ['B', 'KB', 'MB', 'GB'])[i]
  );
};
// The probe provides bounded integers. Long division avoids binary rounding;
// recurring decimals always retain the exact fraction next to the preview.
function rateValue(rate) {
  if (!rate) return '';
  const [n, d] = rate.split('/').map(Number);
  if (!Number.isSafeInteger(n) || !Number.isSafeInteger(d) || n <= 0 || d <= 0) return '';
  let divisor = d;
  for (const factor of [2, 5]) while (divisor % factor === 0) divisor /= factor;
  let digits = '', remainder = n % d;
  while (remainder && (divisor === 1 || digits.length < 6)) {
    remainder *= 10;
    digits += Math.floor(remainder / d);
    remainder %= d;
  }
  const decimal = digits ? (state.lang === 'ru' ? ',' : '.') + digits : '';
  return Math.floor(n / d) + decimal + (remainder ? '… FPS (' + rate + ')' : ' FPS');
}
function frameRate(video) {
  const avg = rateValue(video?.avg_frame_rate), nominal = rateValue(video?.r_frame_rate);
  if (!avg && !nominal) return t('common.unknown');
  const mark = video.frame_rate_estimated ? '≈' : '';
  if (avg && avg === nominal) return mark + avg;
  return [
    avg && t('fps.average', { value: mark + avg }),
    nominal && t('fps.nominal', { value: mark + nominal }),
  ].filter(Boolean).join(' · ');
}
function comparison(m) {
  const a = m?.input?.size_bytes,
    b = m?.output?.size_bytes;
  const pct = (x) => (Math.abs(x) < 0.01 ? '< ' + number(0.01) : number(Math.abs(x))) + '%';
  const change = (x) =>
    x === 0 ? t('encoder.unchanged') : t(x > 0 ? 'encoder.growth' : 'encoder.reduction', { percent: pct(x) });
  // Legacy reports with only a reduction use the opposite sign. Never override measured bytes.
  if (a == null && b == null && m?.size_change_percent == null && Number.isFinite(m?.size_reduction_percent))
    return change(-m.size_reduction_percent);
  if (!Number.isSafeInteger(a) || a <= 0 || !Number.isSafeInteger(b) || b <= 0)
    return t('encoder.sizeUnavailable');
  const delta = b - a,
    distance = Math.abs(delta);
  let msg =
    formatSize(a) +
    ' → ' +
    formatSize(b) +
    ' · ' +
    change((delta * 100) / a);
  if (delta) {
    const difference =
      distance * 10000 < a ? number(distance) + (state.lang === 'ru' ? ' Б' : ' B') : formatSize(distance);
    msg += ' (' + difference + ')';
  }
  const target = m.target_size_bytes;
  if (Number.isSafeInteger(target) && target > 0)
    msg +=
      ' · ' +
      (b === target
        ? t('encoder.onTarget')
        : t(b > target ? 'encoder.over' : 'encoder.under', { percent: pct(((b - target) * 100) / target) })) +
      (Math.abs(b - target) * 20 > target ? ' ⚠' : '');
  if (m.output.avg_frame_rate || m.output.r_frame_rate)
    msg += ' · ' + t('fps.output', { value: frameRate(m.output) });
  return msg;
}
function setPref(key, value) {
  state[key] = value;
  try {
    bridge?.setPreference(key, value);
    localStorage.setItem('batchconv.' + key, value);
  } catch {}
  renderLanguage();
}
function renderLanguage() {
  document.documentElement.lang = state.lang;
  document.documentElement.dataset.theme = state.theme;
  document.title = 'BatchConv · ' + t('title');
  $('welcome-language').textContent = state.lang.toUpperCase();
  $('welcome-theme').textContent = state.theme === 'dark' ? '☼' : '☾';
  $('license-filter').placeholder = t('licenses.search');
  document.querySelectorAll('[data-aria]').forEach((n) => n.setAttribute('aria-label', t(n.dataset.aria)));
  if (state.catalogReady) filterLicenses();
  else if (!$('license-retry').hidden) $('license-status').textContent = t('licenses.error');
  $('language-button').textContent = state.lang.toUpperCase();
  $('theme-icon').textContent = state.theme === 'dark' ? '☼' : '☾';
  document.querySelectorAll('[data-i18n]').forEach((n) => (n.textContent = t(n.dataset.i18n)));
  for (const [selector, key] of [
    ['#language-button', 'a11y.changeLanguage'],
    ['#theme-button', 'a11y.changeTheme'],
    ['.tabs', 'a11y.mainNav'],
    ['#overall-progress', 'a11y.progress'],
    ['#encoder-progress', 'encoderProgress'],
    ['.brand', 'nav.converter'],
  ])
    document.querySelector(selector).setAttribute('aria-label', t(key));
  for (const n of $('encoder-audio').options)
    n.textContent = n.value / 1000 + (state.lang === 'ru' ? ' кбит/с' : ' kbps');
  renderQueue();
  renderEncoder();
  if (!$('page-history').hidden) loadHistory();
}
async function init() {
  I18N = await (await fetch('/assets/messages.json')).json();
  state.token = bridge ? bridge.getApiToken() : (await (await fetch('/api/dev-config')).json()).token;
  const data = await api('/api/formats');
  state.localProfiles = data.profiles.filter((p) => p.enabled);
  state.profiles = state.localProfiles;
  const formats = {
    png: ['PNG', 'png'],
    bmp: ['BMP', 'bmp'],
    jpeg: ['JPEG', 'jpg'],
    webp: ['WebP', 'webp'],
    aac: ['AAC', 'aac'],
    mp3: ['MP3', 'mp3'],
    ogg_opus: ['Ogg Opus', 'ogg'],
    flac: ['FLAC', 'flac'],
    wav: ['WAV 16-bit', 'wav'],
    mp4_h264_aac: ['MP4 · H.264 / AAC', 'mp4'],
    mp4_mpeg4_aac: ['MP4 · MPEG-4 / AAC', 'mp4'],
    webm_vp9_opus: ['WebM · VP9 / Opus', 'webm'],
  };
  state.portable = Object.entries(data.portable).map(([id, input_extensions]) => {
    const [label, output] = formats[id.replace(/^(image_to_|audio_to_|video_)/, '')];
    return {
      id,
      label,
      output,
      input_extensions,
      family: id.split('_')[0],
      max_input_bytes: data.max_file_bytes,
    };
  });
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
function switchTab(name) {
  const fromMenu = $('side-menu').open;
  if (fromMenu) $('side-menu').querySelector('[data-dismiss]')?.click();
  document.querySelectorAll('.page').forEach((page) => {
    const active = page.id === `page-${name}`;
    page.hidden = !active;
    page.classList.toggle('is-visible', active);
  });
  document
    .querySelectorAll('[data-tab]')
    .forEach((button) => button.classList.toggle('is-active', button.dataset.tab === name));
  for (const button of document.querySelectorAll('.side-nav button, .tab')) {
    if (button.dataset.tab === name) button.setAttribute('aria-current', 'page');
    else button.removeAttribute('aria-current');
  }
  if (fromMenu || name === 'licenses') {
    window.scrollTo(0, 0);
    const title = $('page-' + name).querySelector('h1');
    title.tabIndex = -1;
    title.focus({ preventScroll: true });
  }
  if (name === 'licenses') loadLicenses();
  if (name === 'converter') renderQueue();
  if (name === 'history') loadHistory();
  if (name === 'encoder' && !state.caps) loadEncoderCapabilities();
}
function discardNativeImport(importId) {
  if (!importId || !state.token) return;
  api(`/api/imports/${encodeURIComponent(importId)}`, { method: 'DELETE' }).catch(() => {});
}
function formatTime(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return '—';
  const total = Math.ceil(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  return h
    ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
    : `${m}:${String(s).padStart(2, '0')}`;
}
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
function showToast(message) {
  const toast = $('toast');
  toast.textContent = message;
  toast.classList.add('is-visible');
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => toast.classList.remove('is-visible'), 2800);
}
function bindPanels() {
  for (const block of document.querySelectorAll('.social-links')) {
    block.append($('social-template').content.cloneNode(true));
    // Android routes same-frame links through the native allowlist.
    if (!bridge) for (const link of block.querySelectorAll('a')) link.target = '_blank';
  }
  const menu = $('side-menu');
  for (const dialog of [menu, $('welcome')]) {
    const close = () => {
      dialog.close();
      $('open-menu').setAttribute('aria-expanded', 'false');
      document.documentElement.classList.remove('dialog-open');
    };
    dialog.querySelectorAll('[data-dismiss]').forEach((button) => (button.onclick = close));
    dialog.addEventListener('cancel', (event) => {
      event.preventDefault();
      close();
    });
    dialog.addEventListener('click', (event) => {
      if (event.target === dialog) close();
    });
  }
  $('open-menu').onclick = () => {
    menu.showModal();
    $('open-menu').setAttribute('aria-expanded', 'true');
    document.documentElement.classList.add('dialog-open');
  };
  const hidden = pref('hideWelcome', '0') === '1';
  $('hide-welcome').checked = hidden;
  $('show-welcome').checked = !hidden;
  const remember = (hide) => {
    $('hide-welcome').checked = hide;
    $('show-welcome').checked = !hide;
    setPref('hideWelcome', hide ? '1' : '0');
  };
  $('hide-welcome').onchange = (event) => remember(event.target.checked);
  $('show-welcome').onchange = (event) => remember(!event.target.checked);
  $('welcome-language').onclick = () => $('language-button').click();
  $('welcome-theme').onclick = () => $('theme-button').click();
  $('license-filter').oninput = filterLicenses;
  $('license-retry').onclick = loadLicenses;
}

function filterLicenses() {
  if (!state.catalogReady) return;
  const query = $('license-filter').value.trim().toLowerCase();
  let count = 0;
  for (const group of $('license-list').children) {
    let visible = 0;
    for (const card of group.querySelectorAll('details')) {
      card.hidden = !card.dataset.search.includes(query);
      if (!card.hidden) visible++;
    }
    group.hidden = !visible;
    count += visible;
  }
  $('license-count').textContent = number(count);
  $('license-status').textContent = count ? '' : t('licenses.empty');
}

async function loadLicenseText(card, files, content) {
  if (!card.open || card.dataset.loaded) return;
  card.dataset.loaded = 'loading';
  content.dataset.i18n = 'licenses.loading';
  content.textContent = t('licenses.loading');
  try {
    const texts = await Promise.all(files.map(async (file) => {
      const response = await fetch('/license-text/' + encodeURIComponent(file));
      if (!response.ok) throw new Error('missing_notice');
      return response.text();
    }));
    delete content.dataset.i18n;
    content.replaceChildren();
    texts.forEach((text, i) => {
      if (files.length > 1) content.append(el('strong', 'license-file', files[i]));
      content.append(el('pre', '', text));
    });
    card.dataset.loaded = 'ready';
  } catch {
    delete card.dataset.loaded;
    content.dataset.i18n = 'licenses.retryText';
    content.textContent = t('licenses.retryText');
  }
}

async function loadLicenses() {
  if (state.catalogReady || state.loadingCatalog) return;
  state.loadingCatalog = true;
  $('license-retry').hidden = true;
  $('license-status').textContent = t('licenses.loading');
  try {
    const response = await fetch('/assets/licenses.json');
    if (!response.ok) throw new Error('missing_index');
    const groups = await response.json();
    const list = document.createDocumentFragment();
    for (const [group, entries] of Object.entries(groups)) {
      const section = el('section', 'license-group');
      const title = el('h2', 'eyebrow', t('licenses.' + group));
      title.dataset.i18n = 'licenses.' + group;
      section.append(title);
      for (const entry of entries) {
        const card = el('details', 'license-card');
        card.dataset.search = (entry.name + ' ' + entry.license).toLowerCase();
        const summary = el('summary', '');
        summary.append(el('strong', '', entry.name), el('small', '', entry.license));
        const content = el('div', 'license-text');
        card.append(summary, content);
        card.ontoggle = () => loadLicenseText(card, entry.files, content);
        section.append(card);
      }
      list.append(section);
    }
    $('license-list').replaceChildren(list);
    state.catalogReady = true;
    filterLicenses();
  } catch {
    $('license-status').textContent = t('licenses.error');
    $('license-retry').hidden = false;
  } finally {
    state.loadingCatalog = false;
  }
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
window.batchConvOnNativeFilesImported = (files, rejected, section) => {
  if (section === 'encoder') {
    if (files[0]) analyze(files[0]);
    files.slice(1).forEach((f) => discardNativeImport(f.import_id));
    if (rejected) showToast(errorText('invalid_file'));
  } else addFiles(files, rejected);
};
function compatible(item) {
  return state.profiles.filter(
    (p) => p.input_extensions.includes(item.extension) && item.file.size <= p.max_input_bytes,
  );
}
function reconcileProfile(item) {
  const previous = item.profileId || item.unavailableId;
  if (previous && !compatible(item).some((p) => p.id === previous)) {
    item.unavailableId = previous;
    item.profileId = '';
    item.status = 'blocked';
    item.error = 'profile_unavailable';
    return;
  }
  if (!previous || item.unavailableId) choose(item, previous || '');
}
function choose(item, id = '') {
  item.unavailableId = null;
  const list = compatible(item);
  const defaults = {
    image: ['image_to_png', 'image_to_webp'],
    video: ['video_mp4_h264_aac'],
    audio: item.extension === '.wav' ? ['audio_to_flac', 'audio_to_mp3', 'audio_to_aac'] : ['audio_to_wav'],
  };
  const best = defaults[list[0]?.family]?.find((key) => list.some((p) => p.id === key));
  item.profileId = id || best || (list[0]?.family === 'video' ? '' : list[0]?.id) || '';
  item.error =
    item.file.size > state.max
      ? 'file_too_large'
      : !list.length
        ? 'unsupported_format'
        : !item.profileId
          ? 'profile_unavailable'
          : null;
  item.status = item.error ? 'blocked' : 'ready';
  item.requestId = null;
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
function queueRate(item) {
  if (item.probing) return t('fps.reading');
  return t('fps.input', { value: frameRate(item.result_metadata?.input || item.video) });
}
// Limit simultaneous copies and probes on low-memory devices. A completed
// browser import can also feed the job or handoff without uploading twice.
let nextProbe = Promise.resolve();
function scheduleProbe(item) {
  item.probing = true;
  item.probe = nextProbe = nextProbe.then(async () => {
    if (!state.items.includes(item)) return;
    try {
      const data = await probeVideo(item.file);
      if (!state.items.includes(item)) {
        if (!item.file.import_id) discardNativeImport(data.input_id);
        return;
      }
      item.nativeImportId = data.input_id;
      item.video = data.analysis?.video;
    } catch {
      // A missing preview must not disable a compatible profile or manual handoff.
      item.video = null;
    } finally {
      item.probing = false;
      const node = $('rate-' + item.localId);
      if (node) node.textContent = queueRate(item);
    }
  });
}
function addFiles(files, rejected = 0) {
  state.skipped += rejected;
  for (const file of files) {
    if (!file.size || state.items.length >= state.limit) {
      discardNativeImport(file.import_id);
      state.skipped++;
      continue;
    }
    const item = {
      file,
      extension: file.name.match(/\.[^.]+$/)?.[0].toLowerCase(),
      localId: uid(),
      nativeImportId: file.import_id,
    };
    choose(item);
    state.items.push(item);
    if (compatible(item).some((p) => p.family === 'video')) scheduleProbe(item);
  }
  renderQueue();
}
const profileLabel = (p) => p.label.replace('16-bit', state.lang === 'ru' ? '16 бит' : '16-bit');
function renderQueue() {
  refreshHandoffs();
  const items = state.items,
    idle = items.filter((i) => !i.jobId),
    ready = idle.filter((i) => i.profileId && !i.error);
  $('empty-queue').hidden = !!items.length;
  $('skipped').textContent = state.skipped ? t('converter.skipped', { count: state.skipped }) : '';
  $('queue-count').textContent = items.length;
  $('clear-button').disabled = !!state.packing || !!state.running || !items.length;
  $('converter-provider').disabled = !!state.running || !!state.packing;
  $('start-button').hidden = !!state.remote;
  $('start-button').disabled = !!state.remote || !!state.running || !ready.length;
  $('start-button').lastElementChild.textContent = items.length
    ? t('converter.startReady', { count: ready.length })
    : t('start');
  const mix = $('pack-video');
  $('pack-video-row').hidden = !state.remote || !state.encoder.inputId;
  mix.disabled = !!state.packing || items.filter((i) => i.profileId).length >= state.limit;
  if ($('pack-video-row').hidden || (mix.disabled && !state.packing)) mix.checked = false;
  $('pack-name').textContent = state.encoder.originalName || '';
  $('queue-colab').disabled =
    !!state.running || !!state.packing || (!mix.checked && !items.some((i) => i.profileId));
  $('zip-button').disabled = !!state.running || !items.some((i) => i.status === 'completed');
  const common = $('profile-select');
  const candidates = state.profiles.filter((p) => idle.some((i) => compatible(i).includes(p)));
  common.replaceChildren(
    new Option(t('converter.auto'), ''),
    ...candidates.map((p) => new Option(profileLabel(p), p.id)),
  );
  common.disabled = !!state.running || !candidates.length;
  if (idle.length && idle.every((i) => i.profileId === idle[0].profileId)) common.value = idle[0].profileId;
  const list = $('file-list');
  list.replaceChildren();
  for (const i of items) {
    const card = el('div', 'file-card'),
      main = el('div', 'file-main'),
      p = state.profiles.find((p) => p.id === i.profileId);
    main.append(
      el('strong', 'file-name', i.file.name),
      el(
        'span',
        'file-meta',
        formatSize(i.file.size) + ' · ' + t(i.reconnecting ? 'stage.reconnecting' : i.status),
      ),
    );
    if (i.probe) {
      const rate = el('span', 'file-meta file-fps', queueRate(i));
      rate.id = 'rate-' + i.localId;
      main.append(rate);
      if (i.status === 'completed' && i.result_metadata?.output)
        main.append(el('span', 'file-meta output-fps', t('fps.output', { value: frameRate(i.result_metadata.output) })));
    }
    if (i.reconnect) main.append(el('p', 'hint', t('noLink')), action(t('retryLink'), i.reconnect));
    if (i.error) main.append(el('p', 'hint', errorText(i.error)));
    if (!i.jobId && compatible(i).length) {
      const select = el('select', 'select-control item-profile');
      select.setAttribute('aria-label', t('outputProfile') + ' · ' + i.file.name);
      if (!p) select.append(new Option(t('converter.compatible'), ''));
      compatible(i).forEach((opt) => select.append(new Option(profileLabel(opt), opt.id)));
      select.value = i.profileId;
      select.disabled = !!state.running;
      select.onchange = () => {
        choose(i, select.value);
        renderQueue();
      };
      main.append(select);
    }
    if (p) {
      const note = ['jpg', 'bmp'].includes(p.output)
        ? 'flat'
        : p.output === 'wav'
          ? 'pcm'
          : !['flac', 'png'].includes(p.output)
            ? 'lossy'
            : null;
      main.append(
        el(
          'span',
          'file-meta',
          '→ ' +
            (i.outputName || i.file.name.replace(/\.[^.]+$/, '.' + p.output)) +
            (note ? ' · ' + t(note) : ''),
        ),
      );
    }
    card.append(el('span', 'file-icon', i.extension?.slice(1, 6) || '—'), main);
    if (i.status === 'completed') card.append(action('↓', () => downloadItem(i.localId), 'remove-file'));
    else if (state.running && Number.isFinite(i.progress))
      card.append(el('span', 'file-status', number(i.progress) + '%'));
    if (!state.running) {
      if ((i.error || i.status === 'cancelled') && p)
        main.append(
          action(t('common.retry'), () => {
            i.error = null;
            i.jobId = null;
            i.status = 'ready';
            i.progress = null;
            renderQueue();
          }),
        );
      card.append(
        action(
          '×',
          () => {
            discardNativeImport(i.nativeImportId);
            state.items = items.filter((x) => x !== i);
            renderQueue();
          },
          'remove-file',
        ),
      );
    }
    for (const btn of card.querySelectorAll('.remove-file'))
      btn.setAttribute(
        'aria-label',
        t(btn.textContent === '×' ? 'a11y.removeFile' : 'a11y.saveFile', { name: i.file.name }),
      );
    list.append(card);
  }
  const done = items.filter((i) => terminal(i.status));
  $('progress-panel').hidden = !state.running && !done.length;
  $('overall-value').textContent = done.length + ' / ' + items.filter((i) => i.status !== 'blocked').length;
  $('overall-progress').value = items.length
    ? items.reduce((a, i) => a + (terminal(i.status) ? 100 : i.progress || 0), 0) /
      Math.max(1, items.filter((i) => i.status !== 'blocked').length)
    : 0;
  $('progress-stage').textContent = ['completed', 'failed', 'cancelled', 'blocked']
    .map((s) => t(s) + ' ' + items.filter((i) => i.status === s).length)
    .join(' · ');
  const active = items.find((i) => i.can_pause || i.can_resume);
  $('progress-eta').textContent = formatTime(active?.eta_seconds);
  $('pause-button').disabled = !active;
  $('pause-button').textContent = t(active?.can_resume ? 'resume' : 'pause');
  $('cancel-button').disabled = !state.running;
}
async function control(item, action) {
  if (!item.jobId || terminal(item.status)) return;
  try {
    await api('/api/jobs/' + item.jobId + '/control', { method: 'POST', json: { action } });
  } catch (e) {
    if (e.message !== 'invalid_transition') showToast(errorText(e.message));
  }
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
async function postJob(path, options, item) {
  item.requestId ||= uid();
  for (let retry = 0; ; retry++) {
    try {
      return await api(path, { ...options, headers: { 'Idempotency-Key': item.requestId } });
    } catch (e) {
      if (e.status || retry >= 2) throw e;
      await wait(500 * (retry + 1));
    }
  }
}
async function poll(item, render) {
  let failures = 0;
  while (!terminal(item.status)) {
    try {
      const job = await api('/api/jobs/' + item.jobId);
      Object.assign(item, job, { outputName: job.output_name, error: job.error_code, reconnecting: false });
      failures = 0;
    } catch (e) {
      if (e.status === 404) {
        item.status = 'failed';
        item.error = 'job_not_found';
        break;
      }
      item.reconnecting = true;
      failures++;
      if (failures >= 4) {
        await new Promise((resolve) => {
          item.reconnect = resolve;
          render();
        });
        item.reconnect = null;
        failures = 0;
      }
    }
    render();
    if (!terminal(item.status)) await wait(Math.min(5000, 500 * (failures + 1)));
  }
  item.requestId = null;
}
async function startBatch() {
  if (state.running) return;
  state.running = true;
  state.cancel = false;
  renderQueue();
  const polls = [];
  try {
    for (const i of state.items.filter((i) => !i.jobId && i.profileId && !i.error)) {
      if (state.cancel) {
        i.status = 'cancelled';
        continue;
      }
      i.status = 'preparing';
      renderQueue();
      try {
        if (i.probe) await i.probe;
        if (state.cancel) {
          i.status = 'cancelled';
          continue;
        }
        const form = new FormData();
        form.set('profile_id', i.profileId);
        if (!i.nativeImportId) form.set('file', i.file);
        const job = await postJob(
          i.nativeImportId ? '/api/jobs/import' : '/api/jobs',
          i.nativeImportId
            ? {
                method: 'POST',
                json: {
                  profile_id: i.profileId,
                  original_name: i.file.name,
                  import_id: i.nativeImportId,
                  retain: true,
                },
              }
            : { method: 'POST', body: form },
          i,
        );
        i.jobId = job.job_id;
        i.mime = state.profiles.find((p) => p.id === i.profileId).mime;
        i.status = 'queued';
        if (state.cancel) await control(i, 'cancel');
        polls.push(poll(i, renderQueue));
      } catch (e) {
        i.status = 'failed';
        i.error = e.message;
      }
    }
    await Promise.all(polls);
  } finally {
    state.running = false;
    renderQueue();
  }
}
async function loadEncoderCapabilities() {
  try {
    state.caps = await api('/api/encoder/capabilities');
  } catch {
    state.caps = { profiles: [], video_encoders: [], filters: [] };
  }
  renderEncoder();
}
const strictMode = () => ['encoder_lossless', 'encoder_remux'].includes($('encoder-mode').value);
function encoderOptions() {
  const options = { preserve_metadata: $('metadata').checked };
  if (strictMode()) return options;
  Object.assign(options, {
    resolution: $('encoder-resolution').value,
    quality_preset: $('encoder-quality').value,
    speed_preset: $('encoder-speed').value,
    fps: Number($('encoder-fps').value) || 'source',
    audio_bitrate: Number($('encoder-audio').value),
    hdr_to_sdr: $('encoder-hdr').checked,
  });
  if ($('encoder-mode').value === 'encoder_compress_target')
    options.target_size_bytes = Math.round(Number($('encoder-target-size').value) * 1000000);
  return options;
}
async function analyze(file) {
  if (state.encoder.busy) {
    discardNativeImport(file.import_id);
    return;
  }
  discardNativeImport(state.encoder.inputId);
  $('pack-video').checked = false;
  const e = (state.encoder = { originalName: file.name, inputSize: file.size, analyzing: true });
  e.portableName = file.name;
  $('encoder-fps').value = 'source';
  $('encoder-hdr').checked = false;
  $('legacy').checked = false;
  renderEncoder();
  try {
    const data = await probeVideo(file);
    if (state.encoder !== e) {
      discardNativeImport(data.input_id);
      return;
    }
    e.analysis = data.analysis;
    e.sizes = data.resolutions || {};
    e.resolution = e.sizes['1080p'] || !Object.keys(e.sizes).length ? '1080p' : 'source';
    e.inputId = data.input_id;
    e.originalName = data.original_name;
  } catch (err) {
    e.error = err.message;
    discardNativeImport(file.import_id);
  } finally {
    e.analyzing = false;
    renderEncoder();
  }
}
function bitrateFloor(e, preset) {
  const shortSide = Math.min(...(e.sizes?.[preset] || []));
  const limit = preset === 'source' ? shortSide : parseInt(preset, 10);
  return limit <= 360 ? 150000 : limit <= 480 ? 250000 : limit <= 720 ? 450000
    : limit <= 1080 ? 900000 : limit <= 1440 ? 1800000 : 3000000;
}
function renderResolution(e, strict, lock) {
  const select = $('encoder-resolution');
  const video = e.analysis?.video;
  const sizes = e.sizes || {};
  const known = !!sizes.source;
  const choices = ['source', '1080p', '720p', '480p', '360p'];
  const presets = strict ? ['source'] : known ? choices.filter((value) => sizes[value])
    : e.inputId ? choices : [];
  const key = [state.lang, ...presets].join('|');
  if (select.dataset.options !== key) {
    select.replaceChildren(...presets.map((value) =>
      new Option(value === 'source' ? t('size.keep') : value, value)));
    select.dataset.options = key;
  }
  select.value = strict ? 'source' : e.resolution || 'source';
  select.disabled = lock || strict || presets.length < 2;
  const unknown = e.analyzing ? t('encoderAnalysing') : e.inputId ? t('common.unknown') : '—';
  const input = known ? [video.display_width || video.width, video.display_height || video.height] : null;
  const output = strict ? input : sizes[select.value];
  $('source-pixels').textContent = input ? input.join(' × ') : unknown;
  $('target-pixels').textContent = output ? output.join(' × ') : e.inputId ? unknown : '—';
  $('size-pair').classList.toggle('size-ready', !!e.inputId);
}

function renderEncoder() {
  const e = state.encoder,
    c = state.caps,
    a = e.analysis,
    v = a?.video;
  const mode = $('encoder-mode').value,
    strict = strictMode(),
    target = mode === 'encoder_compress_target';
  const legacy = c && !c.video_encoders.includes('libx264') && !strict;
  const remote = $('encoder-provider').value === 'colab_notebook';
  const lock = !!e.busy;
  $('encoder-provider-badge').textContent = t(remote ? 'encoderColab' : 'local');
  $('encoder-provider-note').textContent = t(remote ? 'encoderColabHint' : 'encoderLocalHint');
  $('encoder-mode-description').textContent = t(
    {
      encoder_compatibility: 'm1',
      encoder_compress_target: 'encoderTargetNote',
      encoder_compress_quality: 'm2',
      encoder_lossless: 'm4',
      encoder_remux: 'm5',
    }[mode],
  );
  $('encoder-analysis-panel').hidden = !e.originalName;
  $('encoder-analysis-status').textContent = t(
    e.analyzing ? 'encoderAnalysing' : a ? 'encoder.ready' : e.inputId ? 'encoder.fileReady' : 'failed',
  );
  $('encoder-file-size').textContent = formatSize(e.inputSize);
  const grid = $('encoder-analysis-grid');
  grid.replaceChildren();
  if (e.originalName) {
    const metrics = [
      ['file', e.originalName],
      ['size', formatSize(e.inputSize)],
    ];
    if (v)
      metrics.push(
        ['encoder.resolution', v.display_width + ' × ' + v.display_height],
        ['encoder.codec', v.codec],
        ['encoder.frameRate', frameRate(v)],
        ['encoder.duration', formatTime(a.duration_seconds)],
        ['encoder.bitDepth', v.bit_depth],
        ['encoder.orientation', v.rotation + '°'],
        ['tracks', a.audio.map((s) => s.codec).join(', ') || t('encoder.silent')],
        ['subs', String(a.subtitle_count)],
      );
    for (const [label, value] of metrics) {
      const cell = el('div', 'encoder-metric');
      cell.append(el('span', '', t(label)), el('strong', '', value || '—'));
      grid.append(cell);
    }
  }
  const warnings = $('encoder-analysis-warnings');
  warnings.replaceChildren();
  for (const w of a?.warnings || []) {
    if (strict && w !== 'subtitle_tracks_require_explicit_handling') continue;
    warnings.append(el('li', '', errorText(w)));
  }
  for (const node of document.querySelectorAll('#page-encoder input,#page-encoder select'))
    node.disabled = lock;
  $('clear-source').disabled = lock;
  $('encoder-target-wrap').hidden = !target;
  $('encoder-hdr-row').hidden = strict;
  $('legacy-row').hidden = !legacy || remote;
  for (const id of ['resolution', 'quality', 'speed', 'fps', 'audio'])
    $('encoder-' + id).disabled =
      lock ||
      strict ||
      (id === 'quality' && target) ||
      (id === 'speed' && legacy && !remote) ||
      (id === 'audio' && a && !a.audio.length);
  if (strict) $('encoder-fps').value = 'source';
  $('fps-hint').hidden = strict || $('encoder-fps').value === 'source';
  renderResolution(e, strict, lock);
  refreshHandoffs();
  const options = encoderOptions();
  let reason = null;
  const type = {
    encoder_lossless: 'lossless',
    encoder_remux: 'remux',
    encoder_compatibility: 'compatibility',
    encoder_compress_quality: 'quality',
    encoder_compress_target: 'target_size',
  }[mode];
  if (c && !remote) {
    if (!c.profiles.some((p) => p.mode === type || p.mode === type + '_limited'))
      reason = 'profile_unavailable';
    else if (e.inputId && !a) reason = 'analysis_unavailable';
    else if (
      mode === 'encoder_lossless' &&
      (v?.rotation || a?.subtitle_count || a?.audio.some((x) => /^fl|^dbl/.test(x.sample_fmt)))
    )
      reason = 'lossless_profile_unavailable';
    else if (a?.is_hdr && !strict)
      reason = !options.hdr_to_sdr
        ? 'hdr_requires_explicit_policy'
        : !['zscale', 'tonemap'].every((f) => c.filters.includes(f))
          ? 'hdr_tonemap_unavailable'
          : null;
  }
  let hint = !c
    ? t('encoderChecking')
    : remote
      ? t('colab.manual')
      : strict
        ? type === 'remux'
          ? 'MKV · ' + t('encoderModeRemux')
          : 'FFV1 / FLAC'
        : legacy
          ? 'MPEG-4 Part 2 / AAC'
          : 'MP4 · H.264 / AAC';
  if (!strict && !target && !remote && c)
    hint += legacy
      ? ' · q:v ' + { maximum: 2, high: 3, balanced: 5, smaller: 7 }[options.quality_preset]
      : ' · CRF ' + { maximum: 18, high: 20, balanced: 23, smaller: 27 }[options.quality_preset];
  if (target) {
    if (!$('encoder-target-size').checkValidity() || !options.target_size_bytes)
      reason = 'invalid_target_size';
    else if (a?.duration_seconds) {
      const rate =
        Math.floor((options.target_size_bytes * 8 * 0.985) / a.duration_seconds) -
        (a.audio.length ? options.audio_bitrate : 0);
      if (rate < 100000) reason = 'target_size_impossible_audio_budget';
      else
        hint +=
          ' · ' +
          number(rate / 1000) +
          (state.lang === 'ru' ? ' кбит/с' : ' kbps') +
          (rate < bitrateFloor(e, options.resolution) ? ' · ' + errorText('target_size_too_aggressive') : '');
    } else if (a && !remote) reason = 'duration_unknown_target_size_unavailable';
  }
  $('encoder-capability-note').textContent = hint + (reason ? ' · ' + errorText(reason) : '');
  $('encoder-start').disabled =
    lock || !e.inputId || !c || !!reason || (!!legacy && !$('legacy').checked) || remote;
  $('encoder-start').textContent = t(e.jobId && !lock ? 'common.retryJob' : 'encoderStart');
  $('encoder-colab-open').disabled = lock || !e.inputId || !!state.packing;
  $('attempt-note').textContent = e.error
    ? errorText(e.error)
    : e.reconnecting
      ? t('stage.reconnecting')
      : e.status
        ? t(e.status)
        : '';
  if (e.reconnect)
    $('attempt-note').replaceChildren(el('span', '', t('noLink')), action(t('retryLink'), e.reconnect));
  $('encoder-progress-panel').hidden = !e.status;
  if (Number.isFinite(e.progress)) $('encoder-progress').value = e.progress;
  else $('encoder-progress').removeAttribute('value');
  $('encoder-progress-value').textContent = Number.isFinite(e.progress) ? number(e.progress) + '%' : '—';
  $('encoder-progress-stage').textContent = t(
    {
      encoding_pass1: 'stage.encoding_pass1',
      encoding_pass2: 'stage.encoding_pass2',
      verifying: 'stage.verifying_output',
    }[e.stage] ||
      e.stage ||
      e.status ||
      'waiting',
  );
  $('encoder-progress-eta').textContent = formatTime(e.eta_seconds);
  $('encoder-pause').disabled = !(e.can_pause || e.can_resume);
  $('encoder-pause').textContent = t(e.can_resume ? 'resume' : 'pause');
  $('encoder-cancel').disabled = !e.can_cancel;
  const result = $('encoder-result');
  result.replaceChildren();
  result.hidden = !e.results?.length;
  for (const r of e.results || []) {
    const m = r.result_metadata;
    result.append(
      el(
        'strong',
        '',
        r.outputName + ' · ' + m.output.width + ' × ' + m.output.height + ' · ' + m.output.codec,
      ),
      el('p', '', comparison(m)),
      action(t('common.save'), () => saveResult(r.jobId, r.outputName)),
    );
  }
}
async function startEncoderJob() {
  const e = state.encoder;
  if (e.busy || $('encoder-start').disabled) return;
  const payload = {
    input_id: e.inputId,
    original_name: e.originalName,
    job_type: $('encoder-mode').value,
    options: encoderOptions(),
    allow_mpeg4: $('legacy').checked,
  };
  const fingerprint = JSON.stringify(payload);
  if (fingerprint !== e.fingerprint) e.requestId = null;
  Object.assign(e, {
    busy: true,
    status: 'preparing',
    stage: null,
    error: null,
    progress: null,
    fingerprint,
  });
  renderEncoder();
  try {
    const data = await postJob('/api/encoder/jobs', { method: 'POST', json: payload }, e);
    e.jobId = data.job_id;
    e.status = 'queued';
    await poll(e, renderEncoder);
    if (e.status === 'completed')
      (e.results ||= []).unshift({
        jobId: e.jobId,
        outputName: e.outputName,
        result_metadata: e.result_metadata,
      });
  } catch (err) {
    e.error = err.message;
    e.status = 'failed';
  } finally {
    e.busy = false;
    renderEncoder();
  }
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
// Capture exactly the two documents prepared by this request, including across retries.
// Fingerprint the actual selection, including identity of same-name replacements.
function handoffSelection(queue) {
  const video = !queue || $('pack-video').checked;
  return JSON.stringify([
    state.lang,
    queue && [state.remote, state.items.map((item) => [item.localId, item.profileId])],
    video && [state.encoder.inputId, $('encoder-provider').value, $('encoder-mode').value, encoderOptions()],
  ]);
}

function refreshHandoffs() {
  for (const queue of [true, false]) {
    const region = $(queue ? 'queue-handoff' : 'encoder-handoff');
    const pair = region.pair;
    if (!pair || pair.selection === handoffSelection(queue)) continue;
    if (pair.pending) {
      // A native picker may already have written half of this exact pair.
      pair.stale = true;
      pair.open.disabled = true;
      pair.notice.hidden = false;
    } else {
      region.replaceChildren();
      delete region.pair;
    }
  }
}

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
async function refreshLocalProfiles() {
  if (state.refreshing || state.running || state.packing || state.remote) return;
  state.refreshing = true;
  try {
    const data = await api('/api/formats');
    if (state.running || state.packing || state.remote) return;
    state.localProfiles = data.profiles.filter((p) => p.enabled);
    state.profiles = state.localProfiles;
    $('runtime').textContent = JSON.stringify(data.runtime, null, 2);
    $('supported-inputs').textContent = [...new Set(state.profiles.flatMap((p) => p.input_extensions))]
      .sort()
      .join(' · ');
    for (const i of state.items) {
      if (!i.jobId && ['blocked', 'ready'].includes(i.status)) reconcileProfile(i);
    }
    renderQueue();
  } catch (err) {
    showToast(errorText(err.message));
  } finally {
    state.refreshing = false;
  }
}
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
init().catch(() => {
  if (I18N) showToast(errorText('startup_failed'));
});
