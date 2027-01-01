import { state, t } from './state.js';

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

export { comparison, formatSize, formatTime, frameRate, number };
