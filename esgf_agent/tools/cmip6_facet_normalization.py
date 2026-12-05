import json
from pathlib import Path

from .find_variables import clone_or_update_tables_repo

"""ESGF facet normalization for CMIP6 queries.

Matches natural-language terms in user text against canonical ESGF facet
values (variable, scenario, institution, frequency, source_id).
"""

# --- Canonical ESGF facet mappings ---

SCENARIO_MAP = {
    "ssp126": [
        "ssp1-2.6",
        "ssp126",
        "1.26 scenario",
        "low forcing scenario",
        "low emissions scenario",
    ],
    "ssp245": ["ssp2-4.5", "ssp245", "2.45 scenario", "medium forcing scenario"],
    "ssp370": ["ssp3-7.0", "ssp370", "3.70 scenario", "high forcing scenario"],
    "ssp585": [
        "ssp5-8.5",
        "ssp585",
        "5.85 scenario",
        "very high forcing scenario",
        "high emissions scenario",
    ],
    "dcppA-hindcast": [
        "dcppA-hindcast",
        "hindcast with historical forcing",
        "decadal hindcast",
    ],
    "pdSST-futArcSIC": [
        "pdSST-futArcSIC",
        "future arctic sea ice conditions with present-day sst",
        "Atmosphere time slice with present day SST and future Arctic SIC",
        "future sea ice loss with present-day conditions",
    ],
    "historical": [
        "historical",
        "historical forcing",
        "historical climate data",
    ],
    "piControl": [
        "pre-industrial control",
        "pre industrial control",
        "preindustrial control",
        "pre industrial scenario",
    ],
}

INSTITUTION_MAP = {
    "MPI-M": ["max planck institute", "mpi-m"],
    "NCAR": ["national center for atmospheric research", "ncar"],
    "IPSL": ["institut pierre-simon laplace", "ipsl", "ipsl-cm"],
    "UCI": ["university of california, irvine", "uc irvine", "uci"],
}

FREQUENCY_MAP = {
    "1hr": ["1hr", "1 hour", "1-hour", "hourly", "hour", "one hour"],
    "1hrCM": [
        "1hrCM",
        "1 hour means",
        "monthly-mean diurnal cycle resolving each day into 1-hour means",
        "hourly means over month",
    ],
    "1hrPt": [
        "1hrPt",
        "1 hour point",
        "1-hourly point",
        "hourly point",
        "one hour point",
    ],
    "3hr": ["3hr", "3 hour", "3-hour", "3 hourly", "3 hour mean", "three hour"],
    "3hrPt": [
        "3hrPt",
        "3 hour point",
        "3-hourly point",
        "3 hourly point",
        "three hour point",
    ],
    "6hr": ["6hr", "6 hour", "6-hour", "6 hourly", "6 hour mean", "six hour"],
    "6hrPt": [
        "6hrPt",
        "6 hour point",
        "6-hourly point",
        "6 hourly point",
        "six hour point",
    ],
    "day": ["day", "daily", "day mean", "per day"],
    "dec": ["dec", "decadal", "decadal mean"],
    "fx": ["fx", "fixed", "time invariant", "fixed time"],
    "mon": ["mon", "monthly", "month", "monthly mean"],
    "monPt": ["monPt", "month point", "monthly point"],
    "monC": ["monC", "monthly climatology", "month climatology"],
    "yr": ["yr", "yearly", "annual", "year", "annual mean"],
    "yrPt": ["yrPt", "year point", "yearly point"],
    "subhrPt": ["subhrPt", "sub-hourly point", "sub hourly point"],
}

SOURCE_MAP = {
    "CanESM5": [
        "CanESM5",
        "canadian earth system model version 5",
        "canesm5",
        "can esm5",
    ],
    "CESM2": ["CESM2", "community earth system model version 2", "cesm2", "cesm 2"],
    "MIROC6": [
        "MIROC6",
        "model for interdisciplinary research on climate version 6",
        "miroc6",
        "miroc 6",
    ],
    "IPSL-CM6A-LR": [
        "IPSL-CM6A-LR",
        "institut pierre-simon laplace climate model 6a low resolution",
        "ipsl-cm6a-lr",
        "ipsl cm6a lr",
    ],
}

# loader
# Official CMIP6 IDs that are also CMIP6 variable names; matching them would
# cause false positives (e.g. institution "UA" vs eastward wind "ua").
AMBIGUOUS_IDS = {"UA"}


def _load_cv_ids() -> dict[str, list[str]]:
    """Official CMIP6 IDs for each facet, from CMIP6_CV.json in the CMOR tables repo."""
    repo = clone_or_update_tables_repo()
    cv_path = Path(repo.working_dir) / "Tables" / "CMIP6_CV.json"
    cv = json.loads(cv_path.read_text())["CV"]
    return {
        "scenario": list(cv["experiment_id"]),
        "source_id": list(cv["source_id"]),
        "institution": list(cv["institution_id"]),
        "frequency": list(cv["frequency"]),
    }


def _with_official_ids(curated: dict, ids: list[str]) -> dict:
    """Curated synonyms plus every official ID as an alias for itself."""
    merged = {key: list(aliases) for key, aliases in curated.items()}
    for id_ in ids:
        if id_ not in AMBIGUOUS_IDS:
            merged.setdefault(id_, []).append(id_)
    return merged


_CV_IDS = _load_cv_ids()
FACET_MAPS = {
    "scenario": _with_official_ids(SCENARIO_MAP, _CV_IDS["scenario"]),
    "institution": _with_official_ids(INSTITUTION_MAP, _CV_IDS["institution"]),
    "frequency": _with_official_ids(FREQUENCY_MAP, _CV_IDS["frequency"]),
    "source_id": _with_official_ids(SOURCE_MAP, _CV_IDS["source_id"]),
}


def _find_all_matches(text: str, mapping: dict) -> list[str]:
    """Find canonical facet values whose aliases appear in text.

    Prefers longer matches on overlap; skips matches already contained
    in another selected match.
    """
    text_lower = text.lower()
    candidates = []

    for match, aliases in mapping.items():
        for alias in aliases:
            alias_lower = alias.lower().strip()
            start = text_lower.find(alias_lower)

            while start != -1:
                end = start + len(alias_lower)

                if alias_lower.isalnum():
                    before_ok = start == 0 or not text_lower[start - 1].isalnum()
                    after_ok = end == len(text_lower) or not text_lower[end].isalnum()
                    if not (before_ok and after_ok):
                        start = text_lower.find(alias_lower, start + 1)
                        continue

                candidates.append(
                    {
                        "match": match,
                        "start": start,
                        "end": end,
                        "length": len(alias_lower),
                    }
                )
                start = text_lower.find(alias_lower, start + 1)

    candidates.sort(key=lambda item: (-item["length"], item["start"]))

    selected = {}
    used_ranges = []
    for candidate in candidates:
        if candidate["match"] in selected:
            continue

        overlaps = any(
            not (candidate["end"] <= used_start or candidate["start"] >= used_end)
            for used_start, used_end in used_ranges
        )
        if overlaps:
            continue

        selected[candidate["match"]] = candidate
        used_ranges.append((candidate["start"], candidate["end"]))

    ordered = sorted(selected.values(), key=lambda item: item["start"])
    filtered = []
    for candidate in ordered:
        contained = any(
            candidate is not other
            and candidate["start"] >= other["start"]
            and candidate["end"] <= other["end"]
            for other in ordered
        )
        if not contained:
            filtered.append(candidate)

    return [item["match"] for item in filtered]


def normalize_esgf_facets(text: str) -> dict:
    """Extract canonical CMIP6/ESGF facet values mentioned in a text query.

    Scans the input for natural-language terms (e.g. "ssp5-8.5", "monthly",
    "CanESM5") and maps them to their canonical ESGF facet values. Use this
    before querying the ESGF data catalog so search filters use the correct
    identifiers. For variable lookups, use find_variable instead.

    Args:
        text: Free-form user text, e.g. a query about CMIP6 data.

    Returns:
        Dict with keys among {"scenario" (any CMIP6 experiment_id), "institution",
        "frequency", "source_id"}, ... each mapped to a list of canonical facet values found
        in the text. Keys with no matches are omitted.

    Example:
        >>> normalize_esgf_facets("monthly data under ssp5-8.5 from CanESM5")
        {'scenario': ['ssp585'], 'frequency': ['mon'], 'source_id': ['CanESM5']}
    """
    result = {}
    for key, mapping in FACET_MAPS.items():
        found = _find_all_matches(text, mapping)
        if found:
            result[key] = found
    return result
