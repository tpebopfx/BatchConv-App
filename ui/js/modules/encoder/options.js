import { $ } from '../../components/dom.js';
import { state, t } from '../../core/state.js';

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

export { bitrateFloor, encoderOptions, renderResolution, strictMode };
