---
doc_id: REF-CONSOL
title: Internal reference — 1D consolidation settlement and time rate
author: Halvorsen & Pike Geotechnical standards group (fictional)
---

# 1D consolidation: firm reference sheet

**Normally consolidated (σ'0 ≈ σ'p):**
Sc = Cc · H / (1 + e0) · log10(σ'f / σ'0)

**Overconsolidated, σ'f ≤ σ'p:**
Sc = Cr · H / (1 + e0) · log10(σ'f / σ'0)

**Overconsolidated, σ'f > σ'p:**
Sc = Cr · H / (1 + e0) · log10(σ'p / σ'0) + Cc · H / (1 + e0) · log10(σ'f / σ'p)

where σ'f = σ'0 + Δσ.

**2:1 stress distribution (rectangular loaded area B × L, depth z below base):**
Δσ = q · B · L / ((B + z)(L + z))

**Time rate (Terzaghi):** t = Tv · Hdr² / cv
Hdr = H/2 for double drainage, H for single drainage.
Tv for U = 50%: 0.197; U = 90%: 0.848.
