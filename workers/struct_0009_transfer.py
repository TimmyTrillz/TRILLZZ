"""Exploratory transfer of immutable 0009; no execution or promotion."""
import csv,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
import research_engine,struct_0009_independent

ROOT=Path(__file__).resolve().parents[1]
SPEC=ROOT/'queue/research-specs/STRUCT-FX-0009.json'
CONFIG=ROOT/'config/struct_0009_transfer_2015_2019.json'
OUT=ROOT/'evidence/research-candidates/STRUCT-FX-0009-TRANSFER-2015-2019'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,indent=2)+'\n',encoding='utf-8')
def stats(trades):
    equity=peak=drawdown=0
    for t in trades:
        equity+=t['net_pips'];peak=max(peak,equity);drawdown=max(drawdown,peak-equity)
    return {'trades':len(trades),'net_pips':round(equity,4),'expectancy_pips':round(equity/len(trades),4) if trades else None,'max_drawdown_pips':round(drawdown,4)}
def run():
    config=json.loads(CONFIG.read_text());spec=json.loads(SPEC.read_text())
    if sha(SPEC)!=config['parent_spec_sha256'] or config['years']!=[2015,2016,2017,2018,2019]:raise ValueError('Frozen parent or exploratory scope mismatch')
    alltrades=[];years={};hashes={};provenance_hashes={};proof_years={}
    for year in config['years']:
        data=ROOT/'data/evtradelabs/canonical'/f'AUDUSD_{year}_M15.csv';provenance=ROOT/'evidence/ev-canonical'/f'AUDUSD_{year}.json';digest=sha(data)
        if json.loads(provenance.read_text())['canonical_sha256']!=digest:raise ValueError(f'Provenance hash mismatch: {year}')
        with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
        primary=research_engine.simulate(rows,spec);independent,eligible=struct_0009_independent.replay(rows)
        matched=len(primary)==len(independent) and all(a['entry_utc']==b['entry_utc'] and a['exit_utc']==b['exit_utc'] and a['side']==b['side'] and all(abs(a[k]-b[k])<1e-7 for k in ('entry','exit','net_pips')) for a,b in zip(primary,independent))
        proof_years[str(year)]={'match':matched,'primary_trades':len(primary),'independent_trades':len(independent),'independent_eligible_sessions':eligible}
        summary=stats(primary);summary.update({'eligible_sessions':eligible,'trades_per_eligible_session':round(len(primary)/eligible,4) if eligible else None,'trades_per_month_observed':round(len(primary)/12,3),'label':'EXPLORATORY_REUSED_YEAR'})
        years[str(year)]=summary;hashes[str(year)]=digest;provenance_hashes[str(year)]=sha(provenance);alltrades.extend(primary)
    OUT.mkdir(parents=True,exist_ok=True);ledger=OUT/'development-ledger.json';write(ledger,alltrades)
    total=stats(alltrades);total['eligible_sessions']=sum(y['eligible_sessions'] for y in years.values());total['trades_per_month_observed']=round(len(alltrades)/60,3)
    stress={k:round(total['net_pips']-v*len(alltrades),4) for k,v in config['cost_stress_extra_pips_per_trade'].items()}
    report={'candidate_id':config['candidate_id'],'parent_candidate':'STRUCT-FX-0009','decision':'NO_GO','created_utc':datetime.now(timezone.utc).isoformat(),'spec_sha256':sha(CONFIG),'parent_spec_sha256':sha(SPEC),'data_sha256':hashes,'provenance_sha256':provenance_hashes,'engine_sha256':sha(Path(__file__)),'strategy_engine_sha256':sha(Path(research_engine.__file__)),'ledger_sha256':sha(ledger),'years':years,'total':total,'cost_stress_net_pips':stress,'limitations':['Exploratory years selected after earlier research, not an untouched holdout.','Canonicalization hashes do not establish complete market coverage, source independence, or actual broker fills.','Spread is observed at bar opens; assumed commission 1.2 pips round trip and slippage 0.8 pips per fill are unverified.','News archive and funded account costs, risk and reset rules remain unverified.','Pips are not account P&L; no promotion or live orders.']}
    write(OUT/'report.json',report)
    proof={'decision':'REPLAY_MATCH' if all(x['match'] for x in proof_years.values()) else 'REPLAY_MISMATCH','report_sha256':sha(OUT/'report.json'),'spec_sha256':sha(CONFIG),'parent_spec_sha256':sha(SPEC),'data_sha256':hashes,'ledger_sha256':sha(ledger),'replay_engine_sha256':sha(Path(struct_0009_independent.__file__)),'years':proof_years,'limitations':['Separate signal and trade implementation on the same bar data, not independent market data.']}
    write(OUT/'independent-replay.json',proof)
    return report
if __name__=='__main__':print(json.dumps(run(),indent=2))
