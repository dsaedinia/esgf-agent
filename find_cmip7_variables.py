import sys
from pathlib import Path

import chromadb
import data_request_api.content.dreq_content as dc
import data_request_api.query.dreq_query as dq
import pandas as pd

# pd.set_option("display.max_columns", None)
TOP_K_QUERY = 20
TOP_K_FINAL = 10

# Persistent chromaDB
CHROMA_PATH = Path.home() / ".cache" / "NLP_for_ESGF" / "chroma"
# Using default chromaDB embedding model all-MiniLM-L6-v2
chroma_client = chromadb.PersistentClient(path=str(CHROMA_PATH))


def get_cmip7_variables() -> pd.DataFrame:
    # grab or update CMIP7 variables using script provided by
    # https://github.com/CMIP-Data-Request/CMIP7_DReq_Software

    versions = [v for v in dc.get_versions() if v != "dev"]
    if not versions:
        raise ValueError("No valid CMIP7 versions found.")
    version = versions[0]

    dc.retrieve(version)
    content = dc.load(version)
    metadata = dq.get_variables_metadata(content, version)

    df = pd.DataFrame.from_dict(metadata, orient="index")
    df = (
        df.groupby("branded_variable_name")
        .agg(
            {
                # Constant fields — take first
                "long_name": "first",
                "standard_name": "first",
                "comment": "first",
                "out_name": "first",
                "units": "first",
                "modeling_realm": "first",
                # varying fields - aggregate as a list
                "frequency": lambda x: sorted(set(x)),
                "region": lambda x: sorted(set(x)),
                "cmip7_compound_name": list,
                "cmip6_compound_name": list,
            }
        )
        .reset_index()
    )
    return df


def get_collection(
    df: pd.DataFrame,
    columns: list[str] = [
        "branded_variable_name",
        "out_name",
        "long_name",
        "standard_name",
        "comment",
    ],
):
    """Get or create a chroma collection for variable information."""

    # {"hnsw:space": "cosine"} is a parameter that tells chroma to use cosine similarity for vector comparisons --> for text similarity
    collection = chroma_client.get_or_create_collection(
        name="CMIP7_variables", metadata={"hnsw:space": "cosine"}
    )
    if collection.count() > 0:
        return collection

    # A document here refers to a variables info cols like long name, standard name, comment etc.
    ids, docs, metas = [], [], []
    for _, row in df.iterrows():
        variable = row["branded_variable_name"]
        for col in columns:
            value = str(row[col]).replace("_", " ").strip()
            if value:
                ids.append(f"{variable}:{col}")
                docs.append(value)
                metas.append({"branded_variable_name": variable})

    # Work around to get around batch size limitaitons of add()
    BATCH_SIZE = 5000
    for i in range(0, len(ids), BATCH_SIZE):
        collection.add(
            ids=ids[i : i + BATCH_SIZE],
            documents=docs[i : i + BATCH_SIZE],
            metadatas=metas[i : i + BATCH_SIZE],
        )
    return collection


#######################
# Search Functions    #
#######################
def add_specifity(query: str, df: pd.DataFrame):
    """1 if there is an exact match, 0 if not."""
    tokens = query.split()
    df["specifity"] = (
        df["branded_variable_name"].isin(tokens)
        | df["out_name"].isin(tokens)
        | df["standard_name"].isin(tokens)
    ).astype(bool)
    return df


def find_best_match(
    df: pd.DataFrame,
    phrase: str,
    collection,
) -> pd.DataFrame:
    df_filtered = df.copy()

    # Specificity --> Exact matches
    df_filtered = add_specifity(phrase, df_filtered)
    if df_filtered["specifity"].any():
        return df_filtered[df_filtered["specifity"]]

    # Semantic similarity search using chromaDB
    results = collection.query(query_texts=[phrase], n_results=TOP_K_QUERY)

    # Keep track of variables that we've already seen since the results may have duplicates -->
    # e.g. pr:longname, pr:space_standard_name
    # Results are already sorted by score so first hit will be the "MAX" score
    seen: dict[str, float] = {}
    result_list = zip(results["metadatas"][0], results["distances"][0])
    for meta, dist in result_list:
        variable_id = meta["branded_variable_name"]
        if variable_id not in seen:
            seen[variable_id] = 1 - dist

    top_results = list(seen.keys())[:TOP_K_FINAL]
    df_filtered = df_filtered[df_filtered["branded_variable_name"].isin(top_results)]
    df_filtered["similarity_score"] = df_filtered["branded_variable_name"].map(seen)

    return df_filtered.sort_values("similarity_score", ascending=False)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        QUERY_STRING = sys.argv[1]
    else:
        QUERY_STRING = "500 geopotential height"

    # Initialization
    df = get_cmip7_variables()

    collection = get_collection(df)
    df_filtered = find_best_match(df, QUERY_STRING, collection)
    print(
        df_filtered[
            [
                "branded_variable_name",
                "long_name",
                "cmip6_compound_name",
                "cmip7_compound_name",
                "similarity_score",
            ]
        ]
    )
