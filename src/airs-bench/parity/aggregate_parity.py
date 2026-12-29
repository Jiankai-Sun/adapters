"""Aggregate parity runs into a parity_experiment.json entry.

Per-run value = AIRS-Bench normalized score, unclipped above (lower-clipped at 0 only), exactly the
upstream notebook's convention. A run whose submission is missing/invalid scores 0 on both sides.
"""
import argparse, glob, json, math, os, re, statistics as st

def val(j):
    if "normalized_score" in j: return max(j["normalized_score"], 0.0)
    return 0.0  # invalid / missing submission
def key(s): return re.sub(r"[^a-z0-9]", "", s.lower())

def load(harbor_jobs, orig_dir):
    H, O = {}, {}
    for g in harbor_jobs:
        for m in sorted(glob.glob(f"{g}/*/verifier/metrics.json")):
            t = re.sub(r"__[A-Za-z0-9]+$", "", os.path.basename(os.path.dirname(os.path.dirname(m))))
            H.setdefault(key(t), []).append(val(json.load(open(m))))
    for d in sorted(glob.glob(f"{orig_dir}/*/run*")):
        m = os.path.join(d, "metrics.json")
        v = val(json.load(open(m))) if os.path.exists(m) else 0.0
        O.setdefault(d.split("/")[-2], []).append(v)
    out = {}
    for up, ov in O.items():
        hk = [k for k in H if key(up).startswith(k)]
        if hk: out[up] = (ov, H[hk[0]])
    return out

def ms(xs):
    m = sum(xs) / len(xs)
    se = st.stdev(xs) / math.sqrt(len(xs)) if len(xs) > 1 else float("nan")
    return f"{m:.3f} +/- {se:.3f}"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--harbor-jobs", required=True); ap.add_argument("--orig-dir", required=True)
    ap.add_argument("--model", required=True); ap.add_argument("--agent", required=True)
    ap.add_argument("--date", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    data = load(a.harbor_jobs.split(","), a.orig_dir)
    metrics = []
    for up in sorted(data):
        ov, hv = data[up]
        metrics.append({"benchmark_name": "AIRS-Bench", "metric": f"normalized score (unclipped above) - {up}",
                        "original": ms(ov), "harbor": ms(hv), "original_runs": [round(x, 4) for x in ov],
                        "harbor_runs": [round(x, 4) for x in hv]})
    n = min(len(v[0]) for v in data.values())
    orun = [sum(v[0][i] for v in data.values()) / len(data) for i in range(n)]
    hrun = [sum(v[1][i] for v in data.values()) / len(data) for i in range(n)]
    metrics.insert(0, {"benchmark_name": "AIRS-Bench", "metric": f"normalized score (unclipped above), mean over {len(data)} tasks",
                       "original": ms(orun), "harbor": ms(hrun), "original_runs": [round(x, 4) for x in orun],
                       "harbor_runs": [round(x, 4) for x in hrun]})
    entry = {"adapter_name": "airs-bench", "agent": a.agent, "model": a.model, "date": a.date,
             "adapted_benchmark_size": 20, "parity_benchmark_size": len(data), "number_of_runs": n,
             "notes": None, "original_parity_repo": None, "adapter_pr": [], "dataset_pr": [], "parity_pr": [],
             "metrics": metrics}
    json.dump(entry, open(a.out, "w"), indent=2)
    print(json.dumps({m["metric"][:75]: (m["original"], m["harbor"]) for m in metrics}, indent=1))

if __name__ == "__main__":
    main()
