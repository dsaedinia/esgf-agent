def emit_intake_esgf_code(
    variables: list[str] = [],
    experiments: list[str] = [],
    sources: list[str] = [],
    institutions: list[str] = [],
    members: list[str] = [],
    frequencies: list[str] = [],
    tables: list[str] = [],
    mip: list[str] = [],
    activities: list[str] = [],
    grids: list[str] = [],
    download: bool = False,
) -> str:
    """Emit a runnable intake-esgf script that searches and downloads CMIP6 datasets.

    CMIP6 only: CMIP7 code generation has not yet been tested on this agent yet and cannot gurantee support. Use this AFTER resolving
    natural-language terms with find_variable and normalize_esgf_facets. Only
    pass facets the user explicitly mentioned; empty lists are dropped.

    Args:
        variables:    variable_id values, e.g. ["tas", "pr"].
        experiments:  experiment_id values, e.g. ["historical", "ssp585"].
        sources:      source_id (model) values, e.g. ["CESM2", "CanESM5"].
        institutions: institution_id values, e.g. ["NCAR"].
        members:      member_id (ensemble) values, e.g. ["r1i1p1f1"].
        frequencies:  frequency values, e.g. ["mon", "day"]. Use this for time
                      resolution ("monthly", "daily").
        tables:       table_id values, e.g. ["Omon"]. Only if the user names a table.
        mip:          mip_era values, e.g. ["CMIP6"].
        activities:   activity_drs values, e.g. ["CMIP", "ScenarioMIP"].
        grids:        grid_label values, e.g. ["gn", "gr"].
        download:     True only if the user wants the data downloaded/loaded;
                      False for search-only (lists matching datasets).

    Returns:
        A Python script string the user can run as-is.
    """
    facets = [
        ("variables", "variable_id", variables),
        ("experiments", "experiment_id", experiments),
        ("sources", "source_id", sources),
        ("institutions", "institution_id", institutions),
        ("members", "member_id", members),
        ("frequencies", "frequency", frequencies),
        ("tables", "table_id", tables),
        ("mip", "mip_era", mip),
        ("activities", "activity_drs", activities),
        ("grids", "grid_label", grids),
    ]
    active = [(local, kwarg, val) for local, kwarg, val in facets if val]

    assignments = "\n".join(f"{local} = {val!r}" for local, _, val in active)
    search_lines = "\n    ".join(f"{kwarg}={local}," for local, kwarg, _ in active)
    dedupe = (
        ""
        if members
        else "# Keep one ensemble member per model\nsearch_results.remove_ensembles()\n"
    )
    download_lines = (
        "\n# Download to ${HOME}/.esgf (if not already present) and load as a dict of xarray Datasets\n"
        "dsd = search_results.to_dataset_dict()\n"
        if download
        else ""
    )

    return f"""from intake_esgf import ESGFCatalog

cat = ESGFCatalog()

{assignments}

search_results = cat.search(
    project="CMIP6",
    {search_lines}
)
{dedupe}
print(search_results.df)
{download_lines}"""
