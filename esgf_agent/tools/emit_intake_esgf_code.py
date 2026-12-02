def emit_intake_esgf_code(
    variables: list[str] = [],
    experiments: list[str] = [],
    sources: list[str] = [],
    members: list[str] = [],
    tables: list[str] = [],
    mip: list[str] = [],
    activities: list[str] = [],
    grids: list[str] = [],
) -> str:
    """Emit a runnable intake-esgf script that searches and downloads datasets.

    Use this AFTER resolving natural-language terms to canonical CMIP values
    via find_variable / find_variable_cmip7 / normalize_esgf_facets. Only
    pass facets the user explicitly mentioned; omit all others. Empty-list
    facets are silently dropped from the emitted search() call.

    Args:
        variables:   variable_id values, e.g. ["tas", "pr"].
        experiments: experiment_id values, e.g. ["historical", "ssp585"].
        sources:     source_id (model) values, e.g. ["CESM2", "TaiESM1"].
        members:     member_id (ensemble) values, e.g. ["r1i1p1f1"].
        tables:      table_id values, e.g. ["Amon", "day"].
        mip:         mip_era values, e.g. ["CMIP6"].
        activities:  activity_drs values, e.g. ["CMIP", "ScenarioMIP"].
        grids:       grid_label values, e.g. ["gn", "gr"].

    Returns:
        A Python script string the user can run as-is.
    """
    # local_name -> (kwarg_name, value)
    facets = [
        ("variables", "variable_id", variables),
        ("experiments", "experiment_id", experiments),
        ("sources", "source_id", sources),
        ("members", "member_id", members),
        ("tables", "table_id", tables),
        ("mip", "mip_era", mip),
        ("activities", "activity_drs", activities),
        ("grids", "grid_label", grids),
    ]
    active = [(local, kwarg, val) for local, kwarg, val in facets if val]

    assignments = "\n".join(f"{local} = {val!r}" for local, _, val in active)
    search_lines = "\n    ".join(f"{kwarg}={local}," for local, kwarg, _ in active)

    return f"""from intake_esgf import ESGFCatalog
import pandas as pd

cat = ESGFCatalog()

{assignments}

search_results = cat.search(
    {search_lines}
)
# Removes ensemble members from the results list, keeping first entries 
search_results.remove_ensembles()

# Print the search results
print(search_results.df)

# Download dataset to ${{HOME}}/.esgf if not already present, and load into xarray.Dataset dictionary
dsd = search_results.to_dataset_dict()
"""
