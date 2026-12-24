---
doc_id: GIR-2041-RevB
title: Geotechnical Investigation Report — Cypress Bend Distribution Center (Revision B)
project: HPG-2041
date: 2026-05-02
status: CURRENT (supersedes Revision A)
author: Halvorsen & Pike Geotechnical (fictional)
---

# Geotechnical Investigation Report — Revision B

## Revision summary
This revision supersedes Revision A dated 2026-03-14. Changes:
1. Groundwater depth revised from 15 ft to **8 ft** based on piezometer readings taken over 30 days
   after drilling (the time-of-drilling reading in Rev A had not stabilized).
2. Compression index of the CH layer replaced with laboratory oedometer results (see Section 5).
3. Preconsolidation pressure and recompression index added.

## 3. Groundwater
Design groundwater depth: **8 ft** below existing grade (piezometer PZ-2, stabilized reading,
April 2026). Use this value for effective stress calculations.

## 4. Subsurface profile (B-2, representative)
| Depth (ft) | Description | Unit weight (pcf) |
|---|---|---|
| 0–10 | Medium dense silty sand (SM) | 120 |
| 10–30 | Soft to firm fat clay (CH) | 112 |
| 30–40 | Dense sand (SP) | 125 |

Unit weights above are total unit weights and apply both above and below the water table.
Use a unit weight of water of 62.4 pcf.

## 5. Consolidation parameters (laboratory)
Oedometer test results for the CH layer are stored in the project laboratory database
(table `consolidation_tests`, sample **B2-ST4**, taken at mid-layer, 20 ft). That sample governs design.
The clay is lightly overconsolidated. The dense sand below 30 ft is free-draining,
so the clay layer drains at both top and bottom.

## 6. Settlement analysis approach
Estimate primary consolidation settlement of the CH layer as a single layer evaluated at mid-depth.
Compute the stress increase at mid-layer with the 2:1 (2V:1H) approximation using the mat
dimensions and net bearing pressure from the structural loads memo (SLM-2041-03).
For overconsolidated clay where the final stress exceeds the preconsolidation pressure, use the
two-part recompression + virgin compression expression.

## 7. Limitations
This report is for the fictional GenGeo demonstration project only.
