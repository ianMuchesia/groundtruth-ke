import pandas as pd

path = "data/sources/SRC_d0ba40e73d2c__Paakaupunkiseudun_energiankulutus_1990_ja_2000-2024.xlsx"

df = pd.read_excel(path, sheet_name="Tulokset", header=None)

# Check we are in the right place: labels in column A, years in the header row
print("Row 9 label :", df.iloc[8, 0])     # expect Yhteensä  (= total)
print("Row 11 label:", df.iloc[10, 0])    # expect Asuminen  (= housing)
print()

z9, aa9 = df.iloc[8, 25], df.iloc[8, 26]
z11, aa11 = df.iloc[10, 25], df.iloc[10, 26]
print("Total 2023 (Z9):", z9)
print("Total 2024 (AA9):", aa9)
print()

rise = aa9 - z9
print("Total rise GWh:", round(rise, 2))
print("Total rise %:", round(rise / z9 * 100, 2))
print("Residential rise GWh:", round(aa11 - z11, 2))


print(df.iloc[0:8, 24:28])