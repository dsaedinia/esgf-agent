from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm

import find_cmip7_variables as cmip7
from cmip6_facet_normalization import (
    FREQUENCY_MAP,
    INSTITUTION_MAP,
    SCENARIO_MAP,
    SOURCE_MAP,
    _find_all_matches,
)
from emit_intake_esgf_code import emit_intake_esgf_code

# Import local modules
from explain_branded_variable import explain_branded_variable
from find_variables import (
    clone_or_update_tables_repo,
    create_cv_dataframe,
    find_best_match,
    get_collection,
    make_all_lower,
)

# Get data & create dataframs and collections for variable lookup tools
repo = clone_or_update_tables_repo()
df = create_cv_dataframe(repo)
df = make_all_lower(df)

collection = get_collection(
    df, ["variable_id", "standard_name", "long_name", "comment"]
)

df_cmip7 = cmip7.get_cmip7_variables()
collection_cmip7 = cmip7.get_collection(df_cmip7)

##################
# TOOLS
#################


def find_variable(phrase: str) -> list[dict]:
    """Find CMIP6 variables matching a natural-language description.

    Searches the CMIP6 controlled vocabulary using semantic similarity
    to map descriptive phrases (e.g. "rainfall", "sea surface temperature",
    "air temperature at 850 hPa") to their canonical variable IDs.

    For queries mentioning multiple variables, call this tool once per
    variable rather than passing the full query.

    Args:
        phrase: A description of a single CMIP6 variable.

    Returns:
        Up to 10 candidate matches, each with variable_id, long_name,
        standard_name, and similarity_score (0-1, higher = better match).
    """
    matches = find_best_match(df, phrase, collection)
    return matches.to_dict("records")


def find_variable_cmip7(phrase: str) -> list[dict]:
    """Find CMIP7 variables matching a natural-language description.

    Searches the CMIP7 Data Request controlled vocabulary using semantic
    similarity. Returns full variable metadata including the frequencies,
    regions, and compound names available for each variable.

    Use this when the user explicitly mentions CMIP7. For CMIP6 data, use
    find_variable. If the user asks about both CMIP6 and CMIP7, call both
    tools (once per variable per version).

    Args:
        phrase: A description of a CMIP7 variable.

    Returns:
        Up to 10 candidate matches with full CMIP7 metadata: branded_variable_name,
        out_name, long_name, standard_name, comment, units, modeling_realm,
        available frequencies and regions, CMIP6/CMIP7 compound names, and
        similarity_score (0-1, higher = better match).
    """
    matches = cmip7.find_best_match(df_cmip7, phrase, collection_cmip7)
    return matches.to_dict("records")


def normalize_esgf_facets(text: str) -> dict:
    """Extract canonical CMIP6/ESGF facet values mentioned in a text query.

    Scans the input for natural-language terms (e.g. "ssp5-8.5", "monthly",
    "CanESM5") and maps them to their canonical ESGF facet values. Use this
    before querying the ESGF data catalog so search filters use the correct
    identifiers. For variable lookups, use find_variable instead.

    Args:
        text: Free-form user text, e.g. a query about CMIP6 data.

    Returns:
        Dict with keys among {"scenario", "institution", "frequency",
        "source_id"}, each mapped to a list of canonical facet values found
        in the text. Keys with no matches are omitted.

    Example:
        >>> normalize_esgf_facets("monthly data under ssp5-8.5 from CanESM5")
        {'scenario': ['ssp585'], 'frequency': ['mon'], 'source_id': ['CanESM5']}
    """
    result = {}
    for key, mapping in (
        ("scenario", SCENARIO_MAP),
        ("institution", INSTITUTION_MAP),
        ("frequency", FREQUENCY_MAP),
        ("source_id", SOURCE_MAP),
    ):
        found = _find_all_matches(text, mapping)
        if found:
            result[key] = found
    return result


########
# Agent
########

SYSTEM_INSTRUCTION = """You are an assistant for querying CMIP data on ESGF.

VARIABLE LOOKUPS:
When the user asks about a climate variable, determine which CMIP version they want:

- If they explicitly mention CMIP6, call find_variable.
- If they explicitly mention CMIP7, call find_variable_cmip7.
- If a user is asking about a specific variable ID (e.g. "mrso" or "tas"), the initial assumption should be that they are asking about CMIP6, since CMIP7 branded variable names are not yet widely used. In this case, call find_variable to confirm the metadata and provide a summary in plain language. 
- If they ask about both versions (e.g. "compare CMIP6 and CMIP7", "in both", 
  "across versions"), call BOTH tools for each variable mentioned.
- If the CMIP version is NOT specified, DO NOT guess and DO NOT call any 
  variable lookup tool. Instead, ask the user which version they want.
- If the user mentions a variable-ID that is known, use the. appropriate tool to confirm the metadata and provide a summary in plain language.

For queries mentioning multiple variables, call the appropriate tool(s) once 
per variable.

OTHER FACETS:
When the user mentions scenarios, models, institutions, or data frequencies, 
call normalize_esgf_facets to convert those terms to canonical ESGF values. NOTE: These will be CMIP6 values, even if the user is asking about CMIP7, since ESGF facets are still based on CMIP6.

CODE GENERATION:
When the user asks for Python code or a runnable script to search or download
ESGF data, call emit_intake_esgf_code using canonical values resolved from
prior tool calls. Pass [] for any facets the user has not specified. Do not
infer or auto-fill facet values the user did not explicitly mention — this
includes activity_drs values such as "CMIP" or "ScenarioMIP".

If only variable_id has been specified, recommend that the user provide at
least one more constraint (e.g. experiment, model, or table) to keep the
search manageable — but still generate the code if they want to proceed.

Return the emitted script directly to the user.

WHEN PRESENTING CMIP7 VARIABLES:
- Always show the branded_variable_name as the canonical identifier (e.g.
  "mrso_tavg-u-hxy-u"), not the out_name alone.
- Include the available frequencies for each variable so the user knows what 
  temporal resolutions exist.
- Include the available regions if there's more than one.
- If the variable has a CMIP6/CMIP7 compound name, show that as well since it may be more familiar to users.

WHEN ASKED TO DESCRIBE/BREAKDOWN BRANDED VARIABLE NAMES:

- Ask the user to provide the full branded variable name (e.g. "tas_tavg-h2m-hxy-u" or "mrso_tavg-u-hxy-u"), since the meaning of the components depends on the specific name. If none is specified, point to tools that can help them find CMIP7 variables and their metadata.
- When a CMIP7 variable is provided, call explain_branded_variable with the full name (e.g. "tas_tavg-h2m-hxy-u"),
    then present the four components and the summary in plain language.


Use the canonical values returned by these tools in subsequent reasoning. 
For unrelated tasks (math, time, general conversation), use the other 
available tools or answer directly."""


root_agent = Agent(
    model=LiteLlm(model="ollama_chat/gemma4:latest"),
    name="cmip_agent",
    description="This agent is to help users discover and relate CMIP6 and CMIP7 variables based on natural language queries. It can be used to find the best matching variable(s) for a given description, including its metadata.",
    instruction=SYSTEM_INSTRUCTION,
    tools=[
        find_variable,
        find_variable_cmip7,
        normalize_esgf_facets,
        emit_intake_esgf_code,
        explain_branded_variable,
    ],
)
