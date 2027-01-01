import { $ } from '../components/dom.js';
import { state } from '../core/state.js';
import { encoderOptions } from '../modules/encoder/options.js';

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

export { handoffSelection, refreshHandoffs };
