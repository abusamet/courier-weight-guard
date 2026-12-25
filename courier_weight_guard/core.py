# SPDX-License-Identifier: MIT
# Author: Abu Samet Ibna Haque
"""Core audit logic. Stdlib only, fully offline.

Rate model (all seller-supplied, nothing hard-coded from any courier):
  volumetric_kg = length_cm * width_cm * height_cm / volumetric_divisor
  chargeable_kg = max(packed_weight_kg, volumetric_kg)
  expected_taka = base_charge_taka
                  + ceil(max(0, chargeable - base_weight_kg) / slab_kg)
                    * extra_per_slab_taka
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field
from datetime import date
from typing import Dict, Iterable, List, Optional

YES={"yes","y","true","1","ha","hya","আছে"}

def _f(v, default=None):
    try:
        if v is None or str(v).strip()=="":
            return default
        return float(str(v).replace(",","").strip())
    except ValueError:
        return default

def _d(v):
    try:
        return date.fromisoformat(str(v).strip()) if v and str(v).strip() else None
    except ValueError:
        return None

def volumetric_weight(length_cm, width_cm, height_cm, divisor=5000.0):
    if not all(x and x>0 for x in (length_cm,width_cm,height_cm)) or not divisor:
        return None
    return length_cm*width_cm*height_cm/divisor

def expected_charge(chargeable_kg, base_weight_kg, base_charge_taka, slab_kg, extra_per_slab_taka):
    if chargeable_kg is None or base_charge_taka is None:
        return None
    slab=slab_kg if slab_kg and slab_kg>0 else 0.5
    base_w=base_weight_kg if base_weight_kg is not None else 1.0
    extra=extra_per_slab_taka or 0.0
    over=max(0.0, chargeable_kg-base_w)
    slabs=math.ceil(over/slab-1e-9) if over>0 else 0
    return round(base_charge_taka+slabs*extra,2)

@dataclass
class Parcel:
    consignment_id:str; courier:str=""; zone:str=""; sku:str=""
    declared_weight_kg:Optional[float]=None; packed_weight_kg:Optional[float]=None
    length_cm:Optional[float]=None; width_cm:Optional[float]=None; height_cm:Optional[float]=None
    billed_weight_kg:Optional[float]=None; charged_taka:Optional[float]=None
    base_weight_kg:float=1.0; base_charge_taka:Optional[float]=None
    slab_kg:float=0.5; extra_per_slab_taka:float=0.0; volumetric_divisor:float=5000.0
    evidence_photo:bool=False; ship_date:Optional[date]=None; dispute_deadline:Optional[date]=None
    @classmethod
    def from_row(cls,row):
        g=lambda k: row.get(k,"")
        return cls(
            consignment_id=str(g("consignment_id")).strip(),
            courier=str(g("courier")).strip(), zone=str(g("zone")).strip(),
            sku=str(g("sku")).strip(),
            declared_weight_kg=_f(g("declared_weight_kg")),
            packed_weight_kg=_f(g("packed_weight_kg")),
            length_cm=_f(g("length_cm")), width_cm=_f(g("width_cm")), height_cm=_f(g("height_cm")),
            billed_weight_kg=_f(g("billed_weight_kg")), charged_taka=_f(g("charged_taka")),
            base_weight_kg=_f(g("base_weight_kg"),1.0), base_charge_taka=_f(g("base_charge_taka")),
            slab_kg=_f(g("slab_kg"),0.5), extra_per_slab_taka=_f(g("extra_per_slab_taka"),0.0),
            volumetric_divisor=_f(g("volumetric_divisor"),5000.0),
            evidence_photo=str(g("evidence_photo")).strip().lower() in YES,
            ship_date=_d(g("ship_date")), dispute_deadline=_d(g("dispute_deadline")))

@dataclass
class Finding:
    parcel:Parcel; verdict:str; volumetric_kg:Optional[float]; chargeable_kg:Optional[float]
    expected_taka:Optional[float]; overcharge_taka:float; flags:List[str]=field(default_factory=list)
    note_en:str=""; note_bn:str=""
    def as_dict(self):
        p=self.parcel
        return {"consignment_id":p.consignment_id,"courier":p.courier,"zone":p.zone,"sku":p.sku,
          "declared_weight_kg":p.declared_weight_kg,"packed_weight_kg":p.packed_weight_kg,
          "volumetric_kg":round(self.volumetric_kg,3) if self.volumetric_kg is not None else None,
          "chargeable_kg":round(self.chargeable_kg,3) if self.chargeable_kg is not None else None,
          "billed_weight_kg":p.billed_weight_kg,"charged_taka":p.charged_taka,
          "expected_taka":self.expected_taka,"overcharge_taka":self.overcharge_taka,
          "verdict":self.verdict,"flags":self.flags,"evidence_photo":p.evidence_photo,
          "note_en":self.note_en,"note_bn":self.note_bn}

def audit_rows(rows:Iterable[Dict], today:Optional[date]=None, tolerance_taka:float=5.0,
               weight_tolerance_kg:float=0.1):
    today=today or date.today()
    parcels=[Parcel.from_row(r) for r in rows if str(r.get("consignment_id","")).strip()]
    seen={}; findings=[]
    for p in parcels:
        flags=[]
        vol=volumetric_weight(p.length_cm,p.width_cm,p.height_cm,p.volumetric_divisor)
        if vol is None: flags.append("MISSING_DIMENSIONS")
        actual=p.packed_weight_kg if p.packed_weight_kg is not None else p.declared_weight_kg
        chargeable=max([x for x in (actual,vol) if x is not None],default=None)
        exp=expected_charge(chargeable,p.base_weight_kg,p.base_charge_taka,p.slab_kg,p.extra_per_slab_taka)
        over=round((p.charged_taka-exp),2) if (p.charged_taka is not None and exp is not None) else 0.0
        if p.consignment_id in seen: flags.append("DUPLICATE_CONSIGNMENT")
        seen[p.consignment_id]=seen.get(p.consignment_id,0)+1
        if vol is not None and actual and vol>actual*1.5: flags.append("VOLUMETRIC_TRAP")
        if p.declared_weight_kg is not None and chargeable is not None and chargeable>p.declared_weight_kg+weight_tolerance_kg:
            flags.append("UNDER_DECLARED")
        slab=p.slab_kg if p.slab_kg and p.slab_kg>0 else 0.5
        slab_ceiling=math.ceil(chargeable/slab-1e-9)*slab if chargeable is not None else None
        if vol is not None and p.billed_weight_kg is not None and slab_ceiling is not None and p.billed_weight_kg>slab_ceiling+weight_tolerance_kg:
            flags.append("BILLED_WEIGHT_INFLATED")
        deadline_passed=bool(p.dispute_deadline and today>p.dispute_deadline)
        if deadline_passed: flags.append("DEADLINE_PASSED")
        # Verdict priority: money first, then seller-side fixes.
        if "DUPLICATE_CONSIGNMENT" in flags:
            verdict="DUPLICATE_CONSIGNMENT"
        elif over>tolerance_taka and deadline_passed:
            verdict="OVERCHARGED_DEADLINE_PASSED"
        elif over>tolerance_taka and p.evidence_photo:
            verdict="OVERCHARGED_DISPUTABLE"
        elif over>tolerance_taka:
            verdict="OVERCHARGED_NO_EVIDENCE"
        elif "BILLED_WEIGHT_INFLATED" in flags:
            verdict="BILLED_WEIGHT_INFLATED"
        elif "VOLUMETRIC_TRAP" in flags:
            verdict="VOLUMETRIC_TRAP"
        elif "UNDER_DECLARED" in flags:
            verdict="UNDER_DECLARED"
        elif vol is None:
            verdict="MISSING_DIMENSIONS"
        else:
            verdict="OK"
        note_en,note_bn=_notes(p,verdict,vol,chargeable,exp,over)
        findings.append(Finding(p,verdict,vol,chargeable,exp,over,flags,note_en,note_bn))
    return findings

def _notes(p,verdict,vol,chargeable,exp,over):
    cid=p.consignment_id
    if verdict=="OVERCHARGED_DISPUTABLE":
        return (f"{cid}: charged Tk {p.charged_taka:.0f}, rate-card expected Tk {exp:.0f} "
                f"(chargeable {chargeable:.2f} kg). Dispute Tk {over:.0f} with scale/tape photos.",
                f"{cid}: চার্জ Tk {p.charged_taka:.0f}, রেট কার্ড অনুযায়ী Tk {exp:.0f} "
                f"(চার্জযোগ্য {chargeable:.2f} kg)। স্কেল/টেপের ছবি দিয়ে Tk {over:.0f} ডিসপিউট করুন।")
    if verdict=="OVERCHARGED_NO_EVIDENCE":
        return (f"{cid}: overcharged by Tk {over:.0f} but no evidence photo recorded — "
                "photograph packed parcels on a scale from now on.",
                f"{cid}: Tk {over:.0f} বেশি চার্জ, কিন্তু প্রমাণের ছবি নেই — এখন থেকে স্কেলে রেখে ছবি তুলুন।")
    if verdict=="OVERCHARGED_DEADLINE_PASSED":
        return (f"{cid}: overcharged by Tk {over:.0f}, dispute deadline passed — audit weekly, not monthly.",
                f"{cid}: Tk {over:.0f} বেশি চার্জ, ডিসপিউটের সময় শেষ — মাসে নয়, প্রতি সপ্তাহে অডিট করুন।")
    if verdict=="VOLUMETRIC_TRAP":
        return (f"{cid}: volumetric {vol:.2f} kg dwarfs packed weight — use a smaller box/mailer for {p.sku or 'this SKU'}.",
                f"{cid}: ভলিউমেট্রিক {vol:.2f} kg আসল ওজনের চেয়ে অনেক বেশি — {p.sku or 'এই SKU'}-এর জন্য ছোট বক্স/মেইলার ব্যবহার করুন।")
    if verdict=="UNDER_DECLARED":
        return (f"{cid}: declared {p.declared_weight_kg} kg but chargeable is {chargeable:.2f} kg — fix the SKU packed weight/box data.",
                f"{cid}: ঘোষিত {p.declared_weight_kg} kg কিন্তু চার্জযোগ্য {chargeable:.2f} kg — SKU-এর প্যাকড ওজন/বক্স তথ্য ঠিক করুন।")
    if verdict=="BILLED_WEIGHT_INFLATED":
        return (f"{cid}: billed {p.billed_weight_kg} kg vs chargeable {chargeable:.2f} kg — ask courier for hub measurement.",
                f"{cid}: বিল {p.billed_weight_kg} kg, চার্জযোগ্য {chargeable:.2f} kg — কুরিয়ারের কাছে হাব মাপ চান।")
    if verdict=="DUPLICATE_CONSIGNMENT":
        return (f"{cid}: same consignment billed more than once — dispute the duplicate line.",
                f"{cid}: একই কনসাইনমেন্ট একাধিকবার বিল হয়েছে — ডুপ্লিকেট লাইন ডিসপিউট করুন।")
    if verdict=="MISSING_DIMENSIONS":
        return (f"{cid}: no box dimensions recorded — volumetric weight cannot be checked.",
                f"{cid}: বক্সের মাপ নেই — ভলিউমেট্রিক ওজন যাচাই করা যাচ্ছে না।")
    return (f"{cid}: charge matches the rate card.", f"{cid}: চার্জ রেট কার্ডের সঙ্গে মিলেছে।")

def summarize(findings):
    disputable=[f for f in findings if f.verdict=="OVERCHARGED_DISPUTABLE"]
    over=[f for f in findings if f.overcharge_taka>5]
    by_courier={}; by_sku={}
    for f in findings:
        c=by_courier.setdefault(f.parcel.courier or "(unknown)",{"parcels":0,"overcharge_taka":0.0,"disputable_taka":0.0})
        c["parcels"]+=1; c["overcharge_taka"]=round(c["overcharge_taka"]+max(0.0,f.overcharge_taka),2)
        if f.verdict=="OVERCHARGED_DISPUTABLE":
            c["disputable_taka"]=round(c["disputable_taka"]+f.overcharge_taka,2)
        if f.parcel.sku and ("VOLUMETRIC_TRAP" in f.flags or "UNDER_DECLARED" in f.flags):
            by_sku[f.parcel.sku]=by_sku.get(f.parcel.sku,0)+1
    verdicts={}
    for f in findings: verdicts[f.verdict]=verdicts.get(f.verdict,0)+1
    return {"parcels":len(findings),"verdicts":verdicts,
      "total_overcharge_taka":round(sum(max(0.0,f.overcharge_taka) for f in findings),2),
      "disputable_taka":round(sum(f.overcharge_taka for f in disputable),2),
      "disputable_count":len(disputable),
      "by_courier":by_courier,
      "repeat_sku_fixes":sorted(by_sku.items(),key=lambda kv:-kv[1])}

def dispute_draft(findings, lang="en"):
    rows=[f for f in findings if f.verdict=="OVERCHARGED_DISPUTABLE"]
    if not rows:
        return ("No disputable overcharge with evidence found." if lang=="en"
                else "প্রমাণসহ ডিসপিউটযোগ্য অতিরিক্ত চার্জ পাওয়া যায়নি।")
    total=sum(f.overcharge_taka for f in rows)
    if lang=="bn":
        lines=[f"আসসালামু আলাইকুম, নিচের {len(rows)}টি কনসাইনমেন্টে ওজন চার্জ বেশি নেওয়া হয়েছে। "
               f"মোট Tk {total:.0f} ক্রেডিট/সমন্বয় অনুরোধ করছি। স্কেল ও টেপের ছবি সংযুক্ত।"]
        lines+=[f"- {f.parcel.consignment_id}: বিল Tk {f.parcel.charged_taka:.0f}, "
                f"রেট কার্ড অনুযায়ী Tk {f.expected_taka:.0f}, পার্থক্য Tk {f.overcharge_taka:.0f}" for f in rows]
        return "\n".join(lines)
    lines=[f"Hello, the {len(rows)} consignments below were charged above our agreed rate card "
           f"for their chargeable weight. Please credit/adjust Tk {total:.0f} in total. "
           "Scale and tape-measure photos are attached."]
    lines+=[f"- {f.parcel.consignment_id}: billed Tk {f.parcel.charged_taka:.0f}, "
            f"rate-card Tk {f.expected_taka:.0f}, difference Tk {f.overcharge_taka:.0f}" for f in rows]
    return "\n".join(lines)
