import { $, action, el, showToast } from '../../components/dom.js';
import { api, discardNativeImport, probeVideo } from '../../core/api.js';
import { formatSize, formatTime, frameRate, number } from '../../core/format.js';
import { control, poll, postJob, requestNotifications, seriesCancelled } from '../../core/jobs.js';
import { errorText, state, t, terminal, uid } from '../../core/state.js';
import { downloadItem } from '../../integrations/exports.js';
import { refreshHandoffs } from '../../integrations/selection.js';
import { choose, compatible, profileLabel, reconcileProfile } from './profiles.js';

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

async function startBatch() {
  if (state.running) return;
  requestNotifications();
  // Only IDs accepted during this run can cancel its unsubmitted tail.
  const submitted = new Set();
  const cancelled = () => state.cancel || seriesCancelled(submitted);
  state.running = true;
  state.cancel = false;
  renderQueue();
  const polls = [];
  try {
    for (const i of state.items.filter((i) => !i.jobId && i.profileId && !i.error)) {
      if (cancelled()) {
        i.status = 'cancelled';
        continue;
      }
      i.status = 'preparing';
      renderQueue();
      try {
        if (i.probe) await i.probe;
        if (cancelled()) {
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
        submitted.add(i.jobId);
        i.mime = state.profiles.find((p) => p.id === i.profileId).mime;
        i.status = 'queued';
        if (cancelled()) await control(i, 'cancel');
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

export { addFiles, refreshLocalProfiles, renderQueue, startBatch };
