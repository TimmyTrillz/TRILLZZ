#!/usr/bin/env python3
"""Scheduled research readiness inventory; never assumes prose is executable."""
import hashlib, json
from datetime import datetime, timezone
from pathlib import Path
from candidate_rule_gate import check
import research_engine
import independent_replay, candidate_executor, structured_research, gap_reconciliation, calendar_quality, bls_schedule_ingest, bea_schedule_ingest, abs_release_anchors, bea_release_anchors, bea_2020_dates, bls_calendar_crosscheck, calendar_repair_preview, abs_labour_archive, abs_macro_archive
import tick_probe_scheduler
import rba_decision_archive
import abs_retail_archive
import fed_release_anchors
import netting_risk_smoke
import fed_statement_archive
import central_bank_crosscheck
import central_bank_reconciliation
import fxcm_auto_gap_probe
import strategy_failure_analysis
import hypothesis_research
import rsi_dev_scheduler
import dev_experiment_scheduler
import research_data_inventory
import alternative_archive_audit
import truefx_overlap_audit
import candidate_register_audit
import candidate_audit_priority
import candidate_priority_review
import priority_0009_histdata_probe

ROOT = Path(__file__).resolve().parents[1]

def main():
    evidence = ROOT/'evidence'/'runtime'/'testing-pipeline.json'
    reports=[]
    for source in sorted((ROOT/'evidence'/'discovery').glob('*-result-v*.json')):
        try:
            rule=check(source)
            reasons=list(rule['findings'])
            reasons.extend(['Candidate-specific reviewed deterministic adapter is not registered.', 'Candidate-specific data coverage and point-in-time calendar evidence have not been independently verified.', 'No independent replay and trade ledger have been produced.'])
            reports.append({'candidate_id':rule['candidate_id'],'source':str(source.relative_to(ROOT)),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'state':'BLOCKED','reasons':reasons})
        except (OSError,ValueError,KeyError,TypeError) as error:
            reports.append({'source':str(source.relative_to(ROOT)),'state':'BLOCKED','reasons':[f'Unable to audit source: {error}']})
    baseline_path=ROOT/'evidence'/'research-baseline'/'report.json'
    baseline=None
    try:
        if baseline_path.exists():
            baseline=json.loads(baseline_path.read_text(encoding='utf-8'))
            spec=json.loads(research_engine.SPEC.read_text(encoding='utf-8'))
            current={split:research_engine.sha(ROOT/'data'/'evtradelabs'/'canonical'/f"{spec['pair']}_{spec[split+'_year']}_M15.csv") for split in ('is','oos')}
            if baseline.get('spec_sha256')!=research_engine.sha(research_engine.SPEC) or baseline.get('data_sha256')!=current: baseline=None
        if baseline is None: baseline=research_engine.run()
    except (OSError,ValueError,KeyError,TypeError) as error:
        baseline={'decision':'BLOCKED','reason':str(error)}
    replay=None
    if baseline.get('decision')=='RESEARCH_ONLY_NOT_VALIDATED':
        try: replay=independent_replay.replay(research_engine.SPEC,baseline_path.parent)
        except (OSError,ValueError,KeyError) as error: replay={'decision':'BLOCKED','reason':str(error)}
    actions=structured_research.run()
    queued=candidate_executor.process()
    # Imported candidates may become terminal during process(); queue their
    # successor immediately rather than waiting for the next scheduler cycle.
    actions.extend(structured_research.run())
    feedback_diagnostics=strategy_failure_analysis.run()
    rsi_result=rsi_dev_scheduler.run()
    development_experiments=dev_experiment_scheduler.run()
    hypotheses=hypothesis_research.run()
    data_checks={}
    data_checks['failure_diagnostics']=feedback_diagnostics
    data_checks['hypothesis_research']=hypotheses
    data_checks['rsi_development']=rsi_result
    data_checks['development_experiments']=development_experiments
    try:data_checks['research_data_inventory']=research_data_inventory.maybe_run()
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as error:data_checks['research_data_inventory']={'decision':'BLOCKED','reason':str(error)}
    try:data_checks['alternative_archive_audit']=alternative_archive_audit.maybe_run()
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as error:data_checks['alternative_archive_audit']={'decision':'BLOCKED','reason':str(error)}
    try:data_checks['truefx_candidate_overlap']=truefx_overlap_audit.run()
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as error:data_checks['truefx_candidate_overlap']={'decision':'BLOCKED','reason':str(error)}
    try:data_checks['candidate_register_audit']=candidate_register_audit.run()
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as error:data_checks['candidate_register_audit']={'decision':'BLOCKED','reason':str(error)}
    try:data_checks['candidate_audit_priority']=candidate_audit_priority.run()
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as error:data_checks['candidate_audit_priority']={'decision':'BLOCKED','reason':str(error)}
    try:data_checks['candidate_priority_review']=candidate_priority_review.run()
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as error:data_checks['candidate_priority_review']={'decision':'BLOCKED','reason':str(error)}
    try:data_checks['priority_0009_histdata_probe']=priority_0009_histdata_probe.maybe_run()
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as error:data_checks['priority_0009_histdata_probe']={'decision':'BLOCKED','reason':str(error)}
    data_checks['netting_risk_smoke']=netting_risk_smoke.run()
    data_checks['tick_probe']=tick_probe_scheduler.run()
    data_checks['fxcm_independent_gap_probe']=fxcm_auto_gap_probe.run()
    try:
        data_checks['gap_audits']=[gap_reconciliation.reconcile('AUDUSD',year) for year in (2020,2021)]
        data_checks['news_audit']=calendar_quality.audit([2020,2021],['AUD','USD'])
        data_checks['official_bls_partial_schedules']=[bls_schedule_ingest.ingest(y) for y in (2020,2021)]
        data_checks['bls_community_crosscheck']=bls_calendar_crosscheck.run()
        data_checks['calendar_repair_preview']=calendar_repair_preview.run()
        data_checks['official_bea_partial_schedule']=bea_schedule_ingest.ingest()
        data_checks['official_abs_partial_anchors']=abs_release_anchors.ingest()
        data_checks['official_abs_labour_archive']=abs_labour_archive.run()
        data_checks['official_abs_cpi_gdp_archive']=abs_macro_archive.run()
        data_checks['official_abs_retail_archive']=abs_retail_archive.run()
        data_checks['official_fed_statement_anchors']=fed_release_anchors.run()
        data_checks['official_fed_statement_archive']=fed_statement_archive.run()
        data_checks['official_rba_policy_inventory']=rba_decision_archive.compile_policy_inventory()
        data_checks['central_bank_community_crosscheck']=central_bank_crosscheck.run()
        data_checks['central_bank_reconciliation']=central_bank_reconciliation.run()
        data_checks['official_bea_release_anchors']=bea_release_anchors.ingest()
        data_checks['official_bea_2020_dates']=bea_2020_dates.ingest()
    except (OSError,ValueError,KeyError) as error: data_checks['error']=str(error)
    record={'timestamp':datetime.now(timezone.utc).isoformat(),'state':'RESEARCH_BASELINE_AVAILABLE' if baseline.get('decision')=='RESEARCH_ONLY_NOT_VALIDATED' else 'WAITING_FOR_BASELINE_INPUTS','candidates':reports,'baseline':baseline,'independent_replay':replay,'structured_actions':actions,'structured_candidates':queued,'data_checks':data_checks,'execution_performed':baseline.get('decision')=='RESEARCH_ONLY_NOT_VALIDATED','live_trading':False,'demo_orders':False,'broker_access':False}
    evidence.parent.mkdir(parents=True,exist_ok=True)
    evidence.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'state':record['state'],'candidates':len(reports)}))

if __name__=='__main__': main()
