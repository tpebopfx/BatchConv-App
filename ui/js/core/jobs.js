import { showToast } from '../components/dom.js';
import { api } from './api.js';
import { bridge, errorText, terminal, uid } from './state.js';

function requestNotifications() {
  // Optional on desktop, older WebViews and devices without notification access.
  try {
    bridge?.requestJobNotifications?.();
  } catch {
    // The foreground UI and local worker remain available.
  }
}

function seriesCancelled(submitted) {
  try {
    return submitted.has(bridge?.cancelledBatchJob?.());
  } catch {
    return false;
  }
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
        Object.assign(item, {
          status: 'failed',
          stage: 'failed',
          error: 'job_not_found',
          progress: null,
          eta_seconds: null,
          can_pause: false,
          can_resume: false,
          can_cancel: false,
          reconnecting: false,
        });
        render();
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

export { control, poll, postJob, requestNotifications, seriesCancelled };
