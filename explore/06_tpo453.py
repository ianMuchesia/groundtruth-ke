import pandas as pd

path = "data/sources/SRC_5b6ce878f23c__trees-dataset-2026-06-23.csv"
df = pd.read_csv(path, encoding="utf-8-sig")

print("Columns:", list(df.columns))
print("Rows:", len(df))
print()

# Find the row for TPO453
row = df[df["reference"] == "TPO453"]
print(row[["reference", "made_date", "confirmed_date"]])
print("Number of matching rows:", len(row))   # should be exactly 1
print()

made = pd.to_datetime(row["made_date"].iloc[0])
confirmed = pd.to_datetime(row["confirmed_date"].iloc[0])
print("Made:", made.date())
print("Confirmed:", confirmed.date())
print("Days between:", (confirmed - made).days)