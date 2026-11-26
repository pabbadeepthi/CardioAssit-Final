import zipfile
import pandas as pd
import os
import sys

def inspect_zip(zip_name, out_file):
    out_file.write(f"\n--- Inspecting {zip_name} ---\n")
    if not os.path.exists(zip_name):
        out_file.write(f"File not found: {zip_name}\n")
        return
        
    with zipfile.ZipFile(zip_name, 'r') as z:
        for file_name in z.namelist():
            if file_name.endswith('.csv') or file_name.endswith('.data') or file_name.endswith('.names'):
                out_file.write(f"File inside zip: {file_name}\n")
                if file_name.endswith('.csv'):
                    with z.open(file_name) as f:
                        try:
                            df = pd.read_csv(f)
                            out_file.write(f"Shape: {df.shape}\n")
                            out_file.write(f"Columns: {list(df.columns)}\n")
                            out_file.write(f"Missing Values:\n{df.isnull().sum().to_dict()}\n")
                            out_file.write(f"Data Types:\n{df.dtypes.apply(str).to_dict()}\n")
                            out_file.write(f"Head:\n{df.head(2).to_string()}\n")
                        except Exception as e:
                            out_file.write(f"Error reading {file_name}: {e}\n")
                elif file_name.endswith('.data'):
                    with z.open(file_name) as f:
                        out_file.write("It's a .data file, might need custom column names. First 3 lines:\n")
                        for i, line in enumerate(f):
                            if i < 3:
                                out_file.write(line.decode('utf-8').strip() + "\n")
                            else:
                                break

with open('inspection_results.txt', 'w') as f:
    inspect_zip('archive.zip', f)
    inspect_zip('heart+disease.zip', f)
    inspect_zip('statlog+heart.zip', f)
