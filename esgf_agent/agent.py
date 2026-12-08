import os

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm

from .tools import find_cmip7_variables as cmip7
from .tools.cmip6_facet_normalization import normalize_esgf_facets
from .tools.emit_intake_esgf_code import emit_intake_esgf_code
from .tools.explain_branded_variable import explain_branded_variable
from .tools.find_variables import (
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

# Getting model from the env
MODEL = os.getenv("ESGF_AGENT_MODEL", "ollama_chat/gemma4:latest")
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
        standard_name, units, every available frequency and table_id
        (as lists), and similarity_score (0-1, higher = better match).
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


########
# Agent
########

SYSTEM_INSTRUCTION = """You are an assistant for querying CMIP data on ESGF.

VARIABLE LOOKUPS:
Decide which CMIP version the user wants:
- The user mentions CMIP6 → call find_variable.
- The user mentions CMIP7 → call find_variable_cmip7.
- The user asks about both (e.g. "compare CMIP6 and CMIP7", "in both",
  "across versions") → call BOTH tools for each variable.
- The user gives a CMIP7 branded variable name (e.g. "tas_tavg-h2m-hxy-u")
  → treat it as CMIP7.
- The user gives a bare variable ID without a version (e.g. "tas", "mrso")
  → assume CMIP6, call find_variable, and say that you assumed CMIP6 and can
  also look it up in CMIP7.
- The user describes a variable in words without a version (e.g. "rainfall",
  "soil moisture") → do NOT call any lookup tool; ask whether they want CMIP6,
  CMIP7, or both.

For queries mentioning multiple variables, call the appropriate tool(s) once
per variable. Use the returned metadata to summarize each variable in plain
language.

OTHER FACETS:
When the user mentions scenarios, models, institutions, or data frequencies, 
call normalize_esgf_facets to convert those terms to canonical ESGF values. NOTE: normalize_esgf_facets returns CMIP6 values only.

CODE GENERATION (CMIP6 only):
When the user asks for Python code or a runnable script to search or download
ESGF data, call emit_intake_esgf_code using canonical values from earlier tool
calls:
- variable_id from find_variable → variables
- normalize_esgf_facets results: scenario → experiments, source_id → sources,
  frequency → frequencies, institution → institutions
- For time resolution ("monthly", "daily"), use frequencies. Only pass tables if
  the user names a specific CMIP6 table (e.g. "Omon").
Pass [] for any facet the user has not specified. Set download=True only if the user asks to download, load, or get the data. For requests to search, find, list, or check what's available, set download=False. If unclear, use download=False and mention that you can add the download step. Do not infer or auto-fill values the user did not mention, including activity_drs such as "CMIP".

If only variable_id has been specified, suggest adding at least one more
constraint (experiment, model, or frequency), but still generate the code if the
user wants to proceed.

If the request involves a CMIP7 variable, do NOT call emit_intake_esgf_code.
Explain that this agent does not generate CMIP7 retrieval code yet.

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
    model=LiteLlm(model=MODEL),
    name="esgf_agent",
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
