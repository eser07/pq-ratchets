"""Replay the return/return query only to record solver diagnostics."""
import json, sys, time, resource, hashlib
from pathlib import Path
sys.path.insert(0, '/trusted')
import z3
from ratchet import evm_miter as m, symbolic_evm as s, bv2int, bitblast_sat as bits
start=time.monotonic()
def report(**fields):
    print(json.dumps(dict(seconds=round(time.monotonic()-start,2),
        peakMiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024,**fields)),flush=True)
tid,cand=m.parse_artifact(json.loads(Path('/input/artifact.json').read_text()))
loaded=m.load_target(tid)
ref=loaded['reference']
limits=m.target_limits(loaded['target'])
sh=s.Shared(s.Calldata())
def success(code,label):
    outcomes=s.execute(code,sh,label,limits)
    [ok]=[o for o in outcomes if o.ok]
    return ok
r=success(ref,'reference')
c=success(cand,'candidate')
paths=sh.axioms()+list(r.path)+list(c.path)
formulas=paths+[m.mismatch(r,c)]
report(candidate=hashlib.sha256(cand).hexdigest(),ref=hashlib.sha256(ref).hexdigest(),
       gas=c.gas,wide=s.wide_arith(formulas),blastable=bits.blastable(formulas),
       blastable_reference=bits.blastable([s.chunk_terms(r.ret)[0][1]]),
       blastable_candidate=bits.blastable([s.chunk_terms(c.ret)[0][1]]))
def solve(name,solver,fs,limit):
    solver.set('rlimit',limit)
    solver.set('timeout',s.WALL_BACKSTOP_MS)
    solver.add(*fs)
    answer=solver.check()
    report(stage=name,rlimit=limit,wall_ms=s.WALL_BACKSTOP_MS,
           result=str(answer),reason=solver.reason_unknown() if answer==z3.unknown else None)
    return answer
def lift():
    lifted,lifter=bv2int.lift(formulas)
    return solve('int',z3.Solver(),lifted,m.EQ_INT_RLIMIT)
if lift()==z3.unknown:
    solve('QF_BV',z3.SolverFor('QF_BV'),formulas,m.EQ_BV_RLIMIT)
