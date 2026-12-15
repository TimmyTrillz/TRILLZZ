(()=>{
 const esc=v=>String(v??'').replace(/[&<>'"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
 const deck=document.createElement('section');deck.className='ops-deck';deck.setAttribute('aria-label','Live operations progress');
 deck.innerHTML=`<header class="ops-head"><div class="ops-title">Live operations deck</div><div class="ops-live">Auto-refreshing <span id="ops-fresh">—</span></div></header><div id="ops-body"><div class="ops-cell">Connecting to local controller…</div></div>`;
 document.querySelector('.stage').insertAdjacentElement('afterend',deck);
 const core=document.querySelector('.core-ball'), board=document.querySelector('.register');
 if(core&&board){core.closest('.orbital')?.removeAttribute('aria-hidden');board.id='strategy-board';board.tabIndex=-1;core.innerHTML='<button class="core-action" type="button" aria-label="Open candidate truth board"><b id="core-number">0</b><span>proven strategies</span><small>open board</small></button>';core.querySelector('button').addEventListener('click',()=>board.scrollIntoView({behavior:'smooth',block:'start'}));const style=document.createElement('style');style.textContent='.core-action{display:grid;width:100%;height:100%;place-content:center;border:0;border-radius:50%;color:inherit;background:transparent;font:inherit;text-align:center;cursor:pointer}.core-action:hover{background:rgba(78,231,223,.1)}.core-action:focus-visible{outline:3px solid #fff1a7;outline-offset:4px}.core-action span{display:block;margin-top:5px;color:#91a4bf;font-size:.58rem;font-weight:800;letter-spacing:.11em;text-transform:uppercase}.core-action small{display:block;margin-top:5px;color:#4ee7df;font-size:.55rem;font-weight:800;letter-spacing:.08em;text-transform:uppercase}';document.head.append(style)}
 const ago=t=>{if(!t)return 'no timestamp';const sec=Math.max(0,(Date.now()-new Date(t).getTime())/1000);return sec<60?`${Math.round(sec)}s ago`:sec<3600?`${Math.floor(sec/60)}m ago`:`${Math.floor(sec/3600)}h ago`};
 const render=s=>{const q=s.data_status?.evtradelabs_queue||{},done=q.target_done??q.done?.length??0,total=q.target_total??0,pct=q.target_percent??0,tracks=s.portfolio_tracks||[],pending=s.pending_tasks||[],last=s.last_task||{};const success=tracks.filter(x=>/^(VALIDATED_PROFITABLE|DEPLOYMENT_ELIGIBLE)$/i.test(x.state||'')).length;const price=s.data_status?.price_ready?.length||0,calendar=s.data_status?.calendar_ready?.length||0;const state=String(s.mode||'unknown').replaceAll('_',' ').toLowerCase();$('#ops-body').innerHTML=`<div class="ops-grid"><article class="ops-cell"><div class="ops-kicker">Price-data mission</div><strong class="ops-value">${done} / ${total||'?'} files</strong><div class="ops-progress" aria-label="Price data progress"><i style="width:${Math.min(100,pct)}%"></i></div><p class="ops-copy">${pct}% of the currently catalogued free M15 BID/ASK queue is validated. Last: ${esc(q.last||'waiting')}. Next: ${esc(q.next_file||'catalogue complete')}.</p></article><article class="ops-cell"><div class="ops-kicker">Controller right now</div><strong class="ops-value">${esc(state)}</strong><p class="ops-copy">Last finished: ${esc(last.task_id||'none')}<br>Exit: ${esc(last.exit_code??'—')} · ${s.calls_today} model calls today<br>${pending.length} task(s) still queued.</p></article><article class="ops-cell"><div class="ops-kicker">Truth board</div><strong class="ops-value">${success} real wins</strong><p class="ops-copy">${tracks.length} tracked routes. Only independently reproducible after-cost evidence can increase this number.</p></article></div><div class="ops-flow"><article class="ops-flow-card"><div class="ops-kicker">Movement feed</div><h3>What moved</h3><ul class="ops-list"><li><i></i><span>Price queue advanced: <b>${esc(q.last||'waiting')}</b></span></li><li><i></i><span>Calendar gate: <b>${calendar?'ready':'missing'}</b>; price gate: <b>${price?'ready':'building'}</b></span></li><li><i></i><span>Latest research action: <b>${esc(last.task_id||'no completed task')}</b></span></li></ul></article><article class="ops-flow-card"><div class="ops-kicker">Automatic path</div><h3>What happens next</h3><ul class="ops-list"><li><i></i><span>Download and validate <b>${esc(q.next_file||'the next catalogued file')}</b>.</span></li><li><i class="amber-dot"></i><span>${s.offline_research?.global_dispatch_enabled===false?'Paid dispatch is paused. Offline research uses its separate approved queue.':pending.length+' legacy tasks listed; see worker status for execution.'}</span></li><li><i class="amber-dot"></i><span>Backtests require approved data, a reviewed strategy, and an allocated trial.</span></li></ul></article></div>`;const stamp=q.updated||last.timestamp;document.querySelector('#ops-fresh').textContent=`updated ${ago(stamp)}`;document.querySelector('#ops-fresh').className=(Date.now()-new Date(stamp).getTime()>15*60*1000)?'ops-fresh ops-stale':'ops-fresh'};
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
  if (o.global_dispatch_enabled === false) {
    for (const [selector, value] of Object.entries({
      '#truth': 'Local research only. Paid dispatch, broker access and trade orders are off.',
      '#research-value': 'Offline only',
      '#research-copy': 'Paid dispatch is disabled. Only approved jobs can reach the offline replay runner.',
      '#hero-title': 'Offline research control room',
      '#runbook-title': 'The next eligible job needs an approved input and trial'
    })) {
      const element = document.querySelector(selector);
      if (element && element !== document.querySelector('#ops-body')) element.textContent = value;
    }
  }
  document.querySelector('#ops-body').append(card);
}

 async function load(){try{const r=await fetch(`status.json?ops=${Date.now()}`,{cache:'no-store'});if(!r.ok)throw Error();const s=await r.json();render(s);renderOffline(s);const b=s.research_baseline;if(b?.results){const card=document.createElement('article');card.className='ops-flow-card';const x=b.results.oos;card.textContent=`Research baseline (not validated): 2021 OOS ${x.trades} trades, ${x.net_pips} net pips after assumed costs, ${x.expectancy_pips} pips per trade. Same-engine replay matched; independent replay and broker parity remain outstanding.`;document.querySelector('#ops-body').append(card)}}catch{document.querySelector('#ops-body').innerHTML='<div class="ops-cell">Local status is temporarily unavailable. The controller is not being represented as idle.</div>'}}
 load();setInterval(load,20000);
})();
