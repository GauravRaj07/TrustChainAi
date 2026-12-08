
import pandas as pd
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FILE_PATH = os.path.join(
    BASE_DIR, "data", "credit card clients.xls"
)

print("Checking real dataset...")

df_raw = pd.read_excel(FILE_PATH, header=None)

print("\nFirst 5 rows:")
print(df_raw.head())

print("\nDataset dimensions:", df_raw.shape)

# Check possible header rows
for header_row in [0, 1, 2]:
    df = pd.read_excel(FILE_PATH, header=header_row)
    print(f"\n--- Header row {header_row} ---")
    print(df.columns.tolist())
    print("Shape:", df.shape)

print("\nDataset inspection completed!")

