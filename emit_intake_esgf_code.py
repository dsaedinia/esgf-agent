def emit_intake_esgf_code(
    variables: list[str],
    experiments: list[str],
    sources: list[str],
    members: list[str],
    tables: list[str],
    mip: list[str],
    activities: list[str],
    grids: list[str],
    frequencies: list[str],
) -> str:
    """Emit a runnable intake-esgf script that searches and downloads datasets.

    Use this AFTER resolving natural-language terms to canonical CMIP values
    via find_variable / find_variable_cmip7 / normalize_esgf_facets.

    Pass an empty list `[]` for any facet the user did not constrain — the
    search will still run, just with a broader result set. More specific
    searches are preferred when the user has supplied the information.

    Args:
        variables:   variable_id values, e.g. ["tas", "pr"]. NOTE: STRICTLY CMIP6 variable IDs=
        experiments/scenarios: experiment_id values, e.g. ["historical", "ssp585"] or ["ssp245"].
        sources/models:     source_id (model) values, e.g. ["CESM2", "CanESM5"] or ["E3SM"].
        members:     member_id (ensemble) values, e.g. ["r1i1p1f1"].
        tables:      table_id values, e.g. ["Amon", "day"].
        mip:         mip_era values, e.g. ["CMIP6"].
        activities:  activity_drs values, e.g. ["CMIP", "ScenarioMIP"].
        grids:       grid_label values, e.g. ["gn", "gr"].
        frequencies:    frequency values, e.g. ["mon", "day"].

    Returns:
        A Python script string the user can run as-is.
    """

    facet_map = {
        "variable_id": variables,
        "experiment_id": experiments,
        "source_id": sources,
        "member_id": members,
        "table_id": tables,
        "mip_era": mip,
        "activity_drs": activities,
        "grid_label": grids,
        "frequency": frequencies,
    }

    # Only keep non-empty facets
    active_facets = {key: value for key, value in facet_map.items() if value}

    facet_lines = "\n".join(
        f"    {key}={value!r}," for key, value in active_facets.items()
    )

    return f"""from intake_esgf import ESGFCatalog

# Instantiate the catalog
cat = ESGFCatalog()

search_results = cat.search(
{facet_lines}
)

# Only keep the the first entry for each model group
search_results.remove_ensembles()

print(search_results.df)

# Download into a dictionary of xarray datasets
dsd = search_results.to_dataset_dict()
"""
