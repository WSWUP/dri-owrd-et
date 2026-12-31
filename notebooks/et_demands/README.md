# [Oregon Statewide ET Project](https://www.dri.edu/project/owrd-et/) — ET Demands Workflow

This folder contains the Jupyter notebook workflow for downloading, reproducing, and updating the **Oregon Water Resources Department (OWRD) ET Demands v2.0.0** model.

Not every notebook needs to be run every time—use the sections below to pick only the steps needed for your task.

---

## Environment Setup

All notebooks in this ET Demands workflow are designed to run in the dedicated **`etdemands_owrd`** conda environment defined in the repository root (`etdemands_environment.yml`), which uses Python 3.6 to match ET Demands v2.0.0 requirements.

```bash
# Create the environment (one-time setup, from the repository root)
conda env create -f etdemands_environment.yml

# Or update an existing etdemands_owrd environment (e.g., to add paramiko)
conda env update -n etdemands_owrd -f etdemands_environment.yml

# Activate the environment before launching JupyterLab
conda activate etdemands_owrd
jupyter lab
```

> **Note:** Keep `etdemands_owrd` separate from the `py311` environment (`environment.yml`) used by the Earth Engine, post-processing, and `gridmet_download_example/` notebooks.

---

## Notebook Overview & Recommended Order

| Step | Notebook | Environment | Purpose | Typical Use |
| :---: | :--- | :---: | :--- | :--- |
| **1** | `1_download_etdemands_v2_0_0.ipynb` | `etdemands_owrd` | Downloads and extracts the ET Demands v2.0.0 model source code from GitHub. | One-time setup |
| **2** | `2_download_owrd_etdemands_support_files.ipynb` | `etdemands_owrd` | Downloads OWRD ET Demands model configuration/static files and historical gridMET climate data from DRI's SFTP server. | One-time setup (or when refreshed archives are released) |
| **3** | `3_run_etdemands_historical.ipynb` | `etdemands_owrd` | Validates your `.ini` paths and runs the historical OWRD ET Demands baseline model (`1979–2025`). | Optional — reproduce historical outputs |
| **4** | `update_etdemands_static_files_with_latest_cdl.ipynb` | `etdemands_owrd` | Updates ET Demands static files (`ETCellsCrops` and `ETCellsProperties`) with newly added CDL crop years. | *Not ready for use — scheduled for update in early 2027* |
| **5** | `run_etdemands_update.ipynb` | `etdemands_owrd` | Runs the updated OWRD ET Demands model for newly added years. | *Not ready for use — scheduled for update in early 2027* |

> **Status Note (Steps 4 & 5):** The Step 4 (`update_etdemands_static_files_with_latest_cdl.ipynb`) and Step 5 (`run_etdemands_update.ipynb`) notebooks will be updated in **early 2027** and are **not ready for use at this time**.

### Supporting Examples (`gridmet_download_example/`) — Run in `py311`
All example notebooks below use `environment.yml` (**`py311`**), **not** `etdemands_owrd`:
- `gridmet_download_example/download_gridmet_example.ipynb` — Downloads or extends daily gridMET weather CSVs via NKN THREDDS/OPeNDAP using `download_gridmet_opendap_v2.py` (`xarray`, `netcdf4`, `refet`, `pandas`).
- `gridmet_download_example/download_gridmet_ee_example.ipynb` — Faster Google Earth Engine high-volume alternative for downloading or appending daily gridMET weather CSVs using `download_gridmet_ee_highvolume.py` (`earthengine-api`, `refet`, `pandas`). Supports both original (`eto_mm`/`etr_mm`) and OpenET bias-corrected (`eto_mm_bc`/`etr_mm_bc`) reference ET—be sure to match your `.ini` `etref_field` and bias-correction settings accordingly. *(Note: minor differences have been observed between gridMET hosted in GEE vs. NKN THREDDS; track your source when using or mixing these tools.)*
- `gridmet_download_example/openet_bias_extract.ipynb` — Extracts OpenET reference ET (`ETo`/`ETr`) monthly bias-correction ratios from Google Earth Engine (`earthengine-api`, `pandas`).

---

## Common Workflows (Run Only What You Need)

1. **First-time local setup**
   - Run **Step 1** (`1_download_etdemands_v2_0_0.ipynb`)
   - Run **Step 2** (`2_download_owrd_etdemands_support_files.ipynb`)

2. **Reproduce historical ET Demands model outputs**
   - Review and update `or_etdemands_statewide_model.ini` for your local drive/folder paths (the archived `.ini` ships with older `E:\...` paths that must be updated before running).
   - *(Tip: Uncomment `cell_test_list = 641804` in `or_etdemands_statewide_model.ini` for a fast single-cell test before running the full statewide model.)*
   - Run **Step 3** (`3_run_etdemands_historical.ipynb`)

3. **Update ET Demands for new years *(coming early 2027 — not ready for use yet)***
   - Extend gridMET climate files as needed using either `gridmet_download_example/download_gridmet_example.ipynb` (OPeNDAP) or `gridmet_download_example/download_gridmet_ee_example.ipynb` (Earth Engine high-volume) in the **`py311`** environment
   - *(Steps 4 and 5 — `update_etdemands_static_files_with_latest_cdl.ipynb` and `run_etdemands_update.ipynb` — will be updated in early 2027 and are not ready for use at this time.)*

---

## Expected Local Directory Layout

By default, notebooks save downloaded model code and support files under `C:\dri-owrd-et` (already ignored by `.gitignore`):

```text
C:\dri-owrd-et\
├── et-demands-2.0.0\                  # Created by Step 1
└── owrd_etdemands\                    # Created by Step 2
    ├── or_etdemands_statewide_model.ini
    ├── OR_unique_cdl_etdemands_crosswalk_model_setup_1979_2025.csv
    ├── calibration\                   # Spatially varying calibration files
    ├── gis\                           # ET cell shapefiles
    ├── static\                        # ETCellsCrops, ETCellsProperties, CropParams, bias ratios
    └── climate_data\                  # Daily gridMET climate CSVs (1979–2025)
```
