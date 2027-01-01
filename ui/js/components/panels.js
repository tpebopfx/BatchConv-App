import { $ } from './dom.js';
import { setPref } from '../core/preferences.js';
import { bridge, pref } from '../core/state.js';
import { filterLicenses, loadLicenses } from '../pages/licenses.js';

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
    const saved = setPref('hideWelcome', hide ? '1' : '0');
    $('hide-welcome').checked = saved ? hide : !hide;
    $('show-welcome').checked = !$('hide-welcome').checked;
  };
  $('hide-welcome').onchange = (event) => remember(event.target.checked);
  $('show-welcome').onchange = (event) => remember(!event.target.checked);
  $('welcome-language').onclick = () => $('language-button').click();
  $('welcome-theme').onclick = () => $('theme-button').click();
  $('license-filter').oninput = filterLicenses;
  $('license-retry').onclick = loadLicenses;
}

export { bindPanels };
