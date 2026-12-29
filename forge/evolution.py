"""Versioned profile snapshots and explicit human review; no autonomous deployment."""
import hashlib
import json
import math
import time
import uuid

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()).hexdigest()

def settings(raw=None):
    raw=raw or {}
    if not isinstance(raw,dict):
        raise ValueError("Invalid training settings")
    limits={"max_steps":(1,5000,50),"max_length":(128,4096,1024),"rank":(4,64,16)}
    result={}
    for key,(lo,hi,default) in limits.items():
        v=raw.get(key,default)
        if type(v) is not int or not lo<=v<=hi:
            raise ValueError(f"{key} must be an integer from {lo} to {hi}")
        result[key]=v
    lr=raw.get("learning_rate",0.0002)
    if type(lr) not in (int,float) or not math.isfinite(lr) or not 0.000001<=lr<=0.001:
        raise ValueError("Learning rate outside allowed range")
    result["learning_rate"]=float(lr)
    return result

def report_summary(report, checkpoint, revision):
    if not isinstance(report,dict) or report.get("checkpoint")!=checkpoint or report.get("revision")!=revision:
        raise ValueError("Report checkpoint and revision must match this profile")
    try:
        a,b=report["before"]["eval_loss"],report["after"]["eval_loss"]
        if any(type(x) not in (float,int) or not math.isfinite(x) or x<0 for x in (a,b)):
            raise ValueError()
    except (KeyError,TypeError,ValueError):
        raise ValueError("Report needs finite non-negative before/after evaluation loss") from None
    return {"baseline_loss":a,"candidate_loss":b,"delta":b-a,"report_sha256":digest(report),
            "job_sha256":report.get("job_sha256"),"qualification":"Loss is diagnostic; independent review is required."}

def snapshot(profile, label, note, report=None):
    if not isinstance(label,str) or not label.strip() or len(label)>80:
        raise ValueError("Enter a version name (up to 80 characters)")
    if not isinstance(note,str) or len(note)>4000:
        raise ValueError("Review note too long")
    p={**profile,"jobs":[]}
    return {"id":uuid.uuid4().hex,"profile_id":p["id"],"label":label.strip(),"note":note.strip(),
            "created_at":int(time.time()),"profile":p,"sha256":digest(p),
            "evaluation":report_summary(report,p["checkpoint"],p["revision"]) if report is not None else None}
