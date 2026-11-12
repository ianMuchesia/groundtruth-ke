import sqlite3
import pandas as pd

csv_path = "data/sources/SRC_013eda19f72a__tpo-trees.csv"
gpkg_path = "data/sources/SRC_5ddbc42bcd4a__trees.gpkg"

# 1. The CSV
csv_df = pd.read_csv(csv_path, encoding="utf-8-sig")
print("CSV rows:", len(csv_df))
print("CSV columns:", list(csv_df.columns))
print()

# 2. The GeoPackage is a SQLite database. First: which tables (layers) does it have?
con = sqlite3.connect(gpkg_path)
print(pd.read_sql("SELECT table_name, data_type FROM gpkg_contents", con))
gpkg_df = pd.read_sql("SELECT reference FROM ezytreevcurrenttpotrees", con)
con.close()
print("GPKG rows:", len(gpkg_df))
print()

# 3. Turn each reference column into a SET (a set keeps each value only once)
csv_refs = set(csv_df["reference"])
gpkg_refs = set(gpkg_df["reference"])

print("Only in CSV :", len(csv_refs - gpkg_refs))
print("Only in GPKG:", len(gpkg_refs - csv_refs))
print("Duplicates in CSV :", len(csv_df) - len(csv_refs))
print("Duplicates in GPKG:", len(gpkg_df) - len(gpkg_refs))
