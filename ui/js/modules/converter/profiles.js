import { state } from '../../core/state.js';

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

const profileLabel = (p) => p.label.replace('16-bit', state.lang === 'ru' ? '16 бит' : '16-bit');

function configureProfiles(data) {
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
}

export { choose, compatible, configureProfiles, profileLabel, reconcileProfile };
