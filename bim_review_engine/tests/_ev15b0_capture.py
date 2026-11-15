import json, sys
sys.path.insert(0, ".")
from tests._ev15b0_enrich_cases import Cand, cases
from bim_engine.native_dimension_comparison import _enrich_candidate

def snapshot():
    res = {}
    for name, rec in cases().items():
        try:
            c = _enrich_candidate(Cand(), rec)
            res[name] = {k: getattr(c, k) for k in ("title_is","summary_is","detail_is","reviewer_action_is","uncertainty_is")}
        except Exception as exc:  # record failures too
            res[name] = {"error": f"{type(exc).__name__}: {exc}"}
    return res

if __name__ == "__main__":
    json.dump(snapshot(), open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
