"""Proposed, independent success-pair lemma for ethfalcon-normalize512-evm.

All checks are sufficient conditions. Unsupported expressions and solver
unknowns must fall back to the stock decision. No accepted artifact hashes
or precomputed answers. The tactic consumes the *actual* symbolic outcomes.
"""
from collections import Counter
import z3 as z
from ratchet import symbolic_evm as evm

C = 6144
Q = 2*C+1
BOUND = 34034726
CAP = 1024*C*C
R = 1 << 128
MOD = R**2
UNIT = (MOD-1)//65535
EVEN = 65535*((MOD-1)//((1<<32)-1))
simp = evm.simp

class Unsupported(Exception):
    pass

def require(condition, description):
    if not condition:
        raise Unsupported(description)

def prove(condition, logic='QF_BV'):
    solver = z.SolverFor(logic)
    solver.set(timeout=30000, rlimit=20_000_000)
    solver.add(z.Not(condition))
    require(solver.check() == z.unsat, 'unproved obligation: '+logic)

def reference_terms(a, b, h):
    def lanes(x):
        return [simp(z.ZeroExt(240,z.Extract(i+15,i,x))) for i in range(0,256,16)]
    def square(x, second):
        g = simp(evm.flag(z.UGT(x,C)))
        t = simp(evm.s_mul(x,simp(evm.ONE-g)))
        d = simp(Q-x)
        y = simp(t+simp(evm.s_mul(g,d))) if second else simp(simp(evm.s_mul(d,g))+t)
        return simp(evm.s_mul(y,y))
    first = [simp(evm.s_addmod(v,simp(Q-u),evm.bv(Q))) for u,v in zip(lanes(a),lanes(h))]
    return [square(x,False) for x in first]+[square(x,True) for x in lanes(b)]

def shr(x, shift):
    return simp(z.LShR(x,shift))

def reduce_word(x, twice):
    def flag(k):
        return shr(simp(simp(x+(32768-k)*UNIT) & (32768*UNIT)),15)
    n = flag(Q)
    if twice:
        n = simp(flag(2*Q)+n)
    return simp(simp(-Q*n)+x)

def reverse_pairs(x, rotate):
    for k in (32,64):
        mask = (MOD-1)//((1<<k)+1)
        x = simp(simp(shr(x,k)&mask) | simp(simp(x&mask)<<k))
    if rotate:
        return simp(evm.s_mulmod(evm.bv(R),x,evm.bv(MOD-1)))
    return simp(shr(x,128) | simp(x<<128))

def packed_term(a,b,h,rotate):
    def half(v,shift):
        return simp((shr(v,shift) if shift else v)&EVEN)
    d = reduce_word(simp(simp(h+(Q+C)*UNIT)-a),True)
    t = reduce_word(simp(b+C*UNIT),False)
    products = []
    for x in (d,t):
        y = reverse_pairs(simp((Q-1)*UNIT-x),rotate)
        for k in (0,16):
            products.append(simp(half(y,k)*half(x,k)))
    return shr(simp(sum(products)),224)

def arithmetic():
    # At every possible a,h,b in [0,Q), h+Q+C and b+C fit in
    # 16 bits, and subtracting a never borrows from the next lane.
    require(2*Q+C-1 < 65536 and C+1 > 0, 'input bound')
    for shift, lo, n in ((Q+C,1-Q,2),(C,0,1)):
        for v in range(lo,Q):
            x = shift+v
            bits = [x+32768-j*Q for j in range(1,n+1)]
            require(all(0<=y<65536 for y in bits),'threshold overflow')
            correction = Q*sum(y >> 15 for y in bits)
            require(0<=correction<=x<65536,'carry or borrow')
            u = x-correction
            r = v%Q
            centered = Q-r if r>C else r
            require(0<=u<Q and u*(Q-1-u)==C*C-centered**2,'reduction')
    # Before MULMOD, the word is a permutation of 16 reflected lanes,
    # each <= Q-1. It cannot be all ones. The rotation remainder is unique.
    require((Q-1)*UNIT < MOD-1,'MULMOD exceptional case')
    hi,lo = z.FreshInt(), z.FreshInt()
    x = hi*R+lo
    swapped = lo*R+hi
    prove(z.Implies(z.And(0<=hi,hi<R,0<=lo,lo<R,x<MOD-1),
                    z.And(x*R==hi*(MOD-1)+swapped,0<=swapped,swapped<MOD-1)), 'QF_LIA')
    # The shifts and masks preserve bitwise unions. One-hot inputs suffice
    # to check the full permutation and both complementary lane projections.
    for i in range(256):
        x = 1<<i
        for k in (32,64):
            mask = (MOD-1)//((1<<k)+1)
            x = ((x>>k)&mask)|((x&mask)<<k)
        x = ((x<<128)%MOD)|(x>>128)
        j,off = divmod(i,32)
        require(x==1<<(32*(7-j)+off),'reversal')
        for p in (0,16):
            require(((x>>p)&EVEN)==(1<<(32*(7-j)+off%16) if off//16==p//16 else 0),'projection')
    # In each radix-2^32 convolution term (i,j) lands at i+7-j.
    # Digit 7 contains only self-products. Every lower digit is carry-free
    # even across four accumulated products. Higher digits are discarded.
    bounds = [0]*15
    for i in range(8):
        for j in range(8):
            bounds[i+7-j] += 4*(C*C if i==j else (Q-1)**2)
    require(max(bounds)<2**32 and bounds[7]==32*C*C,'diagonal overflow')
    require(32*bounds[7]==CAP<MOD and BOUND<CAP,'total overflow')
    n=z.FreshInt()
    prove(z.Implies(z.And(n>=0,n<=CAP),(n<=BOUND)==(CAP-n>=CAP-BOUND)),'QF_LIA')

def total(outcome, count):
    require(outcome.ok and len(outcome.ret)==32,'not a word')
    expr = evm.chunk_terms(outcome.ret)[0][1]
    todo,seen = [expr],set()
    while todo:
        u=todo.pop()
        require(z.is_expr(u),'constant output')
        if u.get_id() in seen:
            continue
        seen.add(u.get_id())
        require(len(seen)<120000,'expression budget')
        if z.is_app_of(u,z.Z3_OP_BADD) and u.size()==256 and u.num_args()==count:
            return expr,u
        todo.extend(u.children())
    raise Unsupported('no complete sum')

def same_terms(expr,expected):
    return Counter(x.get_id() for x in expr.children())==Counter(x.get_id() for x in expected)

def discharge(ref,cand,calldata):
    rx,rs = total(ref,1024)
    cx,cs = total(cand,32)
    def word(p):
        return z.Concat([calldata.var(p+i) for i in range(32)])
    triples = [(word(p),word(p+1024),word(p+2048)) for p in range(4,1028,32)]
    expected = [t for a,b,h in triples for t in reference_terms(a,b,h)]
    require(same_terms(rs,expected),'reference expression')
    require(any(same_terms(cs,[packed_term(a,b,h,k) for a,b,h in triples])
                for k in (True,False)),'candidate expression')
    def valid(w):
        return z.And([z.ULT(z.Extract(i+15,i,w),Q) for i in range(0,256,16)])
    good = z.And([valid(w) for a,b,h in triples for w in (a,h)])
    sig = z.And([valid(b) for a,b,h in triples])
    # Success implies canonical first and third inputs. For an invalid
    # second input, both outputs must be zero for every possible total.
    abi = z.And(z.UGE(calldata.size32,3076),z.Extract(255,224,word(0))==0x254db0af)
    for side in (ref,cand):
        prove(z.And(*side.path)==z.And(abi,good))
    w = z.FreshConst(z.BitVecSort(256),'arbitrary_norm')
    for output,acc,accept in ((rx,rs,z.ULE(w,BOUND)),(cx,cs,z.UGE(w,CAP-BOUND))):
        prove(z.substitute(output,(acc,w))==z.If(z.And(sig,accept),evm.ONE,evm.ZERO))
    arithmetic()

def prove_partitioned_outputs(ref,cand,calldata):
    try:
        discharge(ref,cand,calldata)
    except (Unsupported,z.Z3Exception,RecursionError):
        return False
    return True
