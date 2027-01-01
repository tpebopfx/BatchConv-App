import { $, showToast } from '../components/dom.js';
import { savePreference, state, t } from './state.js';
import { renderQueue } from '../modules/converter/queue.js';
import { renderEncoder } from '../modules/encoder/workspace.js';
import { loadHistory } from '../pages/history.js';
import { filterLicenses } from '../pages/licenses.js';

function setPref(key, value) {
  if (!savePreference(key, value)) {
    showToast(t('settings.failed'));
    return false;
  }
  renderLanguage();
  return true;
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

export { renderLanguage, setPref };
