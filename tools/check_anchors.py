"""Check a saved evidence log against its anchor file.  python tools/check_anchors.py LOG.jsonl ANCHORS.jsonl"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hydrowitness.evidence_log import verify_records                      # noqa: E402
from hydrowitness.security.anchor import check_anchors, read_anchor_file  # noqa: E402


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    recs = [json.loads(x) for x in open(argv[0], encoding="utf-8") if x.strip()]
    ok_chain, bad, msg = verify_records(recs)
    ok_anchor, problems = check_anchors(recs, read_anchor_file(argv[1]))
    print(f"chain: {'intact' if ok_chain else 'BROKEN at ' + str(bad)} ({msg})")
    print("anchors: all matched" if ok_anchor else "anchors: PROBLEMS\n  " + "\n  ".join(problems))
    return 0 if ok_chain and ok_anchor else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
