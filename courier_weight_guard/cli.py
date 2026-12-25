# SPDX-License-Identifier: MIT
# Author: Abu Samet Ibna Haque
from __future__ import annotations
import argparse, csv, io, json, sys
from datetime import date
from .core import audit_rows, summarize, dispute_draft

def main(argv=None):
    ap=argparse.ArgumentParser(prog="courier-weight-guard",
        description="Offline courier weight-charge audit for Bangladesh F-commerce (EN/BN).")
    sub=ap.add_subparsers(dest="cmd", required=True)
    a=sub.add_parser("audit", help="Audit a parcels CSV against your own rate card")
    a.add_argument("csv"); a.add_argument("--today", default=None)
    a.add_argument("--format", choices=["text","json","csv"], default="text")
    a.add_argument("--lang", choices=["en","bn"], default="en")
    a.add_argument("--tolerance-taka", type=float, default=5.0)
    a.add_argument("--strict", action="store_true",
                   help="Exit 1 if any disputable overcharge or duplicate is found")
    args=ap.parse_args(argv)
    today=date.fromisoformat(args.today) if args.today else date.today()
    with open(args.csv, newline="", encoding="utf-8-sig") as fh:
        rows=list(csv.DictReader(fh))
    findings=audit_rows(rows, today=today, tolerance_taka=args.tolerance_taka)
    summary=summarize(findings)
    if args.format=="json":
        print(json.dumps({"summary":summary,"findings":[f.as_dict() for f in findings],
                          "dispute_draft":dispute_draft(findings,args.lang)},
                         ensure_ascii=False, indent=2))
    elif args.format=="csv":
        out=io.StringIO(); w=csv.writer(out)
        w.writerow(["consignment_id","courier","sku","chargeable_kg","billed_weight_kg",
                    "charged_taka","expected_taka","overcharge_taka","verdict","flags"])
        for f in findings:
            d=f.as_dict()
            w.writerow([d["consignment_id"],d["courier"],d["sku"],d["chargeable_kg"],
                        d["billed_weight_kg"],d["charged_taka"],d["expected_taka"],
                        d["overcharge_taka"],d["verdict"],";".join(d["flags"])])
        sys.stdout.write(out.getvalue())
    else:
        bn=args.lang=="bn"
        print("কুরিয়ার ওজন চার্জ অডিট" if bn else "Courier weight-charge audit")
        print(f"{'পার্সেল' if bn else 'Parcels'}: {summary['parcels']}  "
              f"{'মোট অতিরিক্ত' if bn else 'Total overcharge'}: Tk {summary['total_overcharge_taka']:.0f}  "
              f"{'ডিসপিউটযোগ্য' if bn else 'Disputable (with evidence)'}: Tk {summary['disputable_taka']:.0f} "
              f"({summary['disputable_count']})")
        for f in findings:
            print(f"[{f.verdict}] {f.note_bn if bn else f.note_en}")
        if summary["repeat_sku_fixes"]:
            print(("বারবার ঠিক করতে হবে এমন SKU: " if bn else "Repeat SKU fixes: ")
                  + ", ".join(f"{s} x{n}" for s,n in summary["repeat_sku_fixes"]))
        print("\n"+dispute_draft(findings,args.lang))
    if args.strict and (summary["disputable_count"] or summary["verdicts"].get("DUPLICATE_CONSIGNMENT")):
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
