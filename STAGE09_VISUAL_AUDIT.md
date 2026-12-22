# VAIDH — Stage 09 Visual Audit (Before Redesign)

**Date:** 2026-12-21  
**Purpose:** Honest critical review of the previous dark-and-gold procedural particle UI prior to executing the complete architectural, photographic redesign.

## Issues Identified in the Previous Implementation
1. **Inaccurate Ashoka Lion Capital Representation:** The previous `sculptureBuffers.ts` built a procedural 18,000-point approximation of the four lions, abacus, and lotus. Even with careful math, particle approximations cannot capture the authentic sculptural accuracy, proportions, and dignity of the Sarnath Lion Capital of Ashoka.
2. **Repetitive Black-and-Gold Aesthetic:** Nearly every landing and workspace surface used `#07080b` obsidian backgrounds paired with `#c8a45d` gold text/borders, creating visual fatigue and resembling a speculative crypto/demo template rather than a serious international legal-research institution.
3. **Lack of Authentic Photography & Material Realism:** No real photographs of the Supreme Court of India, Sarnath Lion Capital, Lady Justice sculpture, Constitution manuscript, or legal libraries were used; no accurate India map existed.
4. **Workspace Density & Missing Dedicated Views:** Several distinct workflows (Evidence Answers, Document Comparison vs Claim Verification) were compressed into combined tabs, and the landing page did not preview real working components or establish an ivory/navy/teal/terracotta editorial rhythm.
5. **Contrast & Typographic Hierarchy:** Dark monospace metadata on dark navy panels had lower daytime readability than warm-ivory/white editorial research interfaces with ink-navy headings.

## Redesign Mandate & Preserved Invariants
- **Replace completely:** Color palette, typography balance, hero composition, heritage/court/justice imagery (using authentic, attributed Wikimedia Commons photography stored locally), accurate SVG India map, button system, and all 9 workspace views.
- **Preserve strictly:** FastAPI backend (`vaidh/api/server.py`), Stage 01–08 modules, `AccessGuard`, SQLite `artifacts/vaidh.db`, `workspace_vaidh.db` sandboxing, Stage 03–07 frozen datasets/checkpoints/metrics, `T5-03` `ScopedQueryCache`, handwritten answer reference, demo script, and technical report core facts.
