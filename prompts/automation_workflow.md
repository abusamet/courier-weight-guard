# Automation Workflow — Weekly Weight Audit

1. **Export** the week's consignments + courier statement into the parcels CSV (packed weight, box LxWxH, billed weight, charged taka, your rate-card fields, evidence-photo flag, dispute deadline).
2. **Audit**: `python3 -m courier_weight_guard audit parcels.csv --format json --strict`
3. **Dispute in-window**: send the EN/BN draft with scale/tape photos for every `OVERCHARGED_DISPUTABLE` line the same day.
4. **Fix seller-side leaks**: smaller box/mailer for repeat `VOLUMETRIC_TRAP` SKUs; correct packed-weight data for `UNDER_DECLARED`.
5. **Close the loop**: record disputed / credited / written-off per consignment; check credits land on the next payout.
6. **Cadence**: weekly. A monthly audit finds overcharges after the dispute window has closed.
