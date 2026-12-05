# Phase 4: Temporal Legislation & Amendment Engine - Context

**Gathered:** 2026-12-05  
**Status:** Ready for execution  

<domain>
## Phase Boundary

Phase 4 implements point-in-time statutory versioning trees, legislative milestone tracking (assent, gazette publication, section-level enforcement), discrete amendment operations (insertions, substitutions, omissions, repeals, saving clauses) linked to Amending Acts, and deterministic point-in-time statutory text reconstruction.

Requirements covered:
- **TEMP-01**: Point-in-time version trees with explicit validity ranges (`valid_from`, `valid_to`).
- **TEMP-02**: Legislative milestone tracking (presidential/gubernatorial assent date, official gazette publication date, enforcement notification dates).
- **TEMP-03**: Discrete amendment transactions (insertions, substitutions, omissions, repeals, saving clauses) linked to Amending Acts.
- **TEMP-04**: Point-in-time statutory resolution reconstructing the exact text of any section as it stood on any arbitrary historical date.

</domain>

<decisions>
## Implementation Decisions

- **D4-01 (Effective Date Precedence)**: `enforcement_date` governs `valid_from` by default (falling back to `gazette_date`, then `assent_date`), while storing all three dates explicitly in `LegislativeEvent`.
- **D4-02 (Amendment Operations & Saving Clauses)**: Model `INSERTION`, `SUBSTITUTION`, `OMISSION`, `REPEAL`, and `SAVING_CLAUSE` linked to `amending_act_urn` / `amending_act_ref`, with `is_retrospective` and `saving_clause_text` preserved.
- **D4-03 (SQLite Persistence)**: Persist `legislative_events`, `statutory_versions`, and `amendment_operations` in SQLite (`dharanex.db`) via typed repositories, keeping Phase 4 100% offline.

</decisions>
