#!/usr/bin/env python3
"""Repeat a labelled synthetic overnight netting/risk check; never a GO gate."""
import hashlib,json
from decimal import Decimal
from pathlib import Path
from netting_portfolio_replay import replay
ROOT=Path(__file__).resolve().parents[1]
def run():
 def q(t):return {'timestamp_utc':'2025-12-03T'+t+'Z','symbol':'AUDUSD','bid':'1.0000','ask':'1.0002'}
 ticks=[q('21:59:00'),q('22:00:00'),q('22:01:00')]
 orders=[{'id':'a','timestamp_utc':'2025-12-03T21:59:00Z','symbol':'AUDUSD','side':'buy','units':10000,'fill':'1.0002','commission_usd':0},{'id':'b','timestamp_utc':'2025-12-03T22:01:00Z','symbol':'AUDUSD','side':'sell','units':10000,'fill':'1.0000','commission_usd':0}]
 config={'starting_balance_usd':5000,'max_quote_age_seconds':90,'daily_loss_limit_usd':100,'total_loss_limit_usd':250,'leverage':30,'max_open_positions':2,'reset_baseline':'balance'}
 schedule={'2025-12-03':{'timestamp_utc':'2025-12-03T22:00:00Z','status':'charge','source':'synthetic'}}
 rates={('AUDUSD','long','2025-12-03T22:00:00+00:00'):{'quote_per_unit':'-0.004','multiplier':3,'source':'synthetic'}}
 result=replay(ticks,orders,config,schedule,rates)
 if result['decision']!='RISK_BREACH' or not any('daily_loss' in b['rules'] for b in result['breaches']) or Decimal(result['final_cash_usd'])!=Decimal(4878):raise ValueError('synthetic risk smoke failed')
 hashes={name:hashlib.sha256((ROOT/'workers'/name).read_bytes()).hexdigest() for name in ('netting_portfolio_replay.py','netting_account.py','netting_book.py','financing_stress.py')}
 evidence={'decision':'SYNTHETIC_SMOKE_ONLY','scenario':'netting, explicit triple financing, and risk checks','engine_sha256':hashes,'result':result,'limitations':['Artificial ticks, rates, rules and orders; not a strategy or broker validation.','No real account is accessed.']}
 path=ROOT/'evidence'/'account-risk'/'netting-risk-smoke.json';path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
 return {'decision':evidence['decision'],'risk_checks':result['risk_checks']}
