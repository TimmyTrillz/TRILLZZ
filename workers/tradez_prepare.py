"""Deterministic offline research preparation. Never approves or executes."""
import csv
import io
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

FORMAT="TRADEZ_OFFLINE_V1"
SOURCE="TRADEZ_FROZEN_DISCOVERY_V1"
REQ="TRADEZ_OFFLINE_APPROVAL_REQUEST_V1"
ADAPTERS=set("""one_bar_direction_v1 four_bar_breakout_v1 four_bar_mean_reversion_v1
two_bar_reversal_v1 inside_bar_break_v1 four_bar_trend_v1 engulfing_close_v1
range_contraction_v1 two_bar_momentum_v1 previous_day_break_v1 wick_rejection_v1
two_bar_acceleration_v1""".split())
HEX=re.compile(r"[0-9a-f]{64}")
ID=re.compile(r"[A-Za-z0-9_-]{1,80}")
J={"mechanism_id","rationale","development_years","min_trades_per_year","max_drawdown_pips",
   "stress_extra_slippage_each_fill","spec"}
S={"candidate_id","adapter","pair","direction","entry_hour_utc","max_hold_bars","pip_size",
   "commission_pips_round_trip","slippage_pips_each_fill"}
E={"kind","data_scope","job_sha256","files","utc_dates","registry_sha256","runner_sha256","engine_sha256"}

def encoded(o):return json.dumps(o,sort_keys=True,allow_nan=False).encode("utf-8")
def sha(o):return hashlib.sha256(encoded(o)).hexdigest()
def reject(why):raise ValueError(why)
def number(x):
    return type(x) in (int,float) and math.isfinite(x) and x>=0
def pairs(seq):
    out={}
    for k,v in seq:
        if k in out:reject("duplicate JSON key")
        out[k]=v
    return out

def checked_path(p):
    if p.resolve()!=p:
        reject("refusing redirected path")
    return p

def load(path):
    p=checked_path(path)
    with p.open("rb") as f:
        raw=f.read(512*1024+1)
    if len(raw)>512*1024:reject("discovery input too large")
    return json.loads(raw.decode("utf-8-sig"),object_pairs_hook=pairs,
                      parse_constant=lambda _:reject("invalid JSON constant"))

def save_once(p,obj):
    # Hard-link a finished file, atomically no-overwrite. Same-content repeat is a cache.
    p=checked_path(p)
    b=encoded(obj)+b"\n"
    if p.exists():
        with p.open("rb") as f:
            if f.read(len(b)+1)!=b:reject("staged artifact conflict")
        return False
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as tmp:
        scratch=Path(tmp.name)
        tmp.write(b);tmp.flush();os.fsync(tmp.fileno())
    try:
        try:os.link(scratch,p);return True
        except FileExistsError:return save_once(p,obj)
    finally:scratch.unlink()

def valid_id(v):return isinstance(v,str) and bool(ID.fullmatch(v))
def candidate_id(c):
    try:
        s=c["frozen_job"]["spec"]["candidate_id"]
        return s if valid_id(s) else ""
    except (TypeError, KeyError):
        return ""

def verify(candidate):
    if not isinstance(candidate,dict) or set(candidate)!={"frozen_job","evidence_receipt"}:
        reject("invalid candidate envelope")
    j=candidate["frozen_job"]
    if not isinstance(j,dict) or not isinstance(j.get("spec"),dict):
        reject("missing frozen job spec")
    s=j["spec"]
    if s.get("adapter") not in ADAPTERS:
        reject("EVENT_ROUTE_NOT_INSTALLED")
    if set(j)!=J or not (S<=set(s)<=S|{"stop_pips","target_pips"}):
        reject("unexpected or missing Windows job fields")
    if not valid_id(s["candidate_id"]) or not isinstance(j["mechanism_id"],str) or not re.fullmatch(r"[A-Z0-9_-]{2,80}",j["mechanism_id"]):
        reject("invalid candidate or mechanism ID")
    if not isinstance(j["rationale"],str) or not 1<=len(j["rationale"].strip())<=2000:
        reject("frozen rationale required")
    if s["pair"] not in {"AUDUSD","EURUSD","GBPUSD","USDJPY"}:
        reject("pair outside allowlist")
    if s["direction"] not in {"continuation","reversal"} or (
          s["adapter"]=="four_bar_mean_reversion_v1" and s["direction"]!="reversal"):
        reject("invalid adapter direction")
    if type(s["entry_hour_utc"]) is not int or not 0<=s["entry_hour_utc"]<=23 or type(s["max_hold_bars"]) is not int or s["max_hold_bars"] not in (1,4,8,16):
        reject("invalid UTC entry or hold")
    if s["pip_size"]!=(0.01 if s["pair"]=="USDJPY" else 0.0001):
        reject("invalid pip size")
    if any(s.get(k) is not None and (not number(s[k]) or not 0<s[k]<=500) for k in ("stop_pips","target_pips")):
        reject("invalid stop/target")
    costs=[s["commission_pips_round_trip"],s["slippage_pips_each_fill"],j["stress_extra_slippage_each_fill"],j["max_drawdown_pips"]]
    if not all(map(number,costs)) or min(costs[2:])<=0 or type(j["min_trades_per_year"]) is not int or j["min_trades_per_year"]<1:
        reject("invalid stress, drawdown or trade floor")
    y=j["development_years"]
    if not isinstance(y,list) or not 2<=len(y)<=6 or any(type(i) is not int or not 2015<=i<=2020 for i in y) or sorted(set(y))!=y:
        reject("development years not allowed")
    e=candidate["evidence_receipt"]
    if not isinstance(e,dict) or set(e)!=E or e["kind"]!="FROZEN_INPUT_EVIDENCE_V1" or e["data_scope"]!="EXACT_FULL_FILE_DEVELOPMENT" or e["job_sha256"]!=sha(j):
        reject("evidence does not match exact frozen job or full-file scope")
    if any(not isinstance(e[k],str) or not HEX.fullmatch(e[k]) for k in ("registry_sha256","runner_sha256","engine_sha256")):
        reject("missing frozen code or registry hashes")
    years=set(map(str,y))
    if not all(isinstance(e[k],dict) and set(e[k])==years for k in ("files","utc_dates")):
        reject("evidence years differ from frozen job")
    for yr in years:
        pins=e["files"][yr]
        if not isinstance(pins,list) or len(pins)!=2 or any(not isinstance(v,str) or not HEX.fullmatch(v) for v in pins):
            reject("missing exact canonical and provenance hash")
        ds=e["utc_dates"][yr]
        if not isinstance(ds,list) or not 1<=len(ds)<=366 or any(
           not isinstance(d,str) or len(d)!=10 or date.fromisoformat(d).isoformat()!=d or d[:4]!=yr for d in ds
        ) or sorted(set(ds))!=ds:
            reject("invalid or unordered UTC dates")
    return j,e

def raw_file(path,cap=524288):
    path=checked_path(path)
    if not path.is_file():reject("required local evidence file missing")
    with path.open("rb") as f:
        b=f.read(cap+1)
    if len(b)>cap:reject("local evidence exceeds size bound")
    return b

def file_sha(path):
    return hashlib.sha256(raw_file(path)).hexdigest()

def identity(s):
    return (s["adapter"],s["pair"],s["direction"],s["entry_hour_utc"],s.get("max_hold_bars",1),s.get("stop_pips"),s.get("target_pips"))

def verify_local(root,j,e):
    # Narrowly evidenced GBP/EUR ordinary-hours panel; other years/pairs need their own locally reviewed scope.
    y=j["development_years"];s=j["spec"];pair=s["pair"]
    if y!=[2018,2019] or pair not in {"GBPUSD","EURUSD"}:
        reject("local preparation data scope currently limited to GBPUSD/EURUSD 2018-2019")
    if any(file_sha(root/"workers"/filename)!=e[field] for filename,field in
           (("offline_research.py","runner_sha256"),("research_engine.py","engine_sha256"))):
        reject("actual local runner or engine pin mismatch")
    plan=load(root/"config"/"offline-research.json")
    if not set(y)<=set(plan["approved_development_years"]):reject("local plan has not approved these development years")
    reg=Path(plan["do_not_retest_csv"])
    reg=reg if reg.is_absolute() else root/reg
    if not (reg.is_relative_to(root) or reg==Path.home().resolve()/"Downloads"/"TRILLZZ_SHARED_REGISTRY"/"DO_NOT_RETEST.csv"):
        reject("registry outside local reviewed paths")
    r=raw_file(reg)
    if hashlib.sha256(r).hexdigest()!=e["registry_sha256"]:reject("actual local rejection registry pin mismatch")
    rows=csv.DictReader(io.StringIO(r.decode("utf-8-sig")))
    if not {"master_mechanism_id","overall_verdict","ids"}<=set(rows.fieldnames or ()):reject("rejection registry format mismatch")
    n=0
    for row in rows:
        n+=1
        mids={row["master_mechanism_id"].strip().upper()}
        mids.update(v.strip().upper() for v in re.split(r"[;,|]",row["ids"] or ""))
        if j["mechanism_id"].upper() in mids or s["candidate_id"].upper() in mids:
            reject("already listed in the rejection registry")
    if n==0:reject("empty rejection registry")
    prior=[item["spec"] for item in plan["jobs"]]
    if j["mechanism_id"] in {item["mechanism_id"] for item in plan["jobs"]}:
        reject("existing legacy mechanism")
    q=checked_path(root/"queue"/"research-specs")
    paths=list(q.glob("*.json"))
    if len(paths)>1000:reject("candidate history exceeds verification bound")
    prior.extend(load(x) for x in paths)
    for p in prior:
        if p.get("candidate_id")==s["candidate_id"] or ("entry_hour_utc" in p and identity(p)==identity(s)):
            reject("obvious duplicate of an existing local candidate")
    if s["entry_hour_utc"]+s["max_hold_bars"]/4>=24:
        reject("local scope supports same-UTC-day exits only")
    friction=s["commission_pips_round_trip"]+2*(s["slippage_pips_each_fill"]+j["stress_extra_slippage_each_fill"])
    if s.get("target_pips") is not None and s["target_pips"]<=friction:
        reject("fixed target cannot cover stressed fixed costs before spread")
    for year in y:
        sy=str(year); fsha,psha=e["files"][sy]
        p=raw_file(root/"evidence"/"ev-canonical"/f"{pair}_{year}.json")
        if hashlib.sha256(p).hexdigest()!=psha:reject("actual provenance pin mismatch")
        m=json.loads(p.decode("utf-8-sig"),object_pairs_hook=pairs)
        rel=Path("data","evtradelabs","canonical",f"{pair}_{year}_M15.csv")
        if (m.get("decision")!="RESEARCH_CANONICALIZED" or m.get("year")!=year or m.get("symbol")!=pair
            or m.get("canonical_sha256")!=fsha or not isinstance(m.get("source_sha256"),str)
            or not HEX.fullmatch(m["source_sha256"]) or m.get("file","").replace("\\","/")!=rel.as_posix()):
            reject("provenance metadata does not bind this exact canonical file")
        path=checked_path(root/rel)
        # Byte-hash and UTC labels are checked together. The numeric quote fields are never split or parsed.
        dig=hashlib.sha256(); days=set(); slots=set(); first=last=None; count=0
        with path.open("rb") as f:
            head=f.readline(1025);dig.update(head)
            if head.rstrip(b"\r\n")!=b"timestamp_utc,bid_open,bid_high,bid_low,bid_close,ask_open,ask_high,ask_low,ask_close,volume":
                reject("unexpected local canonical CSV header")
            while True:
                row=f.readline(1025)
                if not row:break
                if len(row)>1024 or count>=40000:reject("canonical data exceeds safe scan bound")
                dig.update(row);count+=1
                stamp=row.partition(b",")[0].decode("ascii")
                z=datetime.fromisoformat(stamp.replace("Z","+00:00"))
                if (z.year!=year or z.utcoffset()!=timedelta(0) or z.second or z.microsecond
                    or z.minute%15 or (last is not None and last>=z)):
                    reject("invalid, duplicate or unordered canonical UTC M15 stamp")
                if first is None:first=z
                last=z; days.add(z.date().isoformat());slots.add(z)
        if dig.hexdigest()!=fsha:
            reject("actual canonical quote bytes fail frozen hash")
        if (type(m.get("rows")) is not int or m["rows"]!=count or count==0
            or datetime.fromisoformat(m["first_utc"].replace("Z","+00:00"))!=first
            or datetime.fromisoformat(m["last_utc"].replace("Z","+00:00"))!=last):
            reject("provenance stamp range or row count differs")
        if sorted(days)!=e["utc_dates"][sy]:
            reject("exact declared UTC labels differ from local canonical coverage")
        complete=0
        for day in days:
            t=datetime.fromisoformat(f"{day}T{s['entry_hour_utc']:02d}:00:00+00:00")
            if all(t+timedelta(minutes=15*i) in slots for i in range(s["max_hold_bars"]+1)):
                complete+=1
        if complete<j["min_trades_per_year"]:
            reject("not enough complete timestamp windows even at one trade per day")

def stage(root):
    root=root.resolve(strict=True)
    inp=checked_path(root/"config"/"tradez-offline-discovery.json")
    zero={"mode":"PREPARATION_ONLY","market_backtests":0,"model_calls":0,"approval_written":False}
    if not inp.exists():return {**zero,"status":"NO_CANDIDATE","items":[]}
    data=load(inp)
    if not isinstance(data,dict) or set(data)!={"format","candidates"} or data["format"]!=SOURCE or not isinstance(data["candidates"],list) or len(data["candidates"])>3:
        reject("invalid discovery envelope, maximum three candidates")
    if not data["candidates"]:return {**zero,"status":"NO_CANDIDATE","items":[]}
    ids=Counter(map(candidate_id,data["candidates"]))
    parent=checked_path(root/"evidence"/"auto-preparation")
    results=[]
    for c in data["candidates"]:
        cid=candidate_id(c)
        try:
            if not cid or ids[cid]!=1:reject("missing or duplicate candidate ID")
            j,e=verify(c)
            verify_local(root,j,e)
            d=sha(c)
            out=checked_path(parent/d)
            out.mkdir(parents=True,exist_ok=True)
            draft={"format":FORMAT,"jobs":[j]}
            request={"format":REQ,"request_id":d,"candidate_id":cid,"status":"AWAITING_INDEPENDENT_REVIEW",
                     "authority_ref":None,"trial_id":None,"proposed_scope":e["data_scope"],
                     "job_sha256":e["job_sha256"],"evidence_sha256":sha(e),
                     "files":e["files"],"approved_utc_dates":e["utc_dates"],
                     "registry_sha256":e["registry_sha256"],"runner_sha256":e["runner_sha256"],
                     "engine_sha256":e["engine_sha256"],
                     "review_summary":{
                       "test_id":cid,"test_hash":e["job_sha256"],"pair":j["spec"]["pair"],"adapter":j["spec"]["adapter"],
                       "economic_rationale":j["rationale"],
                       "scope":"One proposed offline historical development replay; no orders, live/demo access or external charges.",
                       "development_years":j["development_years"],
                       "sample":{yr:{"first_utc_date":ds[0],"last_utc_date":ds[-1],"exact_utc_date_count":len(ds)}
                                 for yr,ds in e["utc_dates"].items()},
                       "minimum_trades_per_year":j["min_trades_per_year"],"maximum_drawdown_pips":j["max_drawdown_pips"],
                       "commission_pips_round_trip":j["spec"]["commission_pips_round_trip"],
                       "slippage_pips_each_fill":j["spec"]["slippage_pips_each_fill"],
                       "stress_extra_slippage_each_fill":j["stress_extra_slippage_each_fill"],
                       "risks":["Historical input provenance and all protected date exclusions still require independent verification.",
                                "Execution costs are assumptions and results will not establish deployability."],
                       "blockers":["No named trial allocation or authority reference is issued here.",
                                   "The worker must recheck actual immutable runner, engine, registry, input and date scope before use."]
                      },
                     "review_requirements":["verify canonical coverage/exclusions and provenance","verify immutable runner, engine, registry and candidate",
                     "review novelty, sample and costs before assigning a unique authorised trial",
                     "local preflight verified immutable bytes and UTC labels only; not market outcomes, ownership or data quality",
                     "approval must be issued separately; this draft is not a grant"]}
            writes=[save_once(out/"DRAFT-inbox.json",draft),save_once(out/"approval-request.json",request),
                    save_once(out/"status.json",{**zero,"status":"AWAITING_INDEPENDENT_REVIEW","candidate_id":cid,"request_id":d})]
            results.append({"candidate_id":cid,"status":"STAGED" if any(writes) else "CACHED_DRAFT","request_id":d})
        except (OSError,ValueError,TypeError,KeyError) as exc:
            results.append({"candidate_id":cid,"status":"BLOCKED","reason":str(exc) if type(exc) is ValueError else "malformed or unavailable candidate inputs"})
    return {**zero,"status":"PREPARATION_CHECKED","items":results}

def main():
    try:
        out=stage(Path(__file__).resolve().parents[1])
    except (OSError,ValueError,TypeError,KeyError):
        out={"mode":"PREPARATION_ONLY","status":"BLOCKED_DISCOVERY_INPUT","items":[],"market_backtests":0,"model_calls":0,"approval_written":False}
    print(json.dumps(out,sort_keys=True,allow_nan=False))
    return 0

if __name__=="__main__":sys.exit(main())
