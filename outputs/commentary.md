# Trade-to-Ledger Reconciliation - variance commentary

50,025 transaction IDs compared; **49,725 (99.4%) matched**, including 300 within the $1.00 tolerance (gross $4.55). **300 open breaks.** System A exceeds System B by **$118,201.88**, explained as follows:

- **+180,997.98 net (gross 180,997.98): 40 trades not posted to the ledger**. Owner: Ops - Settlements; largest item T115541 (+32,040.82).
- **-59,402.35 net (gross 59,402.35): 25 ledger entries with no trade**. Owner: Finance - GL team; largest item J900023 (-4,825.57).
- **-3,393.76 net (gross 12,531.66): 35 amount breaks**. Owner: Product Control; largest item T145875 (-1,752.24).
- **120 timing breaks, $0 net**: booked on a different day/period. Owner: Ops - Trade Support.
- **80 mapping breaks, $0 net**: static data / account code mismatch. Owner: Reference Data.

Net differences hide offsetting items, so counts, net and gross are all reported. All breaks are logged in the resolution register with an owner; closure requires evidence and an independent checker.
