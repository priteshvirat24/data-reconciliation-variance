# Reconciliation SOP

1. Obtain immutable, dated extracts from System A and System B; record source, extraction timestamp, row count, and file checksum.
2. Confirm required fields, unique transaction identifiers, valid dates, currencies, and numeric amounts. Stop and resolve failed input controls.
3. Normalize only approved mappings (currency codes, account identifiers, and date formats). Retain original values in the audit copy.
4. Match on transaction ID. Classify unmatched records as missing in A or B. For matched records compare amount, currency, account mapping, and settlement date within approved tolerances.
5. Review `exceptions.csv`; add evidence and owner to each material break. Suggested variance commentary is a starting point and requires analyst review.
6. Maker signs the prepared reconciliation; checker independently reviews source totals, exceptions, and material commentary. Do not mark complete until checker approval is recorded.
7. Archive both raw inputs, outputs, control log, evidence, and approvals under the reporting date. Rerun with the same inputs to reproduce results.

Demo control log simulates maker-checker readiness; it does not represent real approval or replace an organization's policy.
