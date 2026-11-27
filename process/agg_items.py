'''Compares names of the items and if they are similar enough they are treated as the same item'''

import pandas as pd
import numpy as np
import re
from pathlib import Path
import os
from sentence_transformers import SentenceTransformer, util
from scipy.sparse.csgraph import connected_components


# Change directory for the Python process
os.chdir(Path(__file__).parent)

def clean_text(text: str) -> str:
    '''Light text preprocessing: removes special characters'''
    text = text.lower().strip()
    # Normalize common units (ex: "500 ml" = "500ml")
    text = re.sub(r'(\d+)\s+(ml|g|kg|oz|gb|tb|inch|in)\b', r'\1\2', text)
    # Remove special characters
    text = re.sub(r"[^a-zA-Z0-9\s]", "", text)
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
            dfs[i]['title'].apply(clean_text)
    return dfs


def train_model(dfs: list[pd.DataFrame], necessary) -> pd.DataFrame:
    products = normalize_dfs(dfs, necessary=necessary)
    master_df = pd.concat(products, ignore_index=True)

    # Generate embeddings for all products at once
    model = SentenceTransformer('all-MiniLM-L6-v2')
    embeddings = model.encode(master_df["title"].tolist(), convert_to_tensor=True)
    sim_matrix = util.cos_sim(embeddings, embeddings).cpu().numpy()

    # Build an adjacency matrix of valid cross-store matches
    threshold = 0.85
    adjacency_matrix = sim_matrix >= threshold

    # 6. Cluster matches using Connected Components
    n_components, labels = connected_components(
        csgraph=adjacency_matrix, directed=False
    )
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
    jsons = [pd.read_json(d) for d in dirs]

    return train_model(jsons, NECESSARY_COLUMNS)

def main():
    print(agg_items())

if __name__ == "__main__":
    main()