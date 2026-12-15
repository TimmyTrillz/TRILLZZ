function renderOffline(s) {
  const o = s.offline_research || {}, c = o.counts || {};
  const card = document.createElement('article');
  card.className = 'ops-flow-card';
  const title = document.createElement('h3');
  title.textContent = 'Offline research';
  card.append(title);
  const state = document.createElement('p');
  const labels = {EMPTY:'No approved jobs queued', NO_INBOX:'Handoff folder not found',
    QUEUE_CHECKED:'Last queue check recorded', CHECKING:'Worker checking the queue', FAILED:'Worker reported a handoff error'};
  const age = Date.now() - Date.parse(o.heartbeat_at);
  const fresh = o.heartbeat_fresh === true && age >= -30000 && age <= 900000;
  state.textContent = (fresh ? (labels[o.status] || 'No handoff observed') : (o.heartbeat_at ? 'Last heartbeat stale or unverified' : 'No worker heartbeat observed')) +
    (o.global_dispatch_enabled === false ? '. Paid dispatch disabled.' : '. Paid dispatch status not confirmed off.');
  card.append(state);
  const tally = document.createElement('p');
  const n = k => Number.isSafeInteger(c[k]) && c[k] >= 0 ? c[k] : 0;
  tally.textContent = 'Last recorded pass: ' + n('entries') + ' entries checked, ' + n('verified_receipts') +
    ' verified receipts, ' + n('completed_backtests') + ' new priced replays, ' + n('zero_trade_replays') +
    ' zero-trade replays, ' + n('cached') + ' cached, ' + n('blocked') + ' blocked or unverified. A replay is not validation.';
  card.append(tally);
  document.querySelector('#ops-body').append(card);
}
