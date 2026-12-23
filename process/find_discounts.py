import pandas as pd
import openpyxl
from agg_items import agg_items

def normalize_price(df: pd.DataFrame) -> None:
    '''Converts price column into numeric'''
    df["price"] = (df["price"] 
    .str.replace(".", "", regex=False) # Removes thousand separator
    .str.replace(",", ".", regex=False) # Converts commas to periods
    .str.replace(r'[^\d.-]', '', regex=True)
    )
    df["price"] = pd.to_numeric(df["price"], errors="coerce")


def add_median(df: pd.DataFrame) -> None:
    '''Adds column with product medians'''
    df["median"] = df.groupby("product_group_id")["price"].transform("median")
    df = df.reset_index()

def greatest_discount(df: pd.DataFrame) -> pd.DataFrame:
    '''Adds columns with each products' discount and
    finds discounts larger than 50%'''
    df["discount"] = (df["median"] - df["price"]) / df["median"]
    largest_discounts = df.loc[df["discount"] > 0.4, :]
    return largest_discounts.reset_index()

def find_discounts() -> pd.DataFrame:
    df = agg_items()
    normalize_price(df)
    add_median(df)
    discounted = greatest_discount(df)
    discounted.to_excel("discounts.xlsx", sheet_name="Greatest Discounts", index=False)

def main():
    find_discounts()

if __name__ == "__main__":
    main()