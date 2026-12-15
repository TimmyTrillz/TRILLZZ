#!/usr/bin/env python3
"""Count frozen candidate filters on development data; diagnostic, not optimisation."""
import csv,hashlib,json
from decimal import Decimal
from pathlib import Path
import hyp_bollinger_research as core
ROOT=Path(__file__).resolve().parents[1]
def run():
 specfile=ROOT/'config/hyp_fx_0001_formal_v1.json';s=json.loads(specfile.read_text());core.validate(s);data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';proof=json.loads((ROOT/'evidence/ev-canonical/AUDUSD_2020.json').read_text())
 if core.sha(data)!=proof['canonical_sha256']:raise ValueError('source hash mismatch')
 with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 count={'session_opens':0,'contiguous_lookback':0,'positive_volatility':0,'width_under_40':0,'three_decreasing_ranges':0,'extreme_2_5_sigma':0,'all_filters':0};pip=Decimal('0.0001')
 for i in range(20,len(rows)-7):
  t=core.time(rows[i])
  if t.year!=2020 or t.weekday()>=5 or not 3<=t.hour<6:continue
  count['session_opens']+=1;window=rows[i-20:i]
  if not core.contiguous(window+[rows[i]]):continue
  count['contiguous_lookback']+=1;mean,sd=core.stats(window);ranges=[Decimal(x['bid_high'])-Decimal(x['bid_low']) for x in window[-3:]];last=Decimal(window[-1]['bid_close']);positive=sd>0;width=4*sd<40*pip;shrinking=ranges[0]>ranges[1]>ranges[2];extreme=abs(last-mean)>Decimal('2.5')*sd if positive else False
  count['positive_volatility']+=positive;count['width_under_40']+=width;count['three_decreasing_ranges']+=shrinking;count['extreme_2_5_sigma']+=extreme;count['all_filters']+=positive and width and shrinking and extreme
 result={'decision':'DEVELOPMENT_DIAGNOSTIC_NOT_OPTIMISATION','source_sha256':core.sha(data),'spec_sha256':core.sha(specfile),'counts':count,'limitations':['Individual filter counts overlap; they are not a cumulative funnel.','This analyses the same development data and cannot justify retroactive threshold optimisation.','No claims about 2021 or untouched holdout.']}
 target=ROOT/'evidence/research-candidates/HYP-FX-0001-FORMAL-V1/filter-diagnostic.json';target.write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
