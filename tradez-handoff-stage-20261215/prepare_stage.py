from pathlib import Path
p=Path("workers/offline_research.py")
s=p.read_text(encoding="utf-8")
def change(s,a,b):
    if s.count(a)!=1: raise RuntimeError(a)
    return s.replace(a,b,1)
s=change(s,"def run_job(job, root, evidence, prior, closed):","def run_job(job, root, evidence, prior, closed, grant=None):")
s=change(s,"    inputs = fingerprints(raw_inputs)","""    inputs = fingerprints(raw_inputs)
    if grant is not None:
        if inputs != grant["files"]:
            return {"candidate_id": cid, "decision": "APPROVED_INPUT_CHANGED"}
        allocation = evidence / "tradez-allocations" / (grant["trial_id"] + ".json")
        binding = {"candidate_id": cid, "job_sha256": job_hash, "input_sha256": inputs,
                   "authority_ref": grant["authority_ref"]}
        if allocation.exists():
            if read(allocation) != binding:
                return {"candidate_id": cid, "decision": "ALLOCATION_ALREADY_USED"}
        else:
            publish(allocation, binding)""")
s=change(s,"def run(plan, root=ROOT):","def run(plan, root=ROOT, grants=None):")
s=change(s,"actions.append(run_job(job, root, evidence, previous, closed))","actions.append(run_job(job, root, evidence, previous, closed, (grants or {}).get(cid)))")
p.write_text(s,encoding="utf-8")
p=Path("workers/autopilot.py")
s=p.read_text(encoding="utf-8")
a="    heartbeat['status'] = 'orchestrating'"
s=change(s,a,"""    if config.get("enabled") is False:
        heartbeat["status"] = "offline_handoff_running"
        write(RUNTIME / "heartbeat.json", heartbeat)
        try:
            handoff = subprocess.run([sys.executable, "-B", str(ROOT / "workers" / "offline_handoff.py")],
                                     cwd=ROOT, capture_output=True, text=True, timeout=180)
            if handoff.returncode:
                heartbeat["offline_handoff"] = {"status": "FAILED", "error": handoff.stderr[-1000:]}
            else:
                heartbeat["offline_handoff"] = json.loads(handoff.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            heartbeat["offline_handoff"] = {"status": "FAILED", "error": str(error)}
        write(RUNTIME / "heartbeat.json", heartbeat)
""" +a)
p.write_text(s,encoding="utf-8")
