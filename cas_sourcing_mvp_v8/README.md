# CAS Sourcing & Procurement Intelligence MVP v8

This build preserves the prior baseline and adds a **price-first supplier strategy**.

## What changed in v8

- Adds a broader public-pricing supplier registry.
- Prioritizes suppliers that commonly expose public **Size / Price / Stock** tables.
- Demotes Fisher/Sigma/VWR-style login-gated distributors to account-price/RFQ evidence.
- Adds public text-table parsing for product pages that render rows like `5mg $20.00 In stock`.
- Keeps grouped supplier summary plus product-level evidence exports.

## Price-first suppliers now seeded

- MedChemExpress
- TargetMol
- SelleckChem
- Cayman Chemical
- Adooq
- ApexBio
- GLP Bio
- AbMole
- ChemFaces
- BioCrick
- CSNpharm
- InvivoChem

## Marketplace / mixed public-price sources

- MolPort
- eMolecules
- Ambeed

## Login-gated / RFQ-heavy but still useful

- Fisher Scientific
- Thermo Fisher / Alfa Aesar
- Sigma-Aldrich / MilliporeSigma
- VWR / Avantor

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

Use `64-17-5` as a harsh control case: it is common, but Fisher/Sigma may still be login-gated. Then test a price-friendly bioactive CAS such as `151-21-3`, `4342-03-4`, or `487-41-2` to validate public price table extraction.
