const bridge = window.AndroidBridge;
const allowed = { lang: ['ru', 'en'], theme: ['dark', 'light'], hideWelcome: ['0', '1'] };
function pref(key, fallback) {
  try {
    const value = bridge?.getPreference(key) || localStorage.getItem('batchconv.' + key);
    return allowed[key].includes(value) ? value : fallback;
  } catch {
    return fallback;
  }
}

function savePreference(key, value) {
  if (!allowed[key]?.includes(value)) return false;
  try {
    if (bridge) {
      bridge.setPreference(key, value);
      if (bridge.getPreference(key) !== value) return false;
    } else {
      localStorage.setItem('batchconv.' + key, value);
    }
  } catch {
    return false;
  }
  state[key] = value;
  return true;
}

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
async function loadMessages() {
  I18N = await (await fetch('/assets/messages.json')).json();
}
const t = (key, values = {}) =>
  (I18N[state.lang][key] || I18N[state.lang].genericError).replace(/\{(\w+)\}/g, (_, k) => values[k] ?? '');
const errorText = (code) => t('error_' + code);

export { I18N, bridge, errorText, loadMessages, pref, savePreference, state, t, terminal, uid };
