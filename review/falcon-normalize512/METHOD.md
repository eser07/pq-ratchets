# A bounded output proof for ethfalcon-normalize512-evm

Would the maintainers consider a narrowly scoped partition proof for this target, similar to the existing unpackZ tactic? The [related discussion](https://github.com/MuncleUscles/pnp.fun/issues/280) concerns solver limits on the same target. The two local test vectors are research candidates. The existing [PR #281](https://github.com/MuncleUscles/pq-ratchets/pull/281) contains an earlier implementation.

The unmodified checker returned unknown for the successful return pair. Replaying its integer and bit-vector obligations separately gave a timeout on each 60-second check. The bit-level fallback declined the nonlinear terms. The 974-byte candidate consumed 17,300 gas locally. No hosted approval, credit or policy exception is claimed.

## Scope and review points

- The attached proposal uses the actual symbolically executed reference and candidate, with no allowlist of program hashes. It requires one successful path per program, no symbolic hashes, 32-byte returns and exact term multisets. The selector, minimum calldata size and canonical ranges for the first and third inputs must characterize both success paths.
- The scalar result must equal the norm threshold predicate gated on the canonical second input. The packed result must equal the complementary threshold predicate under the same gate. The total in each return is replaced with a fresh unconstrained 256-bit variable, so both checks are independent of any assumption about the energy in rejected signatures.
- For canonical inputs the arithmetic proof checks the full one-lane reduction domain. The packed energy is the sum of 1,024 complements of centered squares. Four products can be added before taking the middle digit. Lower digits are bounded by 28 × 12288², and the middle digit by 32 × 6144². Both fit in 32 bits. Each paired-lane permutation is tested on its bit basis. Multiplication by 2¹²⁸ modulo 2²⁵⁶ − 1 implements the final half swap because canonical reflected words cannot be all ones.
- A failed precondition, unsupported expression or undecided proof returns control to the ordinary solver. The proposal leaves the original source rebuild, corpus, revert comparisons and witnessed worst-case gas checks in place.
- Ten negative checks include a one-unit threshold mutation. A signature with nonzero coefficients 5833, 54 and 89 has norm 34,034,726. The reference and candidate return true. The stricter mutant returns false and is rejected by the proposed proof.

The test checkout was [8dfc24f4](https://github.com/MuncleUscles/pnp.fun/tree/8dfc24f4ef9a23b03672e2d792d8123971540fd0). The [comparison with protocol revision 3e136388](https://github.com/MuncleUscles/pnp.fun/compare/8dfc24f4ef9a23b03672e2d792d8123971540fd0...3e136388c6775347cad173285e263603fd65aea3) showed no change under ratchet or to scripts/verify_ratchet.py. The Docker image was pinned to the earlier local reproduction. All observations here are local.

Please review the arithmetic assumptions, expression matching, solver budgets and negative controls before considering adoption. The proposal does not authorize a submission or replace the hosted check.
