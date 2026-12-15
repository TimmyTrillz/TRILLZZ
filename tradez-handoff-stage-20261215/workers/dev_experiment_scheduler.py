#!/usr/bin/env python3
"""Refresh research experiments when source/spec/code evidence changes."""
import json
from pathlib import Path
import hyp_bollinger_research as engine,hyp_bollinger_replay as replay,rsi_controls_audit,rsi_cost_stress
import channel_dev_research,channel_dev_independent,channel_cost_stress,bollinger_filter_diagnostic
import failed_break_dev,failed_break_independent,failed_break_cost_stress,channel_loss_diagnostic
import eur_ma_dev,eur_ma_independent,eur_ma_cost_stress,eur_ma_shared_bar_probe
import gbp_pullback_dev,gbp_pullback_independent,gbp_pullback_stress
import jpy_inside_dev,jpy_inside_independent,jpy_inside_stress,failed_break_histdata_replay
import jpy_transfer_dev,jpy_transfer_independent,jpy_transfer_stress,jpy_economics_diagnostic,histdata_signal_crosscheck
import truefx_overlap_experiment
import truefx_exception_diagnostic,session_fade_multiyear,session_fade_independent,session_fade_stress
import struct_0009_transfer
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
def run():
 results={}
 try:
  base=ROOT/'evidence/research-candidates/STRUCT-FX-0009-TRANSFER-2015-2019';report=read(base/'report.json');proof=read(base/'independent-replay.json')
  expected={'spec_sha256':engine.sha(ROOT/'config/struct_0009_transfer_2015_2019.json'),'parent_spec_sha256':engine.sha(ROOT/'queue/research-specs/STRUCT-FX-0009.json'),'data_sha256':{str(y):engine.sha(ROOT/'data/evtradelabs/canonical'/f'AUDUSD_{y}_M15.csv') for y in (2015,2016,2017,2018,2019)},'engine_sha256':engine.sha(ROOT/'workers/struct_0009_transfer.py'),'strategy_engine_sha256':engine.sha(ROOT/'workers/research_engine.py')}
  expected['provenance_sha256']={str(y):engine.sha(ROOT/'evidence/ev-canonical'/f'AUDUSD_{y}.json') for y in (2015,2016,2017,2018,2019)}
  fresh=all(report.get(k)==v for k,v in expected.items()) and (base/'development-ledger.json').exists() and report.get('ledger_sha256')==engine.sha(base/'development-ledger.json') and proof.get('report_sha256')==engine.sha(base/'report.json') and proof.get('replay_engine_sha256')==engine.sha(ROOT/'workers/struct_0009_independent.py') and all(proof.get(k)==report.get(k) for k in ('spec_sha256','parent_spec_sha256','data_sha256','ledger_sha256'))
  if not fresh:report=struct_0009_transfer.run();proof=read(base/'independent-replay.json')
  results['struct_0009_transfer']={'decision':'NO_GO','trades':report['total']['trades'],'net_pips':report['total']['net_pips'],'replay':proof['decision'],'label':'EXPLORATORY_REUSED_YEARS'}
 except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:results['struct_0009_transfer']={'decision':'NO_GO','state':'BLOCKED','reason':str(exc)}
 try:
  base=ROOT/'evidence/research-candidates/TRZ-JPY-SESSION-FADE-MULTI-DEV-001';spec=ROOT/'config/usdjpy_session_range_fade_2017_2019_v1.json';report=read(base/'report.json');hashes={str(y):engine.sha(ROOT/'data/evtradelabs/canonical'/f'USDJPY_{y}_M15.csv') for y in (2017,2018,2019)}
  expected={'spec_sha256':engine.sha(spec),'data_sha256':hashes,'engine_sha256':engine.sha(ROOT/'workers/session_fade_multiyear.py')}
  if not all(report.get(k)==v for k,v in expected.items()) or not (base/'development-ledger.json').exists() or report.get('ledger_sha256')!=engine.sha(base/'development-ledger.json'):report=session_fade_multiyear.run()
  proof=read(base/'independent-replay.json');needed={'report_sha256':engine.sha(base/'report.json'),'spec_sha256':expected['spec_sha256'],'data_sha256':hashes,'ledger_sha256':report['ledger_sha256'],'replay_engine_sha256':engine.sha(ROOT/'workers/session_fade_independent.py')}
  if not all(proof.get(k)==v for k,v in needed.items()):proof=session_fade_independent.run()
  stress=read(base/'stress.json');required={'ledger_sha256':report['ledger_sha256'],'engine_sha256':session_fade_stress.hashes()}
  if not all(stress.get(k)==v for k,v in required.items()):session_fade_stress.run();stress=read(base/'stress.json')
  results['session_fade_multiyear']={'decision':'NO_GO','trades':report['trades'],'net_pips':report['net_pips'],'eligible_sessions':report['eligible_sessions'],'replay':proof['decision'],'controls_match':all(x['controls_match'] for x in proof['years'].values()),'cost_stress':stress['cost_scenarios'],'risk_blocked':stress['account_probe']['blocked'],'risk_breaches':stress['account_probe']['breaches']}
 except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:results['session_fade_multiyear']={'decision':'NO_GO','state':'BLOCKED','reason':str(exc)}
 try:
  base=ROOT/'evidence/research-candidates/TRZ-TRUEFX-OVERLAP-FADE-2025-001';spec=ROOT/'config/truefx_overlap_fade_2025_v1.json';data=ROOT/'data/evtradelabs/canonical/AUDUSD_2025_M15.csv';archive=ROOT/'data/truefx/inbox/AUDUSD-2025-12.zip';report=read(base/'report.json')
  expected={'spec_sha256':engine.sha(spec),'ev_data_sha256':engine.sha(data),'truefx_archive_sha256':truefx_overlap_experiment.sha(archive),'dependency_sha256':truefx_overlap_experiment.dependency_hashes()}
  if not all(report.get(k)==v for k,v in expected.items()):truefx_overlap_experiment.run();report=read(base/'report.json')
  results['truefx_overlap_fade']={'decision':'NO_GO','sessions':report['sessions'],'signal_matches':report['signal_matches'],'signal_mismatches':report['signal_mismatches'],'matched_trade_windows':report['matching_trade_windows'],'net_pips_matched_windows':report['net_pips_matched_windows'],'account_windows_blocked':report['account_windows_blocked']}
  diagnostic=read(base/'exception-diagnostic.json');required={'comparison_report_sha256':engine.sha(base/'report.json'),'engine_sha256':engine.sha(ROOT/'workers/truefx_exception_diagnostic.py')}
  if not all(diagnostic.get(k)==v for k,v in required.items()):truefx_exception_diagnostic.run();diagnostic=read(base/'exception-diagnostic.json')
  results['truefx_exception_diagnostic']={'decision':diagnostic['decision'],'exceptions':len(diagnostic['exceptions'])}
 except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:results['truefx_overlap_fade']={'decision':'NO_GO','state':'BLOCKED','reason':str(exc)}
 try:
  base=ROOT/'evidence/research-candidates/TRZ-JPY-INSIDE-FADE-2016-DEV-001';spec=ROOT/'config/usdjpy_inside_fade_2016_transfer_v1.json';parent_spec=ROOT/'config/usdjpy_inside_fade_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/USDJPY_2016_M15.csv';report=read(base/'report.json')
  expected={'spec_sha256':engine.sha(spec),'parent_spec_sha256':engine.sha(parent_spec),'data_sha256':engine.sha(data),'engine_sha256':engine.sha(ROOT/'workers/jpy_transfer_dev.py'),'parent_engine_sha256':engine.sha(ROOT/'workers/jpy_inside_dev.py')}
  if not all(report.get(k)==v for k,v in expected.items()) or not (base/'development-ledger.json').exists() or report.get('ledger_sha256')!=engine.sha(base/'development-ledger.json'):report=jpy_transfer_dev.run()
  proof=read(base/'independent-replay.json');needed={'report_sha256':engine.sha(base/'report.json'),'spec_sha256':expected['spec_sha256'],'data_sha256':expected['data_sha256'],'ledger_sha256':report['ledger_sha256'],'replay_engine_sha256':engine.sha(ROOT/'workers/jpy_transfer_independent.py'),'independent_engine_sha256':engine.sha(ROOT/'workers/jpy_inside_independent.py')}
  if not all(proof.get(k)==v for k,v in needed.items()):proof=jpy_transfer_independent.run()
  stress=read(base/'cost-stress.json');required={'ledger_sha256':report['ledger_sha256'],'engine_sha256':engine.sha(ROOT/'workers/jpy_transfer_stress.py')}
  if not all(stress.get(k)==v for k,v in required.items()):stress=jpy_transfer_stress.run()
  results['jpy_2016_transfer']={'decision':'NO_GO','trades':report['trades'],'net_pips':report['net_pips'],'replay':proof['decision'],'controls_match':proof['controls_match'],'stress':stress['scenarios']}
 except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:results['jpy_2016_transfer']={'decision':'NO_GO','state':'BLOCKED','reason':str(exc)}
 try:
  base=ROOT/'evidence/research-candidates/TRZ-JPY-INSIDE-FADE-DEV-001';spec=ROOT/'config/usdjpy_inside_fade_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/USDJPY_2017_M15.csv';report=read(base/'report.json')
  expected={'spec_sha256':engine.sha(spec),'data_sha256':engine.sha(data),'engine_sha256':engine.sha(ROOT/'workers/jpy_inside_dev.py')}
  if not all(report.get(k)==v for k,v in expected.items()) or not (base/'development-ledger.json').exists() or report.get('ledger_sha256')!=engine.sha(base/'development-ledger.json'):report=jpy_inside_dev.run()
  proof=read(base/'independent-replay.json');needed={'report_sha256':engine.sha(base/'report.json'),'spec_sha256':expected['spec_sha256'],'data_sha256':expected['data_sha256'],'ledger_sha256':report['ledger_sha256'],'replay_engine_sha256':engine.sha(ROOT/'workers/jpy_inside_independent.py')}
  if not all(proof.get(k)==v for k,v in needed.items()):proof=jpy_inside_independent.run()
  stress=read(base/'cost-stress.json');required={'ledger_sha256':report['ledger_sha256'],'engine_sha256':engine.sha(ROOT/'workers/jpy_inside_stress.py')}
  if not all(stress.get(k)==v for k,v in required.items()):stress=jpy_inside_stress.run()
  results['jpy_inside_fade']={'decision':'NO_GO','trades':report['trades'],'net_pips':report['net_pips'],'replay':proof['decision'],'controls_match':proof['controls_match'],'stress':stress['scenarios']}
  diagnostic=read(base/'economics-diagnostic.json');required={'data_sha256':report['data_sha256'],'ledger_sha256':report['ledger_sha256'],'engine_sha256':engine.sha(ROOT/'workers/jpy_economics_diagnostic.py')}
  if not all(diagnostic.get(k)==v for k,v in required.items()):diagnostic=jpy_economics_diagnostic.run()
  results['jpy_economics']={'decision':diagnostic['decision'],'trades_per_eligible_session':diagnostic['trades_per_eligible_session'],'net_pips_per_trade':diagnostic['net_pips_per_trade'],'max_drawdown_pips':diagnostic['max_drawdown_pips']}
 except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:results['jpy_inside_fade']={'decision':'NO_GO','state':'BLOCKED','reason':str(exc)}
 try:
  base=ROOT/'evidence/research-candidates/TRZ-GBP-PULLBACK-DEV-001';spec=ROOT/'config/gbpusd_pullback_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/GBPUSD_2018_M15.csv';report=read(base/'report.json')
  expected={'spec_sha256':engine.sha(spec),'data_sha256':engine.sha(data),'engine_sha256':engine.sha(ROOT/'workers/gbp_pullback_dev.py')}
  if not all(report.get(k)==v for k,v in expected.items()) or not (base/'development-ledger.json').exists() or report.get('ledger_sha256')!=engine.sha(base/'development-ledger.json'):report=gbp_pullback_dev.run()
  proof=read(base/'independent-replay.json');needed={'report_sha256':engine.sha(base/'report.json'),'spec_sha256':expected['spec_sha256'],'data_sha256':expected['data_sha256'],'ledger_sha256':report['ledger_sha256'],'replay_engine_sha256':engine.sha(ROOT/'workers/gbp_pullback_independent.py')}
  if not all(proof.get(k)==v for k,v in needed.items()):proof=gbp_pullback_independent.run()
  stress=read(base/'cost-stress.json');required={'ledger_sha256':report['ledger_sha256'],'engine_sha256':engine.sha(ROOT/'workers/gbp_pullback_stress.py')}
  if not all(stress.get(k)==v for k,v in required.items()):stress=gbp_pullback_stress.run()
  results['gbp_pullback']={'decision':'NO_GO','trades':report['trades'],'net_pips':report['net_pips'],'replay':proof['decision'],'controls_match':proof['controls_match'],'stress':stress['scenarios']}
 except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:results['gbp_pullback']={'decision':'NO_GO','state':'BLOCKED','reason':str(exc)}
 try:
  base=ROOT/'evidence/research-candidates/TRZ-EUR-MA-CROSS-DEV-001';spec=ROOT/'config/eurusd_ma_cross_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/EURUSD_2019_M15.csv';report=read(base/'report.json')
  expected={'spec_sha256':engine.sha(spec),'data_sha256':engine.sha(data),'engine_sha256':engine.sha(ROOT/'workers/eur_ma_dev.py')}
  if not all(report.get(k)==v for k,v in expected.items()) or not (base/'development-ledger.json').exists() or report.get('ledger_sha256')!=engine.sha(base/'development-ledger.json'):report=eur_ma_dev.run()
  proof=read(base/'independent-replay.json');needed={'report_sha256':engine.sha(base/'report.json'),'spec_sha256':expected['spec_sha256'],'data_sha256':expected['data_sha256'],'ledger_sha256':report['ledger_sha256'],'replay_engine_sha256':engine.sha(ROOT/'workers/eur_ma_independent.py')}
  if not all(proof.get(k)==v for k,v in needed.items()):proof=eur_ma_independent.run()
  stress=read(base/'cost-stress.json');required={'ledger_sha256':report['ledger_sha256'],'engine_sha256':engine.sha(ROOT/'workers/eur_ma_cost_stress.py')}
  if not all(stress.get(k)==v for k,v in required.items()):stress=eur_ma_cost_stress.run()
  account=read(base/'shared-bar-stress.json');required={'source_sha256':expected['data_sha256'],'ledger_sha256':report['ledger_sha256'],'engine_sha256':eur_ma_shared_bar_probe.engine_hashes()}
  if not all(account.get(k)==v for k,v in required.items()):eur_ma_shared_bar_probe.run();account=read(base/'shared-bar-stress.json')
  results['eur_ma_cross']={'decision':'NO_GO','trades':report['trades'],'net_pips':report['net_pips'],'replay':proof['decision'],'controls_match':proof['controls_match'],'stress':stress['scenarios'],'shared_bar_stress':account['decision']}
 except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:results['eur_ma_cross']={'decision':'NO_GO','state':'BLOCKED','reason':str(exc)}
 try:
  base=ROOT/'evidence/research-candidates/TRZ-FAILED-BREAK-DEV-001';spec=ROOT/'config/failed_break_fade_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';report=read(base/'report.json')
  expected={'spec_sha256':engine.sha(spec),'data_sha256':engine.sha(data),'engine_sha256':engine.sha(ROOT/'workers/failed_break_dev.py')}
  if not all(report.get(k)==v for k,v in expected.items()) or not (base/'development-ledger.json').exists() or report.get('ledger_sha256')!=engine.sha(base/'development-ledger.json'):report=failed_break_dev.run()
  proof=read(base/'independent-replay.json');needed={'report_sha256':engine.sha(base/'report.json'),'spec_sha256':expected['spec_sha256'],'data_sha256':expected['data_sha256'],'ledger_sha256':report['ledger_sha256'],'replay_engine_sha256':engine.sha(ROOT/'workers/failed_break_independent.py')}
  if not all(proof.get(k)==v for k,v in needed.items()):proof=failed_break_independent.run()
  stress=read(base/'cost-stress.json');required={'ledger_sha256':report['ledger_sha256'],'engine_sha256':engine.sha(ROOT/'workers/failed_break_cost_stress.py')}
  if not all(stress.get(k)==v for k,v in required.items()):stress=failed_break_cost_stress.run()
  results['failed_break']={'decision':'NO_GO','trades':report['trades'],'net_pips':report['net_pips'],'replay':proof['decision'],'controls_match':proof['controls_match'],'stress':stress['scenarios']}
  cross=read(base/'histdata-time-replay.json');archive=ROOT/'data/histdata/inbox/HISTDATA_COM_ASCII_AUDUSD_T_202012.zip';required={'tick_archive_sha256':failed_break_histdata_replay.sha(archive),'bar_report_sha256':engine.sha(base/'report.json'),'bar_replay_sha256':engine.sha(base/'independent-replay.json'),'bar_ledger_sha256':report['ledger_sha256'],'source_data_sha256':expected['data_sha256'],'spec_sha256':expected['spec_sha256'],'primary_engine_sha256':engine.sha(ROOT/'workers/tick_execution.py'),'replay_engine_sha256':engine.sha(ROOT/'workers/failed_break_histdata_replay.py')}
  if not all(cross.get(k)==v for k,v in required.items()):failed_break_histdata_replay.run();cross=read(base/'histdata-time-replay.json')
  results['failed_break_cross_source']={'decision':cross['decision'],'windows':len(cross['results']),'matched':sum(x['decision']=='REPLAY_MATCH' for x in cross['results']),'blocked':sum(x['decision']=='BLOCKED' for x in cross['results'])}
  signal=read(base/'histdata-signal-crosscheck.json');required={'tick_archive_sha256':failed_break_histdata_replay.sha(archive),'ev_data_sha256':expected['data_sha256'],'spec_sha256':expected['spec_sha256'],'bar_report_sha256':engine.sha(base/'report.json'),'tick_fill_probe_sha256':engine.sha(base/'histdata-time-replay.json'),'engine_sha256':engine.sha(ROOT/'workers/histdata_signal_crosscheck.py')}
  if not all(signal.get(k)==v for k,v in required.items()):histdata_signal_crosscheck.run();signal=read(base/'histdata-signal-crosscheck.json')
  results['histdata_signal_crosscheck']={'decision':signal['decision'],'counts':signal['counts']}
 except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:results['failed_break']={'decision':'NO_GO','state':'BLOCKED','reason':str(exc)}
 try:
  base=ROOT/'evidence/research-candidates/TRZ-CLOSE-CHANNEL-DEV-001';spec=ROOT/'config/close_channel_break_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';report=read(base/'report.json')
  expected={'spec_sha256':engine.sha(spec),'data_sha256':engine.sha(data),'engine_sha256':engine.sha(ROOT/'workers/channel_dev_research.py')}
  if not all(report.get(k)==v for k,v in expected.items()) or not (base/'development-ledger.json').exists() or report.get('ledger_sha256')!=engine.sha(base/'development-ledger.json'):report=channel_dev_research.run()
  proof=read(base/'independent-replay.json');needed={'report_sha256':engine.sha(base/'report.json'),'spec_sha256':expected['spec_sha256'],'data_sha256':expected['data_sha256'],'ledger_sha256':report['ledger_sha256'],'replay_engine_sha256':engine.sha(ROOT/'workers/channel_dev_independent.py')}
  if not all(proof.get(k)==v for k,v in needed.items()):proof=channel_dev_independent.run()
  stress=read(base/'cost-stress.json');required={'ledger_sha256':report['ledger_sha256'],'engine_sha256':engine.sha(ROOT/'workers/channel_cost_stress.py')}
  if not all(stress.get(k)==v for k,v in required.items()):stress=channel_cost_stress.run()
  results['close_channel']={'decision':'NO_GO','trades':report['trades'],'net_pips':report['net_pips'],'replay':proof['decision'],'controls_match':proof['controls_match'],'stress':stress['scenarios']}
  diagnostic=read(base/'loss-diagnostic.json')
  if diagnostic.get('ledger_sha256')!=report['ledger_sha256'] or diagnostic.get('data_sha256')!=report['data_sha256']:diagnostic=channel_loss_diagnostic.run()
  results['close_channel_diagnostic']={'decision':diagnostic['decision'],'by_direction':diagnostic['by_direction'],'by_volatility':diagnostic['by_volatility']}
 except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:results['close_channel']={'decision':'NO_GO','state':'BLOCKED','reason':str(exc)}
 try:
  base=ROOT/'evidence/research-candidates/HYP-FX-0001-FORMAL-V1';spec=ROOT/'config/hyp_fx_0001_formal_v1.json';data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';report=read(base/'report.json')
  hashes={'spec_sha256':engine.sha(spec),'data_sha256':engine.sha(data),'engine_sha256':engine.sha(ROOT/'workers/hyp_bollinger_research.py')}
  if not all(report.get(k)==v for k,v in hashes.items()) or not (base/'development-ledger.json').exists() or report.get('ledger_sha256')!=engine.sha(base/'development-ledger.json'):report=engine.run()
  proof=read(base/'independent-replay.json');needed={'spec_sha256':hashes['spec_sha256'],'data_sha256':hashes['data_sha256'],'ledger_sha256':report['ledger_sha256'],'replay_engine_sha256':engine.sha(ROOT/'workers/hyp_bollinger_replay.py')}
  if not all(proof.get(k)==v for k,v in needed.items()):proof=replay.run()
  results['hypothesis_variant']={'decision':'NO_GO','trades':report['trades'],'net_pips':report['net_pips'],'replay':proof['decision']}
  diagnostic=read(base/'filter-diagnostic.json')
  if diagnostic.get('source_sha256')!=hashes['data_sha256'] or diagnostic.get('spec_sha256')!=hashes['spec_sha256']:diagnostic=bollinger_filter_diagnostic.run()
  results['bollinger_filter_counts']=diagnostic['counts']
 except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:results['hypothesis_variant']={'decision':'NO_GO','state':'BLOCKED','reason':str(exc)}
 try:
  base=ROOT/'evidence/research-candidates/TRZ-RSI-REV-DEV-001';control=read(base/'independent-controls-audit.json');report=base/'report.json';needed={'report_sha256':engine.sha(report),'audit_engine_sha256':engine.sha(ROOT/'workers/rsi_controls_audit.py')}
  if not all(control.get(k)==v for k,v in needed.items()):control=rsi_controls_audit.run()
  stress=read(base/'cost-stress.json');required={'ledger_sha256':engine.sha(base/'development-ledger.json'),'engine_sha256':engine.sha(ROOT/'workers/rsi_cost_stress.py')}
  if not all(stress.get(k)==v for k,v in required.items()):stress=rsi_cost_stress.run()
  results['rsi_controls']={'decision':control['decision'],'controls':control['controls']};results['rsi_cost_stress']={'decision':stress['decision'],'scenarios':stress['scenarios']}
 except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:results['rsi_controls']={'decision':'BLOCKED','reason':str(exc)}
 return results
if __name__=='__main__':print(json.dumps(run(),indent=2))
