dri-owrd-et
=========================

# [Oregon Statewide ET Project](https://www.dri.edu/project/owrd-et/)

Huntington, J., Minor, B., Bromley, M., Pearson, C., Beamer, J., Ingwersen, K., Carrara, K., Atkin, J.,
Brito, J., Morton, C., Dunkerly, C., Volk, J., Ott, T., ReVelle, P., Fellows, A., and Hoskinson, M.
(2025). Crop evapotranspiration, consumptive use, and open water evaporation for Oregon. Division
of Hydrologic Sciences, Desert Research Institute report 41306, 94 p., 10 appendices. [https://s3-us-west-2.amazonaws.com/webfiles.dri.edu/Labs/Huntington/owrd/Huntington_et_al_2025_DRI_Report_41306.pdf](https://s3-us-west-2.amazonaws.com/webfiles.dri.edu/Labs/Huntington/owrd/Huntington_et_al_2025_DRI_Report_41306.pdf)

--------

<center><img src="docs/Oregon_Statewide_ET_data_viz_snippet.jpg" width='600'/></center>

## **Overview**
The repository was created for the **Oregon Statewide ET Project** with the following two primary objectives in mind:<br>
- Provide a chained-modeling workflow that integrates the OpenET and ET Demands models to reproduce Oregon-specific historical evapotranspiration (ET) and consumptive use of irrigation (CUirr) geopackages that contain field- or HUC-level timeseries data for the 1985-2025 time period.<br><br>
- Leverage the same workflow (excluding pre-processing) to incorporate additional years of data (i.e., 2023 and beyond) into the geopackages.

--------

## **Notebooks**
The repository includes a collection of Jupyter Notebooks (located in the "notebooks" sub-folder), with each notebook corresponding to a specific component of the overall workflow:
1. **pre_processing.ipynb** - Pre-processing and attribution of field boundaries
2. **ee_zonal_stats.ipynb** - ET spatial reductions using the Google Earth Engine ([GEE](https://earthengine.google.com/)) Python Application Programming Interface ([API](https://developers.google.com/earth-engine/tutorials/community/intro-to-python-api))
3. **post_processing.ipynb** - Post-processing of data, spatial joins of model outputs, spatial aggregations, and geopackage development

--------

## **Python Scripts**
The repository includes a collection of Python Scripts (located in the "scripts" sub-folder), with each python script corresponding to a specific component of the overall workflow:
1. **pre_processing subfolder** - Pre-processing and attribution of field boundaries
    > **ee_set_HUC.py** - Spatially joins HUC watershed boundaries with field boundaries and exports a table with the static attributes (CSV)<br><br>
    > **ee_annual_field_zonal_stats.py** - Exports annual summaries of CDL crop type or irrigation status (irrmapper irrigated, irrmapper wetland, or EToF classifications) for field boundaries using Earth Engine & zonal statistics (1 year at a time)<br><br>
2. **ee_zonal_stats subfolder** - ET spatial reductions using the Google Earth Engine ([GEE](https://earthengine.google.com/)) Python Application Programming Interface ([API](https://developers.google.com/earth-engine/tutorials/community/intro-to-python-api))
    > **ee_monthly_field_climo_zonal_stats.py** - Exports monthly EToF climatologies for the field boundary dataset using Earth Engine & zonal statistics (fixed climatology windows: 1984-1991, 1992-1997, 1998-2003, 2004-2010, 2011-2015, and 2016-2021)<br><br>
    > **ee_monthly_field_zonal_stats.py** - Exports monthly ET, PPT, Prz, ETo, or EToF climatologies for the field boundary dataset using Earth Engine & zonal statistics (1 year at a time)<br><br>
    > **ee_monthly_huc_evap_climo_zonal_stats.py** - Exports monthly evaporation climatologies for HUC8/HUC12 watersheds (specify start/end years to build the climatology; 1985-2025 for example)<br><br>
    > **ee_monthly_huc_evap_zonal_stats.py** - Exports monthly evaporation for HUC8/HUC12 watersheds (specify start/end years; 1985-2025)<br><br>
3. **post_processing subfolder** - Post-processing of data, spatial joins of model outputs, spatial aggregations, and geopackage development
    > **1_file_concatentation.py** - Concatenates/joins all individual data variable files/exports from earth engine into one composite file (~250k fields) for each year<br><br>
    > **2_et_demands_join.py** - Joins potential crop ET (ETc) and effective precipitation (Prz) estimates from ET Demands to the field summaries<br><br>
    > **3_gap_fill.py** - Gap fills missing months of EToF using linear interpolation (1mo) and fixed-window (e.g., 1984-1991) EToF climatologies (2+ mo)<br><br>
    > **4_soil_moisture_carry_forward.py** - Carries forward excess/stored soil moisture when monthly ETa < Prz and recalculates consumptive use<br><br>
    > **5_HUC_aggregations.py** - HUC8/HUC12 aggregations of field-level volumes with groundwater & surface water irrigation source breakouts<br><br>
    > **6_field_geopackage_prep.py** - Field-level geopackage/geodatabase preparation from standalone tables<br><br>
    > **7_HUC_geopackage_prep.py** - HUC-level geopackage/geodatabase preparation from summaries<br>
    > **9_reformat_for_EE_app.py** - Reformats the geodatabase to be a long timeseries that can be used in the Earth Engine data visualization/retrieval tool<br>

The python scripts are initialized/controlled by configuration files (e.g., example_ee_exports.ini) within the "config" subfolder. Python scripts can be run from the Command Prompt (Windows) or Terminal (MacOS) after specifying parameters/settings in a configuration file:

```ini
# Earth Engine zonal stats export configuration file for the DRI-OWRD Statewide ET Project

[INPUTS]

# Google Cloud Project ID (a registered cloud project is required for any earth engine exports)
gcloud_project_id = ee-bminor

# field boundary Earth Engine assetID in Earth Engine upload after pre-processing has been completed
field_boundary_asset_id = projects/openet/field_boundaries/Oregon_Hyd/Oregon_Hyd_Area_Ag_Boundaries_20240501

# unique ID column/attribute for the field boundary dataset
unique_field_id = OPENET_ID

# watershed HUC-level to use for small pond evaporation exports (HUC8 or HUC12 only)
huc_level = HUC12

# start and end years to extract data for (only used for field boundary exports, not HUC watershed evaporation exports)
# 1985-2025 available (as of March 2026); recommend running one year at first to limit compute costs
start_year = 1985
end_year = 1985

# start and end years to extract EToF climatology data (used for gap-filling missing months of EToF for field boundaries)
# EToF CLIMATOLOGY WINDOW OPTIONS: 1984-1991, 1992-1997, 1998-2003, 2004-2009, 2010-2015, 2016-2021 (NOTE: 2016-2021 climo is used for 2022, 2023, 2024, and 2025 gap-filling; do not need to extend the climo end year beyond 2021)
start_year_climo = 1984
end_year_climo = 1991

# flag to export data for an individual field/HUC (True) or the entire field boundary/HUC datasets (False)
test_flag = True


[ZONAL_STATS]

# monthly data variable to extract for the field boundary dataset (et, et_reference, et_fraction, or ppt)
monthly_variable = et

# annual data variable to extract for the field boundary dataset (crop_type, irrmapper_irrigated, irrmapper_wetland, or etof_irr_status)
# crop type is based on the Cropland Data Layer
# irrmapper and etof variables are used to determine irrigation status
annual_variable = crop_type

# table export location (google_drive or cloud_storage)
export_location = google_drive

# google drive folder name (only used if exporting to google drive)
gdrive_folder = oregon_exports

# google cloud storage bucket name (only used if exporting to google cloud storage)
gcloud_bucket = openet

# google cloud storage path within the bucket (only used if exporting to google cloud storage)
gcloud_bucket_path = intercomparison/output_main/Oregon_Statewide_2023/field_summaries/historical
```

After modifying the configuration file as needed (and saving), a python script can be run (using the following structure as an example) in the Command Line/Prompt (Windows) and Terminal (MacOS):

Windows Examples:
```
python ee_set_HUC.py -i ..\..\config\example_ee_exports.ini


python 1_file_concatentation.py -i ..\..\config\example_post_processing.ini
```

MacOS Examples:
```
python ee_set_HUC.py -i ../../config/example_ee_exports.ini


python 1_file_concatentation.py -i ../../config/example_post_processing.ini
```

--------

## **Workflow Diagram**
The components of the notebooks above generally follow the workflow diagram below (excepting geopackage development):

<center><img src="docs/Oregon_Statewide_ET_data_processing_pipeline_clipped.jpeg" width='600'/></center>

Workflow Diagram steps from page 27 of the report:

1. Attribute fields with respective acreage, HUC-8, and HUC-12 values.
2. Attribute fields with their annual crop type, irrigation efficiency, irrigation water
source, and irrigation system type.
3. Attribute fields with their annual irrigation status classifications.
4. Compute monthly ETa, EToF, ETo, and total gridMET precipitation rates for all
fields (1985 through 2025) using a pixel area-weighted spatial mean reducer in
GEE.
5. Pair field summaries with the respective monthly ETc, Prz, and NIWR estimates
from ET Demands using respective grid cell and crop type information.
6. Interpolate monthly EToF linearly for each field, then multiply the interpolated
EToF by the monthly ETo to fill non-consecutive months with missing ETa
estimates.
7. Fill remaining months (i.e., consecutive months) of missing ETa estimates using the
respective monthly EToF climatologies (representing fixed windows or blocks of
average EToF for 1985 through 1991, 1992 through 1997, 1998 through 2003, 2004
through 2009, 2010 through 2015, and 2016 through 2021) and multiply the gapfilled EToF by the monthly ETo to estimate monthly ETa for the remaining missing
months. 2022, 2023, 2024, 2025, etc. use the 2016 through 2021 climatology.
8. Multiply spatial average monthly ETa, ETo, ETc, total precipitation, Prz, and NIWR
rates by the field acreage to derive monthly volumes for ETa, ETo, ETc, total
precipitation, Prz, and NIWR, respectively.
9. Subtract monthly Prz volumes from monthly ETa volumes to compute monthly CUirr
volumes, then divide monthly CUirr volumes by the respective irrigation efficiency
values to compute AW volumes.
10. Adjust field-level monthly Prz, CUirr, and AW volumes when ETa is less than the Prz
by carrying forward the remaining soil moisture (i.e. Prz surplus) into the following
month’s CUirr and AW volumes.
11. Sum all monthly volumes of ETa, ETo, ETc, total precipitation, Prz, NIWR, CUirr,
and AW to obtain annual totals for each field.
12. Filter out non-irrigated fields each year based on annual irrigation status
13. Sum all annual volumes of ETa, ETo, ETc, total precipitation, Prz, NIWR, CUirr, and
AW from irrigated fields within each HUC-8 and HUC-12 by water source type.

--------

## **Notebook Details**

### 1. Pre-processing and attribution

Exports tables of static and dynamic (annual) attributes for field boundaries either to Google Drive (for GEE-based tasks) or to local storage. **NOTE**: crop type and gridmet cell ID attributes for field boundaries are a required input for ET Demands modeling.

- INPUTS<br><br>
Field boundary shapefile (e.g., "Oregon_Hyd_Area_Ag_Boundaries_20241016.shp" located in the "shapefiles" sub-folder) along with a corresponding Google Earth Engine Feature Collection, both containing the unique identification attribute "**OPENET_ID**".<br>

- OUTPUTS<br><br>
CSV files with static and dynamic (annual) attributes for each field, uniquely identified by the "**OPENET_ID**" attribute.<br><br>
  
    - Static attribute summaries:

        - Irrigation water source type ("**srctype**") - an integer value (0-3 range) indicating the irrigation water source type supplying the field.

            | Type | Value |
            | :---: | :---: |
            | no water source | 0 |
            | groundwater | 1 |
            | surface water | 2 |
            | mixed | 3 |
            <br>
        - Irrigation system type ("**ITYPE**") - an integer value (0-5 range) indicating the generalized category of irrigation system equipment used for the field, as defined in the table below (table 1 of the report).<br>
 
        - Irrigation efficiency ("**IRR_EFF**") - a floating point value (0-0.9 range) indicating the average irrigation system efficiency for the field, which is based on the irrigation system equipment and the associated ranges of irrigation efficiencies defined in the table below (table 1 of the report). A value of 0 indicates that no irrigation system type and efficiency could be determined for the field or was outside of the scope for this project (e.g., fields outside the Oregon state border).
            <center><img src="docs/Oregon_Statewide_ET_irrigation_system_type_efficiency_table1.jpeg" width='500'/></center><br>
          
        - GridMET cell code ("**GRIDMET_ID**") - an integer value indicating the unique identification code for the gridMET cell containing the field geometry.<br><br>

        - Hydrologic Unit code ("**HUC8**" or "**HUC12**") - a string value indicating the 8- or 12-digit identification code for the watershed containing the field geometry.<br><br>
 
        - Hydrologic Unit name ("**HUC8_name**" or "**HUC12_name**") - a string value indicating the identification name for the watershed containing the field geometry.<br><br>
 
        - Military Grid Reference System tile ("**MGRS_TILE**") - a string value (e.g., "10TNM") indicating the MGRS tile containing the field geometry. "10T" is the grid zone designation and the "NM" is the 100,000 meter unique square ID.<br><br>
 
        - Oregon Water Resources Department basin ("**OWRD**") - an integer value (0-18 range) indicating the OWRD administrative basin containing the field geometry. A value of 0 indicates the field geometry is outside of the Oregon state border.<br><br>
 
        - Cuenca (1992) region ("**Region**") - an integer value (0-27 range) indicating the agricultural region containing the field geometry, as defined in figure 1 (page 6) of [Cuenca (1992)](https://extension.oregonstate.edu/sites/extd8/files/documents/em8530.pdf). A value of 0 indicates the field geometry is outside of the Oregon state border.<br><br>
    
    - Dynamic (annual) attribute information:

        - Cropland Data Layer code ("**CROP_[YEAR]**") - an integer value indicating the GEE-computed mode of the Cropland Data Layer ([CDL](https://www.nass.usda.gov/Research_and_Science/Cropland/SARS1a.php)) codes for pixels within the field geometry. **Note**: CDL codes for the region are available starting in 2007. For years prior to 2007, the majority of the field's CDL codes from 2007-2021 were applied to represent these earlier, pre-CDL years.<br><br>

        - IrrMapper irrigated acreage ("**ACRES_IRRIGATED**") - represents the total acreage of pixels within the field geometry classified as irrigated by [IrrMapper](https://doi.org/10.3390/rs12142328). This value is used to determine the field's annual irrigation status, where a field is considered irrigated if more than 40% of its acreage is classified as irrigated.<br><br>
 
        - IrrMapper wetland acreage ("**ACRES_WETLAND**") - represents the total acreage of pixels within the field geometry classified as wetland by IrrMapper. This classification is used alongside EToF classes (described below) and irrigation source types to determine the annual irrigation status of fields not identified as irrigated by the IrrMapper irrigated classification.<br><br>
 
        - Fraction of reference ET classification ("**ETOF_IRR_STATUS_[YEAR]_MODE**") - an integer value (1-5 range) representing the mode of the fraction of reference ET (EToF) irrigation status classification. This classification is used alongside IrrMapper wetland classes and irrigation water source types to determine the annual irrigation status of fields not identified as irrigated by the IrrMapper irrigated classification. **Note**: no fields are assigned to the wet soil class "4" because this class pertains to a different irrigation status mapping method (i.e., Harmonized Landsat-Sentinel method used in the [Historical ET and Consumptive Use of Irrigated Areas of the Upper Colorado River Basin](http://dx.doi.org/10.13140/RG.2.2.31069.63206)). Fields classified as "5" (unclassified) typically occur when a geometry is too small to intersect a pixel centroid--Common examples include household lawns or small patches of pasture, developed, or other cultivated areas.
 
            | Classification | Value | Comments |
            | :---: | :---: | :---: |
            | not irrigated | 1 | N/A |
            | irrigated | 2 | N/A |
            | shorted | 3 | still considered irrigated |
            | wet soil | 4 | not produced by EToF method |
            | unclassified | 5 | assumed irrigated |

### 2. ET spatial reductions

Exports field-level irrigation water use timeseries summaries and HUC-level small pond evaporation timeseries summaries to Google Drive (recommended) or Google Cloud Storage. **NOTE**: Field-level exports are year-specific (based on a shifted water-year from November to October) and are output separately as composite dataframes, similar in structure to an ArcGIS attribute. HUC-level exports are similar, however, they include data for the entire period of record (1985-2024).

- INPUTS<br><br>
Google Earth Engine Feature Collection equivalent to the field boundary shapefile ("Oregon_Hyd_Area_Ag_Boundaries_20241016.shp" located in the "shapefiles" sub-folder) containing the unique identification attribute "**OPENET_ID**" for field-level summaries and the gridMET agricultural cell shapefile ("or_gridmet_et_cells.shp" located in the "shapefiles" sub-folder) for HUC-level summaries, which is used to mask gridMET pixels to agricultural pixels within each HUC8/HUC12 only.<br>

- OUTPUTS<br><br>
CSV files with ET spatial summaries for each field or HUC, uniquely identified by the "**OPENET_ID**" attribute for field-level summaries and a "**HUC8_code**" or "**HUC12_code**" attribute for HUC-level summaries.<br><br>
        
    - Monthly (ETa, ETo, EToF, PPT) and monthly climatology (EToF) field-level irrigation/water use summaries for ~250,000 features:
 
        - filename example "or_field_summaries_water_year_shift_1mo_1985_et.csv"
     
            - actual ET ("**ETa_[MONTH]_[YEAR]**") - OpenET Ensemble actual ET rate in millimeters.<br><br>
         
        - filename example "or_field_summaries_water_year_shift_1mo_1985_et_reference.csv"

            - bias-corrected reference ET ("**ET_Reference_[MONTH]_[YEAR]**") - bias-corrected gridMET grass reference ET in millimeters.<br><br>

        - filename example "or_field_summaries_water_year_shift_1mo_1985_et_fraction.csv"

            - fraction of reference ET ("**ET_Fraction_[MONTH]_[YEAR]**") - fraction of OpenET actual ET and the bias-corrected gridMET grass reference ET.<br><br>

        - filename example "or_field_summaries_water_year_shift_1mo_1984_1991_et_fraction_climo.csv"

            - fraction of reference ET climatology ("**ET_Fraction_[MONTH]**") - fraction of OpenET actual ET and the bias-corrected gridMET grass reference ET climatology for the given window (e.g., 1984-1991).<br><br>

        - filename example "or_field_summaries_water_year_shift_1mo_1985_ppt.csv"

            - precipitation ("**PPT_[MONTH]_[YEAR]**") - gridMET total precipitation.<br><br>
        
    - Monthly and monthly climatology HUC-level small pond evaporation summaries:
 
        - filename example "or_gridmet_huc8_summaries_monthly_eto_small_pond_evap_inches.csv"
     
            - non bias-corrected reference ET ("**[YEAR][MONTH]_EToN**") - HUC8 or HUC12 average gridMET grass reference ET (ETo).<br><br>

            - bias-corrected reference ET ("**[YEAR][MONTH]_EToB**") - HUC8 or HUC12 average gridMET grass reference ET (ETo), bias-corrected with weather station data.<br><br>

            - non bias-corrected ETo-based evaporation ("**[YEAR][MONTH]_EvpN**") - HUC8 or HUC12 average evaporation calculated as 1.05 times the non bias-corrected ETo.<br><br>
     
            - bias-corrected ETo-based evaporation ("**[YEAR][MONTH]_EvpB**") - HUC8 or HUC12 average evaporation calculated as 1.05 times the bias-corrected ETo.<br><br>
         
        - filename example "or_gridmet_huc8_summaries_monthly_climo_eto_small_pond_evap_inches.csv"
     
            - non bias-corrected reference ET climatology ("**[MONTH]_EToN**") - HUC8 or HUC12 average gridMET grass reference ET (ETo) climatology.<br><br>

            - bias-corrected reference ET climatology ("**[MONTH]_EToB**") - HUC8 or HUC12 average gridMET grass reference ET (ETo) climatology, bias-corrected with weather station data.<br><br>

            - non bias-corrected ETo-based evaporation climatology ("**[MONTH]_EvpN**") - HUC8 or HUC12 average evaporation climatology, calculated as 1.05 times the non bias-corrected ETo.<br><br>
     
            - bias-corrected ETo-based evaporation climatology ("**[MONTH]_EvpB**") - HUC8 or HUC12 average evaporation climatology, calculated as 1.05 times the bias-corrected ETo.

### 3. Post-processing
Post-processes all individual static, annual, and monthly table/summary exports from steps 1 & 2 above into single tables per year, joins monthly ET Demands output to field summaries, gap-fills missing ET data using climatologies and linear interpolation, calculates volumes and performs soil moisture carry forward and applied water calculations, aggregates field-level data into HUC-level summaries with irrigation status filtering and partitioning of totals for different irrigation source water types (i.e., groundwater and surface water), and builds geopackages summarizing the full timeseries.

- INPUTS<br><br>
Individual field-level irrigation/water use tables (per year) and HUC-level small pond evaporation tables exported during steps 1 & 2 above, ET Demands monthly timeseries (e.g., ETc, Prz, NIWR), and the ET Demands CDL crosswalk table ("OR_unique_cdl_etdemands_crosswalk_model_setup.csv").<br>

- OUTPUTS<br><br>
CSV files with ET spatial summaries for each field or HUC, uniquely identified by the "**OPENET_ID**" attribute for field-level summaries and a "**HUC8_code**" or "**HUC12_code**" attribute for HUC-level summaries, and geopackages containing timeseries data and geometries.<br><br>

    1. Concatenate individual static & annual irrigation/water use summaries (creates one table per year)
        - output filename example "or_field_summaries_water_year_shift_1mo_1985_pre_et_demands.csv"
    2. Join ET Demands data to field summaries
        - output filename example "or_openet_etdemands_monthly_water_year_shift_1mo_1985_pre_gapfill.csv"
    3. Gap-fill EToF using linear interpolation (1 mo) or climatologies (2+ mo)
        - output filename example "or_openet_etdemands_monthly_water_year_shift_1mo_1985_gap_filled.csv" 
            - **NOTE**: This step requires all individual annual tables within the respective gap-filling window to be processed in the previous step (i.e., ET Demands join)
            - Start/End year options for each gap-filling window:
                > 1985-1991<br>
                > 1992-1997<br>
                > 1998-2003<br>
                > 2004-2009<br>
                > 2010-2015<br>
                > 2016-2021 (note: if processing 2022, 2023, 2024, and 2025 extend the end year from 2021)
    4. Soil moisture carry forward and applied water calculations
        - output filename example "or_openet_etdemands_monthly_water_year_shift_1mo_1985_final.csv"
            - Final field-level stats tables/CSVs will be produced during this step
            - **NOTE**: This step requires all individual gap-filled annual tables (1985-2021; 2022, 2023, 2024, and 2025 if updating the database within more recent data) from step 3 above to be prepared so that carry forward calculations are consistent throughout the study period
    5. HUC8/HUC12 aggregations of irrigation/water use summaries
        - output filename example "or_huc8_openet_etdemands_water_year_shift_1mo_srctype_all.csv"
    6. Field-level geopackage preparation
        - output filename "or_field_geopackage_1985_2025.gpkg"
    7. HUC-level geopackage preparation
        - output filename "or_huc_geopackage_1985_2025.gpkg"
            - includes irrigation/water use and small pond evaporation summaries
    8. Visualization tools<br>
        a. HUC8 CUirr/acreage histograms for 2017 & 2021<br><br>
            <center><img src="tables\post_processing\9_visualization\oregon_huc8_histograms_cuirr.png" width="500"/></center><br><br>
        b. HUC8 ETa/ETc and CUirr/NIWR box & whisker plots<br><br>
            <center><img src="tables\post_processing\9_visualization\oregon_et_huc8_box_whisker_plot1.png" width="500"/></center><br><br>
        c. HUC8 CUirr/Applied Water heatmaps & timeseries plots<br><br>
            <center><img src="tables\post_processing\9_visualization\HUC8_Summer Lake (17120005)_volumes_rates.png" width="500"/></center><br><br>
        d. Cuenca & ET Demands ETc/NIWR bar chart intercomparison<br><br>
            <center><img src="tables\post_processing\9_visualization\oregon_cuenca_comparisons_R18_Pasture.png" width="500"/></center><br><br>
        e. Eddy covariance & OpenET Ensemble ETa scatterplot intercomparison<br><br>
            <center><img src="tables\post_processing\9_visualization\ec_vs_ensemble_plot_S2.png" width="300"/></center><br><br>
        f. Monthly cumulative ETa, Prz, and CUirr volume timeseries & distribution plots<br><br>
            <center><img src="docs\Oregon_Statewide_ET_et_cu_cumulative_plot_snippet.jpg" width="500"/></center><br><br>
    9. Database reformatting for field-level GEE App [tool](https://dri-apps.projects.earthengine.app/view/owrd-oregon-etcu-field-summaries)<br><br>
        <center><img src="docs/Oregon_Statewide_ET_data_viz_tool_snippet.jpg" width="800"/></center><br>

--------






