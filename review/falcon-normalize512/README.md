# Review request for a bounded Falcon normalize512 proof

[Discussion in pnp.fun #280](https://github.com/MuncleUscles/pnp.fun/issues/280) · [Proposed patch](falcon-proof.patch) · [Method and assumptions](METHOD.md) · [Local results](results.json)

**The stock checker returned `unknown` for the return/return pair.** This is a proof-method proposal for maintainers. The 17,300 gas figure comes from a local run on a disposable copy with the proposed change. It carries no hosted verdict or credit. The examples here are separate from the earlier implementation in [pq-ratchets #281](https://github.com/MuncleUscles/pq-ratchets/pull/281).

## What to review

The patch matches the live symbolic expressions for the compiled reference and candidate. It checks path conditions and the output predicate with a fresh, unconstrained total, then proves the relation between the two totals by bounded arithmetic. If the proof cannot establish the required facts, the normal solver still has to decide the pair.

The key review questions are whether the expression matching and carry bounds are sufficient, whether the query budgets are appropriate, and whether this belongs in a target-specific tactic or a more general checker interface.

| Local check | Observation |
|---|---|
| Stock result | No verdict. Both [diagnostic queries](diagnose.py) hit their separate 60 s time limits. |
| Temporary checker with patch | 6 reference paths and 3 candidate paths. The new tactic discharged one pair. The original logic handled the other 17. |
| Gas witness | Anvil 1.7.1 replayed 17,300 gas for the 974-byte runtime and 301,812 gas for the reference. |
| Regression checks | Two positive fixtures and ten rejected mutations, including a one-unit threshold change. |

## Reproduce the regression checks

Use a fresh directory with Git, tar and Docker on Linux. Set `review` to the absolute path of this directory in the downloaded review materials. Inspect the patch before running it. The test runs without a network connection inside a read-only container.

```bash
set -eu
review="$PWD"
scratch=$(mktemp -d)
git clone --no-checkout https://github.com/MuncleUscles/pnp.fun.git "$scratch/repo"
repo="$scratch/repo"
cd "$scratch"
git -C "$repo" archive 8dfc24f4ef9a23b03672e2d792d8123971540fd0 ratchet | tar -xf -
git apply --check "$review/falcon-proof.patch"
git apply "$review/falcon-proof.patch"
image=ghcr.io/muncleuscles/open-math-ratchet-v1@sha256:71dc4879cd4f5615ee540b8b24b3653e59b26a71decb982d15d7528c8ccdaf10
docker pull --platform=linux/amd64 "$image"
docker run --rm --pull=never --platform=linux/amd64 --network=none --read-only \
  --cap-drop=ALL --security-opt=no-new-privileges --cpus=2 --memory=6g \
  --memory-swap=6g --pids-limit=128 --user=65534:65534 --env=HOME=/tmp \
  --ulimit=nofile=1024:1024 --ulimit=fsize=67108864:67108864 \
  --env=PYTHONHASHSEED=0 --tmpfs=/tmp:rw,noexec,nosuid,size=256m \
  -v "$PWD/ratchet:/trusted/ratchet:ro" -v "$PWD/tests:/input:ro" \
  "$image" python3 -I -B -c 'import sys,runpy; sys.path.insert(0,"/trusted"); runpy.run_path("/input/test_partition_falcon.py",run_name="__main__")'
```

The patch contains the checker hook, [proof module](partition_falcon.py), [test code](test_partition_falcon.py) and two Yul fixtures. To reproduce the **local** full comparison after the regression test, use the same Docker invocation with the final Python command replaced by the following code. It runs the proposed version in the disposable directory.

```bash
python3 -I -B -c 'import sys
sys.path.insert(0,"/trusted")
from ratchet import evm_miter as m, evm_gas
with evm_gas.Anvil(evm_gas.binary_path()) as anvil:
    result=m.verify_bytes(open("/input/falcon_vectors/rotate.json","rb").read(),anvil)
    print("Local proposal",result["metric_value"],result["report"]["pairs"])'
```

For the stock diagnostic, mount the unmodified ratchet directory at `/trusted/ratchet` and a separate directory containing [diagnose.py](diagnose.py) and the rotate fixture renamed to `artifact.json` at `/input`. Use `python3 -I -B /input/diagnose.py`. This isolates the original solver queries and prints the reasons for undecided results. Timings can vary by machine.

Prepared by eser07 with Codex assistance. Fixture attribution is included in the Yul sources.
