'''Compares names of the items and if they are similar enough they are treated as the same item'''

import pandas as pd
import numpy as np
import re
from pathlib import Path
import os
from sentence_transformers import SentenceTransformer, util
from sklearn.cluster import AgglomerativeClustering

# Spec / model tokens (e.g. 8gb, 500ml, i5, a15, sm-g991) that must agree for two items to match
SPEC_PATTERN = re.compile(r'\b\d+(?:gb|tb|ml|g|kg|mg|w|hz|pol|in|inch|oz)\b|\b[a-z]*\d+[a-z\d]*\b')


# Change directory for the Python process
os.chdir(Path(__file__).parent)

def clean_text(text: str) -> str:
    '''Light text preprocessing: removes special characters'''
    text = text.lower().strip()
    # Normalize common units (ex: "500 ml" = "500ml")
    text = re.sub(r'(\d+)\s+(ml|g|kg|oz|gb|tb|inch|in)\b', r'\1\2', text)
    # Remove special characters (keeps accented letters, e.g. Portuguese)
    text = re.sub(r"[^\w\s]", "", text)
    return re.sub(r'\s+', ' ', text)

def normalize_dfs(dfs: list[pd.DataFrame], necessary) -> list[pd.DataFrame]:
    '''Drops unnecessary columns in the json df list
    and normailzes the products' titles'''
    for i in range(len(dfs)):
        columns = dfs[i].columns
        columns = list(set(columns) - set(necessary))
        # Drops all unnecessary columns
        if columns:
            dfs[i] = dfs[i].drop(columns=columns)
        dfs[i]['title'] = dfs[i]['title'].astype(str).apply(clean_text)
    return dfs


def train_model(dfs: list[pd.DataFrame], necessary) -> pd.DataFrame:
    products = normalize_dfs(dfs, necessary=necessary)
    master_df = pd.concat(products, ignore_index=True)

    # Generate embeddings for all products at once (multilingual: titles are mostly Portuguese)
    model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
    embeddings = model.encode(
        master_df["title"].tolist(), convert_to_tensor=True, normalize_embeddings=True
    )
    sim_matrix = util.cos_sim(embeddings, embeddings).cpu().numpy()

    # Items with different spec/model tokens can't be the same product
    specs = master_df["title"].apply(lambda t: " ".join(sorted(set(SPEC_PATTERN.findall(t)))))
    specs = specs.to_numpy()
    has_specs = specs != ""
    spec_conflict = (specs[:, None] != specs[None, :]) & has_specs[:, None] & has_specs[None, :]
    sim_matrix[spec_conflict] = 0

    # Only match items across different stores
    # sources = master_df["source"].to_numpy()
    # same_store = sources[:, None] == sources[None, :]
    # np.fill_diagonal(same_store, False)
    # sim_matrix[same_store] = 0

    # Complete linkage: every pair in a group must be >= threshold (no chaining)
    threshold = 0.85
    distance = np.clip(1 - sim_matrix, 0, None)
    labels = AgglomerativeClustering(
        n_clusters=None,
        metric="precomputed",
        linkage="complete",
        distance_threshold=1 - threshold,
    ).fit_predict(distance)
    master_df['product_group_id'] = labels

    # Filter to show only products found in at least 2 different stores
    group_store_counts = master_df.groupby('product_group_id')['source'].nunique()
    matched_groups = group_store_counts[group_store_counts > 1].index

    final_matches = master_df[master_df['product_group_id'].isin(matched_groups)] \
    .sort_values('product_group_id').reset_index()
    return final_matches

def agg_items():
    MARKETPLACES = {"aliexpress", "amazon", "boticario", "drogasil", "mglu"}
    NECESSARY_COLUMNS = ["title", "price", "source", "url"]

    dirs = [Path.cwd().parent / (m + "_scraper") / "products.json" for m in MARKETPLACES]
    jsons = []
    for d in dirs:
        df = pd.read_json(d)
        missing = set(NECESSARY_COLUMNS) - set(df.columns)
        if df.empty or missing:
            print(f"Skipping {d.parent.name}: {'empty' if df.empty else f'missing {missing}'}")
            continue
        jsons.append(df)

    return train_model(jsons, NECESSARY_COLUMNS)

def main():
    print(agg_items())

if __name__ == "__main__":
    main()