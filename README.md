<p align="center"><img src="assets/banner.svg" alt="Courier Weight Guard" width="100%"></p>

# Courier Weight Guard

**Catch courier weight overcharges — volumetric vs packed weight, slab by slab — before the dispute window closes.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/abusamet/courier-weight-guard/actions/workflows/ci.yml/badge.svg)](https://github.com/abusamet/courier-weight-guard/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-0.1.0-blue.svg)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

## Why This Exists

A 0.45 kg tee billed as 2 kg costs a little extra once — and a lot across a month of COD parcels, because the charge is deducted from the payout before the seller ever sees it. Weight disputes are won with evidence (scale and tape-measure photos) and lost by waiting: couriers only accept them inside a short window. Meanwhile the opposite leak is seller-side: a light product in an oversized box is billed on volumetric weight (`L x W x H / divisor`), and nobody notices which SKU keeps doing it.

Courier Weight Guard audits a parcels CSV against **your own negotiated rate card** — no courier rate is hard-coded — and separates the money into: disputable now (overcharged + evidence + in window), overcharged but no evidence, deadline already passed, volumetric traps to fix with a smaller box, and under-declared SKUs whose packed-weight data is wrong. Reports and a ready-to-send dispute draft come out in English or Bangla.

## Key Features

- **Chargeable-weight maths** — `max(packed, volumetric)`, seller-supplied divisor (default 5000), base weight/charge plus per-slab steps with exact slab-edge handling.
- **8 verdicts** — `OVERCHARGED_DISPUTABLE`, `OVERCHARGED_NO_EVIDENCE`, `OVERCHARGED_DEADLINE_PASSED`, `BILLED_WEIGHT_INFLATED`, `VOLUMETRIC_TRAP`, `UNDER_DECLARED`, `MISSING_DIMENSIONS`, `DUPLICATE_CONSIGNMENT`, plus `OK`. Billed weight is compared against the slab ceiling, so normal slab rounding is not flagged.
- **Money summary** — total overcharge, disputable taka with evidence, per-courier breakdown, repeat-SKU fix list.
- **Dispute draft** — EN/BN message listing every disputable consignment, billed vs rate-card taka, ready to send with photos.
- **Offline & private** — stdlib-only Python, no network, no API keys; your rates and consignments never leave the machine.
- **Automation-ready** — text / JSON / CSV output, `--strict` exit code for CI or a weekly cron audit.

## Architecture

<p align="center"><img src="assets/architecture.svg" alt="Architecture" width="100%"></p>

Flow: parcels CSV → volumetric + chargeable weight → rate-card expected charge → verdict per parcel → summary + EN/BN dispute draft.

## Quick Start

```bash
git clone https://github.com/abusamet/courier-weight-guard.git
cd courier-weight-guard
python3 -m courier_weight_guard audit examples/parcels.csv --today 2026-12-25
```

Output:

```text
Courier weight-charge audit
Parcels: 5  Total overcharge: Tk 190  Disputable (with evidence): Tk 100 (1)
[OVERCHARGED_DISPUTABLE] DEMO-001: charged Tk 220, rate-card expected Tk 120 (chargeable 0.45 kg). Dispute Tk 100 with scale/tape photos.
[OVERCHARGED_NO_EVIDENCE] DEMO-002: overcharged by Tk 60 but no evidence photo recorded — photograph packed parcels on a scale from now on.
[OK] DEMO-003: charge matches the rate card.
[OVERCHARGED_DEADLINE_PASSED] DEMO-004: overcharged by Tk 30, dispute deadline passed — audit weekly, not monthly.
[MISSING_DIMENSIONS] DEMO-005: no box dimensions recorded — volumetric weight cannot be checked.
```

Bangla report and machine-readable output:

```bash
python3 -m courier_weight_guard audit examples/parcels.csv --today 2026-12-25 --lang bn
python3 -m courier_weight_guard audit examples/parcels.csv --today 2026-12-25 --format json
python3 -m courier_weight_guard audit examples/parcels.csv --today 2026-12-25 --strict   # exit 1 if disputable/duplicate found
```

### Input CSV columns

`consignment_id, courier, zone, sku, declared_weight_kg, packed_weight_kg, length_cm, width_cm, height_cm, billed_weight_kg, charged_taka, base_weight_kg, base_charge_taka, slab_kg, extra_per_slab_taka, volumetric_divisor, evidence_photo, ship_date, dispute_deadline`

All rate fields are yours to fill from your own agreement — see `examples/parcels.csv` (fictional demo data). Run the tests with `python3 -m pytest tests -q` (20 tests).

## Agentic Prompts & Automation

- [`prompts/system_agent.md`](prompts/system_agent.md) — system prompt for an agent that runs the weekly weight audit, never invents a rate, and drafts disputes only from tool output.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) — weekly audit workflow: export, audit, dispute in-window, fix repeat SKUs, track credits.

## Honest Limitations

- It checks charges against the rate card **you** supply; if your divisor, slab or base charge is wrong, the verdicts are wrong. Confirm each courier's divisor and rounding rule.
- It cannot prove a dispute will be credited — that depends on the courier and your photo evidence.
- Zone, COD-fee and return-charge auditing are out of scope here; this tool is weight-charge only.

## Roadmap

- Per-zone rate-card file instead of per-row rate columns
- Smaller-box suggestion with target dimensions per SKU
- Credit-tracking column (disputed / credited / written off)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Please keep sample data fictional and never commit real consignment IDs, phone numbers or negotiated rates.

## License

MIT — Copyright (c) 2026 Abu Samet Ibna Haque. See [LICENSE](LICENSE).
