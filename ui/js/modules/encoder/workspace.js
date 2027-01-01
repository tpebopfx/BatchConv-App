import { $, action, el } from '../../components/dom.js';
import { api, discardNativeImport, probeVideo } from '../../core/api.js';
import { comparison, formatSize, formatTime, frameRate, number } from '../../core/format.js';
import { poll, postJob, requestNotifications } from '../../core/jobs.js';
import { errorText, state, t } from '../../core/state.js';
import { saveResult } from '../../integrations/exports.js';
import { refreshHandoffs } from '../../integrations/selection.js';
import { bitrateFloor, encoderOptions, renderResolution, strictMode } from './options.js';

async function loadEncoderCapabilities() {
  const request = (state.capabilityRequest = Symbol());
  let caps;
  try {
    caps = await api('/api/encoder/capabilities');
  } catch {
    caps = { profiles: [], video_encoders: [], filters: [] };
  }
  if (request !== state.capabilityRequest) return;
  state.caps = caps;
  renderEncoder();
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
  requestNotifications();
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

export { analyze, loadEncoderCapabilities, renderEncoder, startEncoderJob };
