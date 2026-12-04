# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Synthetic genomics tables for the three genomics examples: cohorts, genes, pathways, association results and call-set quality. Everything is
generated from the seed (no real person, gene result or study); gene symbols are invented (HLX...), the figures are plausible only. For research
display: the Sutras end with the research-use note."""
from __future__ import annotations

import math
import random
from functools import lru_cache

from . import mockdata as md
from .config import CONFIG
from .views import Ctx, I, N, S, view

COHORTS = ["ONC-1", "ONC-2", "CARD-1"]
GX_DIMS = {"cohort"}
CHROMS = [str(i) for i in range(1, 23)] + ["X"]
CHROM_LEN = {c: 250 - i * 9 for i, c in enumerate(CHROMS)}        # megabases, shrinking: a plausible shape, not the real lengths
ROLES = ["oncogene", "tumour suppressor", "kinase", "transcription factor", "receptor", "unclassified"]


def _rng(*parts: object) -> random.Random:
    return random.Random(md.hash_text("|".join(str(p) for p in parts)) ^ CONFIG["seed"])


def _cohorts_selected(c: Ctx) -> list[str]:
    return [x for x in COHORTS if c.ok({"cohort": x})]


@lru_cache(maxsize=8)
def _genes(cohort: str) -> list[dict]:
    r = _rng("genes", cohort)
    size = {"ONC-1": 240, "ONC-2": 410, "CARD-1": 180}[cohort]
    out = []
    for i in range(40):
        altered = max(1, int(size * (0.14 * math.exp(-i / 9) + r.random() * 0.01)))
        out.append({"gene": f"HLX{r.choice('ABCKQRWXZ')}{r.randint(1, 99)}", "altered_samples": altered, "samples": size, "variants": altered + r.randint(2, 30),
                    "role": r.choice(ROLES), "flag": "study driver" if i < 6 else None, "cohort": cohort})
    seen, uniq = set(), []
    for g in out:
        if g["gene"] not in seen:
            seen.add(g["gene"]); uniq.append(g)
    return uniq


@view("gx_cohort", "Cohort headline figures", [("cohort", S), ("samples", N), ("variants", N), ("genes", N), ("median_burden", N), ("high_impact_share", N), ("as_of", S)], GX_DIMS,
      "One row: the selected cohort's headline numbers (synthetic).")
def gx_cohort(c: Ctx) -> list[dict]:
    pick = _cohorts_selected(c)[:1] or COHORTS[:1]
    k = pick[0]
    g = _genes(k)
    return [{"cohort": k, "samples": g[0]["samples"], "variants": sum(x["variants"] for x in g) * 37, "genes": len(g) * 41, "median_burden": 118 + len(k) * 9,
             "high_impact_share": round(0.031 + COHORTS.index(k) * 0.006, 4), "as_of": CONFIG["as_of"]}]


@view("gx_genes", "Genes by altered samples", [("gene", S), ("altered_samples", I), ("samples", I), ("variants", I), ("role", S), ("flag", S)], GX_DIMS,
      "Genes ranked by the samples that carry an alteration, for the selected cohort (synthetic).")
def gx_genes(c: Ctx) -> list[dict]:
    pick = (_cohorts_selected(c) or COHORTS[:1])[0]
    return [{k: v for k, v in g.items() if k != "cohort"} for g in _genes(pick)]


@view("gx_pathways", "Pathways by altered genes", [("pathway", S), ("genes", I), ("altered_genes", I), ("neg_log10_p", N), ("altered_samples", I)], GX_DIMS,
      "Pathways ranked by the share of their genes altered, with the supplied enrichment strength (synthetic).")
def gx_pathways(c: Ctx) -> list[dict]:
    k = (_cohorts_selected(c) or COHORTS[:1])[0]
    r = _rng("path", k)
    names = ["Cell cycle", "DNA repair", "Signal transduction", "Apoptosis", "Chromatin remodelling", "Immune response", "Metabolism", "Cell adhesion"]
    out = []
    for i, n in enumerate(names):
        genes = r.randint(30, 160)
        alt = max(1, int(genes * (0.45 - i * 0.04 + r.random() * 0.05)))
        out.append({"pathway": n, "genes": genes, "altered_genes": alt, "neg_log10_p": round(12 - i * 1.3 + r.random(), 2), "altered_samples": int(_genes(k)[0]["samples"] * (0.6 - i * 0.05))})
    return out


@lru_cache(maxsize=8)
def _assoc(cohort: str) -> list[dict]:
    r = _rng("assoc", cohort)
    rows, offset = [], 0
    peaks = {"3": 7, "11": 8.4, "17": 5.6}
    for ch in CHROMS:
        n = 120
        for j in range(n):
            pos = r.randint(1, CHROM_LEN[ch] * 1_000_000)
            nl = -math.log10(max(1e-12, r.random() ** 1.1)) * 0.9
            if ch in peaks and j < 6:
                nl = peaks[ch] - j * 0.7 + r.random() * 0.3
            p = 10 ** (-nl)
            rows.append({"chrom": ch, "x": offset + pos, "pos": pos, "neg_log10_p": round(nl, 3), "p": float(f"{p:.3g}"), "variant_id": f"HX-{ch}-{pos}",
                         "gene": f"HLX{r.choice('ABCKQRWXZ')}{r.randint(1, 99)}", "trait": "Response", "beta": round(r.gauss(0.2, 0.4), 3), "se": round(0.05 + r.random() * 0.1, 3),
                         "odds_ratio": round(math.exp(r.gauss(0.2, 0.4)), 2), "r2_lead": round(r.random(), 2), "cohort": cohort})
        offset += CHROM_LEN[ch] * 1_000_000
    return rows


ASSOC = [("chrom", S), ("x", N), ("neg_log10_p", N), ("variant_id", S), ("gene", S), ("p", N), ("trait", S), ("beta", N), ("se", N), ("odds_ratio", N), ("pos", N), ("r2_lead", N)]


@view("gx_assoc", "Association results", ASSOC, GX_DIMS, "One row per tested variant: position, strength, p-value, effect (synthetic).")
def gx_assoc(c: Ctx) -> list[dict]:
    k = (_cohorts_selected(c) or COHORTS[:1])[0]
    return [{x: v for x, v in row.items() if x != "cohort"} for row in _assoc(k)]


@view("gx_qc_metrics", "Call-set quality metrics", [("metric", S), ("value", N), ("low", N), ("high", N), ("unit", S)], GX_DIMS, "Call-set quality figures with their expected range (synthetic).")
def gx_qc_metrics(c: Ctx) -> list[dict]:
    k = (_cohorts_selected(c) or COHORTS[:1])[0]
    r = _rng("qc", k)
    return [{"metric": "Call rate", "value": round(0.975 + r.random() * 0.02, 4), "low": 0.95, "high": 1.0, "unit": "ratio"},
            {"metric": "Ti/Tv", "value": round(2.0 + r.random() * 0.15, 3), "low": 2.0, "high": 2.2, "unit": "ratio"},
            {"metric": "Mean depth", "value": round(34 + r.random() * 12, 1), "low": 30, "high": 60, "unit": "x"},
            {"metric": "Pass rate", "value": round(0.93 + r.random() * 0.05, 4), "low": 0.9, "high": 1.0, "unit": "ratio"}]


@view("gx_coverage", "Coverage per gene", [("region", S), ("mean_depth", N), ("covered_share", N), ("length", I)], GX_DIMS, "Mean depth and the share of bases at 20x per gene (synthetic).")
def gx_coverage(c: Ctx) -> list[dict]:
    k = (_cohorts_selected(c) or COHORTS[:1])[0]
    r = _rng("cov", k)
    return [{"region": g["gene"], "mean_depth": round(28 + r.random() * 30, 1), "covered_share": round(0.88 + r.random() * 0.12, 4), "length": r.randint(900, 90000)} for g in _genes(k)[:30]]


@view("gx_depth", "Read depth per call", [("value", N)], GX_DIMS, "One row per call: its read depth (synthetic).")
def gx_depth(c: Ctx) -> list[dict]:
    k = (_cohorts_selected(c) or COHORTS[:1])[0]
    r = _rng("depth", k)
    return [{"value": max(2, round(r.gauss(40, 11), 1))} for _ in range(2000)]
