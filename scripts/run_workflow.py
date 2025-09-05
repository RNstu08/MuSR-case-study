# scripts/run_workflow.py

from __future__ import annotations                  # future typing
import argparse                                     # CLI arguments
import json                                         # pretty-print summary
from musr_case.controllers.workflow import (        # our new workflow
    Workflow, RunConfig
)

# def parse_args() -> argparse.Namespace:
#     """Define CLI flags and parse them."""
#     p = argparse.ArgumentParser(description="Run the MuSR TaxLaw workflow with checkpoints.")
#     p.add_argument("--n", type=int, default=12, help="Number of cases to load from seeds_autogen.yaml")
#     p.add_argument("--resume-from", type=str, default=None,
#                    choices=[None, "cases", "calc", "plan", "cot"],  # allowed resume points
#                    help="Resume pipeline from a specific stage")
#     p.add_argument("--no-dedupe", action="store_true", help="Disable near-duplicate filtering")
#     p.add_argument("--no-mask", action="store_true", help="Disable leakage masking")
#     return p.parse_args()

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run the MuSR TaxLaw workflow with checkpoints.")
    p.add_argument("--n", type=int, default=12, help="Number of cases to load from seeds_autogen.yaml")
    p.add_argument("--resume-from", type=str, default=None,
                   help="Resume pipeline from: cases | calc | plan | cot")
    p.add_argument("--no-dedupe", action="store_true", help="Disable near-duplicate filtering")
    p.add_argument("--no-mask", action="store_true", help="Disable leakage masking")
    args = p.parse_args()
    # manual validation so None is allowed
    valid = {None, "cases", "calc", "plan", "cot"}
    if args.resume_from not in valid:
        raise SystemExit("--resume-from must be one of: cases, calc, plan, cot (or omit)")
    return args


def main() -> None:
    """Build config, run workflow, and print a tiny JSON summary."""
    args = parse_args()                              # parse CLI
    cfg = RunConfig(
        n_cases=args.n,                              # number of cases
        resume_from=args.resume_from,                # resume stage or None
        enforce_dedupe=not args.no_dedupe,           # enable dedupe unless flagged off
        mask_leakage=not args.no_mask,               # enable leakage mask unless off
    )
    wf = Workflow(cfg)                               # construct workflow
    items = wf.run()                                 # run stages

    # Print a tiny summary like prior steps did
    print(">>")                                      # delimiter
    print(json.dumps({
        "n_items": len(items),                       # count
        "dataset": "outputs\\dataset.jsonl",         # where saved
        "checkpoints": "outputs\\checkpoints\\*.jsonl" # where intermediates live
    }, indent=2))

if __name__ == "__main__":                           # entry point
    main()                                           # execute
