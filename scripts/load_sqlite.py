"""Loads data/real and data/simulated CSVs into data/voxera_ops.db (tables real_*, sim_*)."""
import sqlite3, pathlib, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]
db = sqlite3.connect(ROOT / "data/voxera_ops.db")
for folder, prefix in (("real", "real_"), ("simulated", "sim_")):
    for f in sorted((ROOT / "data" / folder).glob("*.csv")):
        pd.read_csv(f).to_sql(prefix + f.stem, db, if_exists="replace", index=False)
        print("loaded", prefix + f.stem)
db.commit()
