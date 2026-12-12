"""Positive cases and soundness regressions for the proposed Falcon proof."""
from pathlib import Path
from copy import copy
import json, sys, hashlib
import z3 as z
from ratchet import evm_miter as m, symbolic_evm as s, partition_falcon as f

def test_falcon_partition():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    target='ethfalcon-normalize512-evm'
    data=m.load_target(target)
    limits=m.target_limits(data['target'])
    inputs=s.Shared(s.Calldata())
    fixtures=Path(__file__).parent/'falcon_vectors'
    def returning(code):
        outcomes=s.execute(code,inputs,'regression',limits)
        [ok]=[o for o in outcomes if o.ok]
        return ok
    def candidate(name):
        doc=json.loads((fixtures/(name+'.json')).read_text())
        tid,code=m.parse_artifact(doc)
        assert tid==target
        return code
    r=returning(data['reference'])
    first=candidate('rotate')
    c=returning(first)
    def accepted(out):
        return f.prove_partitioned_outputs(r,out,inputs.calldata)
    assert accepted(c) and accepted(returning(candidate('quick')))
    print('Two independent compiled candidates proved.',flush=True)
    # Either a zero output (invalid s2) or a true output must still obey
    # all guards, even if the norm terms themselves have the right shape.
    def with_term(x):
        out=copy(c)
        out.ret=[(x,i) for i in range(32)]
        return out
    expr,total=f.total(c,32)
    terms=total.children()
    mutants={
        'omit one summand':z.substitute(expr,(total,z.Sum(terms[1:]))),
        'duplicate instead of last':z.substitute(expr,(total,z.Sum(terms[:-1]+[terms[0]]))),
        'constant in sum':z.substitute(expr,(total,z.Sum(terms[:-1]+[s.ONE]))),
        'ignore s2 range':z.If(z.UGE(total,f.CAP-f.BOUND),s.ONE,s.ZERO),
        'invert output':expr ^ s.ONE,
        'extra data dependency':expr ^ z.ZeroExt(248,inputs.calldata.var(4000)),
        'always false':s.ZERO,
    }
    for name,term in mutants.items():
        assert not accepted(with_term(term)),name
    bad=copy(c)
    bad.path=[]
    assert not accepted(bad)
    bad=copy(c)
    bad.ret=c.ret[:-1]
    assert not accepted(bad)
    # Real compiled runtime mutation: make the threshold one stricter.
    # A norm of 34,034,726 is attained by an explicit four-square vector.
    old=bytes.fromhex('6408fdf8abda')
    assert first.count(old)==1
    stricter=first.replace(old,bytes.fromhex('6408fdf8abdb'))
    assert not accepted(returning(stricter))
    from math import isqrt
    for a in range(isqrt(f.BOUND),0,-1):
        rem=f.BOUND-a*a
        for b in range(isqrt(rem)+1):
            for k in range(isqrt(rem-b*b)+1):
                e=isqrt(rem-b*b-k*k)
                if a*a+b*b+k*k+e*e!=f.BOUND:
                    continue
                coeffs=[a,b,k,e]
                calldata=bytearray(bytes.fromhex('254db0af')+bytes(3072))
                for i,value in enumerate(coeffs):
                    p=1028+30-2*i
                    calldata[p:p+2]=value.to_bytes(2,'big')
                def output(code):
                    ok,ret,_,_=s.run_concrete(code,bytes(calldata),limits)
                    assert ok
                    return int.from_bytes(ret,'big')
                assert [output(x) for x in (data['reference'],first,stricter)]==[1,1,0]
                print(json.dumps(dict(negative_checks=len(mutants)+3,coefficients=coeffs,
                    norm=f.BOUND,returns=[1,1,0],candidate=hashlib.sha256(first).hexdigest())),flush=True)
                return
    raise AssertionError('Missing threshold witness')

if __name__=='__main__':
    test_falcon_partition()
