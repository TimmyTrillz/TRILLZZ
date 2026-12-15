from pathlib import Path
from datetime import datetime,timezone,timedelta
from tempfile import TemporaryDirectory
import hashlib,json
from offline_dashboard import offline_status
def test():
    with TemporaryDirectory() as t:
        root=Path(t)
        now=datetime.now(timezone.utc)
        h={"timestamp":now.isoformat(),"enabled":False,"offline_handoff":{"status":"EMPTY","actions":[]}}
        def report(): return offline_status(root,h,now)
        assert report()["status"]=="EMPTY" and report()["heartbeat_fresh"]
        assert not offline_status(root,{},now)["heartbeat_fresh"]
        assert not offline_status(root,h,now+timedelta(minutes=16))["heartbeat_fresh"]
        def action(n, decision, trades=2, cached=False):
            key={"job_sha256":f"synthetic{n}","input_sha256":{"2018":["A","B"]}}
            ident=hashlib.sha256(json.dumps(key,sort_keys=True,allow_nan=False).encode()).hexdigest()
            path=root/"evidence"/"offline-research"/ident/"receipt.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({**key,"receipt_id":ident,"job":{"spec":{"candidate_id":str(n)}},"first_failure":decision,
              "result":{"pooled":{"base":{"trades":trades,"net_pips":123456},"stress":{"trades":trades}}}}),encoding="utf-8")
            return {"candidate_id":str(n),"receipt":ident,"decision":"CACHED" if cached else decision}
        a=action(1,"AFTER_COST_LOSS")
        c=action(2,"DEVELOPMENT_PASS",cached=True)
        z=action(3,"LOW_SAMPLE",0)
        wrong={**a,"candidate_id":"wrong"}
        h["offline_handoff"]={"status":"QUEUE_CHECKED","actions":[a,c,z,wrong,{"decision":"BLOCKED"}]}
        r=report()
        assert r["counts"]=={"entries":5,"verified_receipts":3,"cached":1,"blocked":2,"completed_backtests":1,"zero_trade_replays":1},r
        assert "123456" not in json.dumps(r)
        h["offline_handoff"]["actions"]=[{**a,"decision":"CACHED"},c]
        assert report()["counts"]["completed_backtests"]==0
        h["offline_handoff"]["actions"]=[{"decision":"AFTER_COST_LOSS","receipt":"../not-allowed"}]
        assert report()["counts"]["blocked"]==1
test()
print("PASS: fresh, stale, absent, empty, priced, zero-trade, cache-only, mismatched receipt, unsafe path, and no prices exported")