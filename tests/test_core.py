# SPDX-License-Identifier: MIT
import csv, json, subprocess, sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from courier_weight_guard.core import (audit_rows, summarize, dispute_draft,
    volumetric_weight, expected_charge)

TODAY=date(2026,12,25)
BASE=dict(consignment_id="X1",courier="Demo",zone="inside",sku="TEE",
  declared_weight_kg="0.4",packed_weight_kg="0.45",length_cm="25",width_cm="20",
  height_cm="4",billed_weight_kg="0.5",charged_taka="70",base_weight_kg="1",
  base_charge_taka="70",slab_kg="0.5",extra_per_slab_taka="20",
  volumetric_divisor="5000",evidence_photo="yes",ship_date="2026-12-20",
  dispute_deadline="2026-12-31")
def row(**kw):
    r=dict(BASE); r.update(kw); return r
def one(**kw): return audit_rows([row(**kw)],today=TODAY)[0]

def test_volumetric(): assert volumetric_weight(30,25,10)==1.5
def test_volumetric_missing(): assert volumetric_weight(30,None,10) is None
def test_expected_base(): assert expected_charge(0.9,1,70,0.5,20)==70
def test_expected_slabs(): assert expected_charge(1.83,1,120,0.5,30)==180
def test_expected_exact_slab_edge(): assert expected_charge(1.5,1,70,0.5,20)==90
def test_ok(): assert one().verdict=="OK"
def test_disputable():
    f=one(charged_taka="220",billed_weight_kg="2")
    assert f.verdict=="OVERCHARGED_DISPUTABLE" and f.overcharge_taka==150
def test_no_evidence():
    assert one(charged_taka="220",evidence_photo="no").verdict=="OVERCHARGED_NO_EVIDENCE"
def test_deadline_passed():
    assert one(charged_taka="220",dispute_deadline="2026-12-10").verdict=="OVERCHARGED_DEADLINE_PASSED"
def test_volumetric_trap():
    f=one(length_cm="30",width_cm="25",height_cm="10",charged_taka="90",billed_weight_kg="1.5")
    assert "VOLUMETRIC_TRAP" in f.flags and f.verdict=="VOLUMETRIC_TRAP"
def test_under_declared():
    f=one(declared_weight_kg="0.2",packed_weight_kg="0.9",charged_taka="70")
    assert f.verdict=="UNDER_DECLARED"
def test_billed_inflated_no_overcharge():
    f=one(billed_weight_kg="3",charged_taka="70")
    assert f.verdict=="BILLED_WEIGHT_INFLATED"
def test_missing_dimensions():
    assert one(length_cm="",width_cm="",height_cm="").verdict=="MISSING_DIMENSIONS"
def test_duplicate():
    fs=audit_rows([row(),row()],today=TODAY)
    assert fs[1].verdict=="DUPLICATE_CONSIGNMENT"
def test_tolerance_ignores_small():
    assert one(charged_taka="74").verdict=="OK"
def test_custom_divisor():
    f=one(volumetric_divisor="4000",length_cm="40",width_cm="25",height_cm="10",
          charged_taka="90",billed_weight_kg="2.5")
    assert abs(f.volumetric_kg-2.5)<1e-9
def test_summary_and_draft():
    fs=audit_rows([row(charged_taka="220"),row(consignment_id="X2")],today=TODAY)
    s=summarize(fs); assert s["disputable_taka"]==150 and s["disputable_count"]==1
    assert "X1" in dispute_draft(fs,"en") and "Tk 150" in dispute_draft(fs,"bn")
def test_bn_note():
    assert "ডিসপিউট" in one(charged_taka="220").note_bn
def test_example_csv():
    p=Path(__file__).resolve().parents[1]/"examples"/"parcels.csv"
    rows=list(csv.DictReader(open(p,encoding="utf-8")))
    fs=audit_rows(rows,today=TODAY)
    verdicts={f.parcel.consignment_id:f.verdict for f in fs}
    assert verdicts["DEMO-001"]=="OVERCHARGED_DISPUTABLE"
    assert verdicts["DEMO-002"]=="OVERCHARGED_NO_EVIDENCE"
    assert verdicts["DEMO-003"]=="OK"
    assert verdicts["DEMO-004"]=="OVERCHARGED_DEADLINE_PASSED"
    assert verdicts["DEMO-005"]=="MISSING_DIMENSIONS"
    assert summarize(fs)["disputable_taka"]==100
def test_cli_json_and_strict():
    root=Path(__file__).resolve().parents[1]
    out=subprocess.run([sys.executable,"-m","courier_weight_guard","audit",
        "examples/parcels.csv","--today","2026-12-25","--format","json"],
        cwd=root,capture_output=True,text=True)
    assert out.returncode==0 and json.loads(out.stdout)["summary"]["parcels"]==5
    out2=subprocess.run([sys.executable,"-m","courier_weight_guard","audit",
        "examples/parcels.csv","--today","2026-12-25","--strict"],
        cwd=root,capture_output=True,text=True)
    assert out2.returncode==1
