# CHIRPS Precipitation Daily Reanalysis
CHIRPS_COLLECTION = "UCSB-CHC/CHIRPS/V3/DAILY_RNL"
CHIRPS_PRECIP_BAND = "precipitation"

# Sentinel-2 SR
S2_SR_COLLECTION = "COPERNICUS/S2_SR_HARMONIZED"
S2_CLOUD_PROB_COLLECTION = "COPERNICUS/S2_CLOUD_PROBABILITY"
S2_CLOUD_SCORE_PLUS_COLLECTION = "GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED"

# Landsat-8 SR
L8_SR_COLLECTION = "LANDSAT/LC08/C02/T1_L2"

# NASA HLS (Harmonized Landsat Sentinel)
HLS_L30_COLLECTION = "NASA/HLS/HLSL30/v002"  # Landsat OLI
HLS_S30_COLLECTION = "NASA/HLS/HLSS30/v002"  # Sentinel MSI

# MODIS LAI / Fpar
MODIS_LAI_FPAR_COLLECTION = "MODIS/061/MCD15A3H"

# MODIS vegetation indices, burned area, NPP, and vegetation continuous fields
MODIS_VI_COLLECTION = "MODIS/061/MOD13Q1"  # 250 m, 16-day NDVI/EVI
MODIS_BURNED_AREA_COLLECTION = "MODIS/061/MCD64A1"  # 500 m, monthly
MODIS_NPP_COLLECTION = "MODIS/061/MOD17A3HGF"  # 500 m, annual (gap-filled)
MODIS_VCF_COLLECTION = "MODIS/061/MOD44B"  # 250 m, annual

# NASA SMAP L4 Global 3-hourly 9 km soil moisture (model-assimilated)
SMAP_L4_COLLECTION = "NASA/SMAP/SPL4SMGP/008"

# OpenLandMap SM2RAIN-based monthly precipitation climatology (single ee.Image)
SM2RAIN_CLIMATOLOGY_IMAGE = "OpenLandMap/CLM/CLM_PRECIPITATION_SM2RAIN_M/v01"

# NASA Black Marble VIIRS VNP46A2 v002 daily nighttime lights. Supersedes the
# NOAA/VIIRS/001/VNP46A1 / VNP46A2 v001 copies, which stopped updating in Jan 2025.
VIIRS_NTL_COLLECTION = "NASA/VIIRS/002/VNP46A2"

# ESA WorldCover
ESA_WC_COLLECTION = "ESA/WorldCover/v200"

# Copernicus DEM GLO-30 (2024_1) — canonical elevation source for all terrain work.
# COPERNICUS/DEM/GLO30 was deprecated in favor of this dataset.
COPERNICUS_DEM_COLLECTION = "COPERNICUS/DEM/GLO30_2024_1"

# Biodiversity Intactness Index (BII) — sub-Saharan Africa (bii4africa, sat-io)
_BII_ROOT = "projects/earthengine-legacy/assets/projects/sat-io/open-datasets/BII"
BII_1KM_COLLECTION = f"{_BII_ROOT}/BII_1km"
BII_8KM_COLLECTION = f"{_BII_ROOT}/BII_8km"
BII_MASK_ASSET = f"{_BII_ROOT}/BII_Mask"

#################### SPECTRAL-INDEX BAND CONVENTION ##########################
# Awesome Spectral Indices (ASI; Montero et al. 2023, doi:10.1038/s41597-023-02096-0)
# standardized band letters for each logical band_map key. Every *_BAND_MAP below maps
# these same logical keys to a sensor's physical band names, so the generic index
# functions in sensors/indices.py are sensor-agnostic. Documented for cross-tool
# portability (e.g. spyndex/eemont use these letters directly).
ASI_BAND_LETTERS = {
    "blue": "B",
    "green": "G",
    "red": "R",
    "red_edge": "RE1",
    "nir": "N",
    "swir1": "S1",
    "swir2": "S2",
}

#################### SENTINEL-2 ##########################
S2_BANDS = ["B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8", "B8A", "B11", "B12"]
S2_BAND_MAP = {
    "blue": "B2",
    "green": "B3",
    "red": "B4",
    "red_edge": "B5",  # RE1
    "red_edge2": "B6",  # RE2 — enables MTCI/IRECI/S2REP/BAIS2 (Sentinel-2 only)
    "red_edge3": "B7",  # RE3
    "nir": "B8",
    "nir2": "B8A",  # N2 (narrow NIR) — used by BAIS2
    "swir1": "B11",
    "swir2": "B12",
}
S2_SCALE_FACTOR = 0.0001
S2_SCALE = 10
S2_SCL_WATER_CLASS = 6  # Sentinel-2 L2A scene classification

# Sentinel-2 cloud masking parameters
CLOUD_FILTER = 50  # % max CLOUDY_PIXEL_PERCENTAGE per image
# Pixel cloud-mask methods for S2 SR. Cloud Score+ is the default since 0.11.0;
# s2cloudless (+ dark-NIR shadow projection) is kept so older projects reproduce.
S2_CLOUD_MASK_METHODS = ("cloud_score_plus", "s2cloudless")
S2_DEFAULT_CLOUD_MASK = "cloud_score_plus"
# Cloud Score+: scores are 0-1, higher = clearer; a pixel is kept where score >= thresh.
# cs_cdf (score relative to the pixel's own time series) is Google's recommended band;
# 0.60 is Google's suggested default (0.50-0.65 is the usual range).
CS_PLUS_BANDS = ("cs", "cs_cdf")
CS_PLUS_BAND = "cs_cdf"
CS_PLUS_THRESH = 0.60
# s2cloudless
CLD_PRB_THRESH = 40  # % s2cloudless probability threshold
NIR_DRK_THRESH = 0.15  # reflectance threshold for dark (shadow candidate) pixels
CLD_PRJ_DIST_KM = 1.0  # max shadow search distance in km
BUFFER_M = 50  # dilation buffer for cloud+shadow mask in metres
ERODE_RADIUS_M = 40  # erosion radius to denoise speckle in metres
DDT_SCALE_M = 100  # scale for directionalDistanceTransform in metres
MORPH_SCALE_M = 20  # scale for focal morphology ops in metres

#################### HLS ##########################
HLS_SCALE_FACTOR = 0.0001
HLS_ADD_OFFSET = 0.0

HLS_COMMON_BANDS = ["BLUE", "GREEN", "RED", "NIR", "SWIR1", "SWIR2"]
HLS_L30_SOURCE_BANDS = ["B2", "B3", "B4", "B5", "B6", "B7"]
HLS_S30_SOURCE_BANDS = ["B2", "B3", "B4", "B8A", "B11", "B12"]

HLS_BAND_MAP = {
    "blue": "BLUE",
    "green": "GREEN",
    "red": "RED",
    "nir": "NIR",
    "swir1": "SWIR1",
    "swir2": "SWIR2",
}

# HLS Fmask QA controls
HLS_CLOUD_FILTER = 50
HLS_MASK_ADJACENT = True
HLS_MASK_SNOW = True
HLS_MASK_WATER_IN_QA = False  # keep False to use separate spectral water masking
HLS_MASK_MODERATE_AEROSOL = False
HLS_MASK_HIGH_AEROSOL = True

HLS_SCALE = 30

#################### LANDSAT-8 ##########################
L8_BANDS = ["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6", "SR_B7"]
L8_BAND_MAP = {
    "blue": "SR_B2",
    "green": "SR_B3",
    "red": "SR_B4",
    "nir": "SR_B5",
    "swir1": "SR_B6",
    "swir2": "SR_B7",
}

# Landsat Collection 2 Level-2 SR scaling
L8_SCALE_FACTOR = 0.0000275
L8_ADD_OFFSET = -0.2
L8_CLOUD_FILTER = 50  # % max CLOUD_COVER per image
L8_SCALE = 30

#################### LANDSAT 5 / 7 / 9 (C2 L2 SR) ##########################
# All Landsat Collection 2 Level-2 SR share the same scaling, offset, default cloud
# filter, QA_PIXEL/QA_RADSAT cloud masking, and 30 m resolution as Landsat 8.
L9_SR_COLLECTION = "LANDSAT/LC09/C02/T1_L2"  # OLI-2; schema-identical to Landsat 8
L7_SR_COLLECTION = "LANDSAT/LE07/C02/T1_L2"  # ETM+ (SLC-off after 2003-05-31)
L5_SR_COLLECTION = "LANDSAT/LT05/C02/T1_L2"  # TM (archive 1984-2012)

LANDSAT_C2_SCALE_FACTOR = L8_SCALE_FACTOR  # 2.75e-05, shared by all Landsat C2 L2 SR
LANDSAT_C2_ADD_OFFSET = L8_ADD_OFFSET  # -0.2 (non-zero offset!)
LANDSAT_C2_CLOUD_FILTER = L8_CLOUD_FILTER  # 50% max CLOUD_COVER per image
LANDSAT_SCALE = L8_SCALE  # 30 m

# Landsat 9 (OLI) is band-for-band identical to Landsat 8 (OLI).
L9_BANDS = L8_BANDS
L9_BAND_MAP = L8_BAND_MAP

# Landsat 5 (TM) and Landsat 7 (ETM+) share the TM/ETM+ band layout: reflective bands
# numbered 1-5,7 with NO coastal-aerosol band, so every band is SHIFTED down by one
# relative to OLI (TM/ETM+ NIR=SR_B4, Red=SR_B3, SWIR1=SR_B5 vs OLI NIR=SR_B5...).
TM_BANDS = ["SR_B1", "SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B7"]
TM_BAND_MAP = {
    "blue": "SR_B1",
    "green": "SR_B2",
    "red": "SR_B3",
    "nir": "SR_B4",
    "swir1": "SR_B5",
    "swir2": "SR_B7",
}

#################### MODIS LAI/Fpar ##########################
MODIS_LAI_FPAR_BANDS = [
    "Fpar",
    "Lai",
    "FparStdDev",
    "LaiStdDev",
    "FparLai_QC",
    "FparExtra_QC",
]
FPAR_SCALE_FACTOR = 0.01
LAI_SCALE_FACTOR = 0.1
FPAR_STDDEV_SCALE_FACTOR = 0.01
LAI_STDDEV_SCALE_FACTOR = 0.1

#################### MODIS MOD13Q1 Vegetation Indices ##########################
# NDVI/EVI already carry the eetools index band names, so no rename is needed.
MODIS_VI_SCALED_BANDS = [
    "NDVI",
    "EVI",
    "sur_refl_b01",  # red
    "sur_refl_b02",  # nir
    "sur_refl_b03",  # blue
    "sur_refl_b07",  # swir2 (2130 nm)
]
MODIS_VI_QA_BANDS = ["SummaryQA", "DetailedQA"]
MODIS_VI_BANDS = MODIS_VI_SCALED_BANDS + MODIS_VI_QA_BANDS
MODIS_VI_SCALE_FACTOR = 0.0001
# SummaryQA pixel reliability: 0 good, 1 marginal, 2 snow/ice, 3 cloudy (-1 fill).
# Keeping <= 1 retains good + marginal retrievals.
MODIS_VI_MAX_SUMMARY_QA = 1

#################### MODIS MCD64A1 Burned Area ##########################
# BurnDate is the burn day-of-year (1-366); GEE masks it over unburned land.
MODIS_BURNED_AREA_BANDS = ["BurnDate", "Uncertainty", "QA", "FirstDay", "LastDay"]
MODIS_BURN_DATE_BAND = "BurnDate"
MODIS_BURNED_BAND = "burned"  # derived 0/1 flag
# QA bit 0 = land, bit 1 = valid data; both must be set for a usable observation.
MODIS_BURNED_AREA_VALID_QA_BITS = 0b11

#################### MODIS MOD17A3HGF Annual NPP ##########################
MODIS_NPP_BANDS = ["Npp", "Gpp", "Npp_QC"]
MODIS_NPP_SCALED_BANDS = ["Npp", "Gpp"]
MODIS_NPP_SCALE_FACTOR = 0.0001  # -> kg C / m^2 / year
# Upper valid-range limits; values above are fill codes (e.g. Gpp 65534 = water).
MODIS_NPP_VALID_MAX = 32700
MODIS_GPP_VALID_MAX = 30000

#################### MODIS MOD44B Vegetation Continuous Fields ##########################
MODIS_VCF_BANDS = [
    "Percent_Tree_Cover",
    "Percent_NonTree_Vegetation",
    "Percent_NonVegetated",
]
# Cover bands are percentages; 200 = water and 253 = fill are masked out.
MODIS_VCF_VALID_MAX = 100

#################### NASA SMAP L4 Soil Moisture ##########################
# SPL4SMGP is 3-hourly (8 images/day), ~9 km (EASE-Grid 2.0 M09, served in EPSG:4326),
# already in physical units (no scale factor) and masked over open water. It has
# no per-pixel QA band. Volumetric moisture is m^3/m^3; wetness is the fraction
# of saturation (0-1). Surface = 0-5 cm, rootzone = 0-100 cm, profile = surface to
# bedrock.
SMAP_SM_BANDS = [
    "sm_surface",
    "sm_rootzone",
    "sm_profile",
    "sm_surface_wetness",
    "sm_rootzone_wetness",
    "sm_profile_wetness",
]

#################### OpenLandMap SM2RAIN Precipitation Climatology ##########################
# Long-term (2007-2018) mean monthly precipitation in mm/month at 1 km, from an
# ensemble of SM2RAIN-ASCAT, GPM IMERG, WorldClim v2, and CHELSA. One band per
# calendar month (no time series, no scale factor, water not masked).
SM2RAIN_MONTH_BANDS = [
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
]
SM2RAIN_PRECIP_BAND = "precipitation"  # matches CHIRPS_PRECIP_BAND

#################### NASA Black Marble VIIRS VNP46A2 Nighttime Lights ##########################
# Daily, 15 arc-second (~500 m), already in physical units (nW/cm^2/sr; no scale
# factor). The BRDF/lunar-corrected NTL band is masked by GEE where the retrieval
# is poor/cloudy; the gap-filled band fills those pixels from the latest
# high-quality retrieval, whose age in days is Latest_High_Quality_Retrieval.
VIIRS_NTL_BAND = "DNB_BRDF_Corrected_NTL"
VIIRS_NTL_GAP_FILLED_BAND = "Gap_Filled_DNB_BRDF_Corrected_NTL"
VIIRS_NTL_BANDS = [
    VIIRS_NTL_BAND,
    VIIRS_NTL_GAP_FILLED_BAND,
    "Latest_High_Quality_Retrieval",
    "Mandatory_Quality_Flag",
    "Snow_Flag",
    "QF_Cloud_Mask",
]
# Mandatory_Quality_Flag: 0 high-quality persistent, 1 high-quality ephemeral
# (e.g. fires, gas flares), 2 poor quality, 255 fill. <= 1 keeps both high-quality
# classes.
VIIRS_NTL_MAX_QUALITY_FLAG = 1

#################### VIIRS VNP64A1 Burned Area ##########################
# 500 m monthly, 2012-03 to 2026-09 (metadata check 2026-12-04).
# Probe 2026-12-04: Burn_Date is masked over unburned land, and QA shares
# MCD64A1 bits 0 (land) and 1 (valid), so MODIS_BURNED_AREA_VALID_QA_BITS applies.
VIIRS_BURNED_AREA_COLLECTION = "NASA/VIIRS/002/VNP64A1"
VIIRS_BURN_DATE_BAND = "Burn_Date"
VIIRS_BURNED_AREA_BANDS = [
    VIIRS_BURN_DATE_BAND,
    "Burn_Date_Uncertainty",
    "QA",
    "First_Day",
    "Last_Day",
]

#################### ESA WorldCover ##########################
ESA_BAND = "Map"
# WorldCover v200 class codes -> clean lowercase names, for area-by-class summaries.
ESA_CLASS_MAP = {
    "tree_cover": 10,
    "shrubland": 20,
    "grassland": 30,
    "cropland": 40,
    "built_up": 50,
    "bare_sparse_vegetation": 60,
    "snow_ice": 70,
    "permanent_water_bodies": 80,
    "herbaceous_wetland": 90,
    "mangroves": 95,
    "moss_lichen": 100,
}

#################### Copernicus DEM GLO-30 ##########################
# Canonical elevation datasource for all Earth Engine terrain work. The GLO30
# product is a tiled ImageCollection of a Digital Surface Model; its source
# elevation band is "DEM" (metres above the EGM2008 geoid). It is mosaicked and
# pinned to its native projection before terrain analysis, and the elevation band
# is renamed to "elevation" so it can be passed directly to ee.Terrain.
COPERNICUS_DEM_BAND = "DEM"
ELEVATION_BAND = "elevation"
# Bands produced by ee.Terrain.products on the elevation image (elevation retained).
TERRAIN_BANDS = ["elevation", "slope", "aspect", "hillshade"]

#################### Biodiversity Intactness Index (BII) ##########################
# Per-resolution band order as the asset ingests (drives the toBands() rename).
# The 1km and 8km collections order their bands differently.
BII_1KM_BANDS = [
    "Land Use",
    "Land Use Intensity",
    "BII All",
    "BII Amphibians",
    "BII Birds",
    "BII Forbs",
    "BII Graminoids",
    "BII Mammals",
    "BII All Plants",
    "BII Reptiles",
    "BII Trees",
    "BII All Vertebrates",
]
BII_8KM_BANDS = [
    "BII All",
    "BII Amphibians",
    "BII Birds",
    "BII Forbs",
    "BII Graminoids",
    "BII Mammals",
    "BII All Plants",
    "BII Reptiles",
    "BII Trees",
    "BII All Vertebrates",
    "Land Use",
    "Land Use Intensity",
]
# The per-taxon BII bands (proportion of intact populations, 0-1).
BII_TAXON_BANDS = [
    "BII All",
    "BII Amphibians",
    "BII Birds",
    "BII Forbs",
    "BII Graminoids",
    "BII Mammals",
    "BII All Plants",
    "BII Reptiles",
    "BII Trees",
    "BII All Vertebrates",
]
BII_LAND_USE_BAND = "Land Use"
BII_LAND_USE_INTENSITY_BAND = "Land Use Intensity"
# Output band order after preprocessing: taxon BII bands then the land-use bands.
BII_PROCESSED_BANDS = BII_TAXON_BANDS + [
    BII_LAND_USE_BAND,
    BII_LAND_USE_INTENSITY_BAND,
]
# Land Use classes excluded from the Land Use Intensity mask (per the source script).
BII_EXCLUDED_LAND_USE_CLASSES = [2, 5]

#################### Hansen Global Forest Change ##########################
# Single static multiband ee.Image (Landsat-derived forest extent/change), 30.92 m.
HANSEN_GFC_COLLECTION = "UMD/hansen/global_forest_change_2025_v1_13"
HANSEN_TREECOVER_BAND = "treecover2000"  # canopy cover % for year 2000 (0-100)
HANSEN_LOSS_BAND = "loss"  # binary stand-replacement loss over the study period
HANSEN_GAIN_BAND = "gain"  # binary non-forest -> forest gain (2000-2012 only)
HANSEN_LOSSYEAR_BAND = "lossyear"  # year of loss, encoded 1-25 (see epoch below)
# Default canopy-cover % threshold defining "forest" when masking loss products.
HANSEN_TREE_COVER_THRESHOLD = 10
# lossyear encodes 1-25 for 2001-2025; absolute year = HANSEN_LOSSYEAR_EPOCH + value.
HANSEN_LOSSYEAR_EPOCH = 2000
HANSEN_LOSSYEAR_MAX = 25  # highest lossyear code in v1.13 (-> 2025)

#################### iSDA Africa Total Soil Carbon ##########################
# Single static multiband ee.Image (30m, Africa-only). "mean_0_20"/"mean_20_50" are
# predicted total carbon at 0-20cm/20-50cm depth; "stdev_*" are the paired uncertainty
# bands. Baseline assessments use the topsoil (0-20cm) mean band.
ISDA_CARBON_COLLECTION = "ISDASOIL/Africa/v1/carbon_total"
ISDA_CARBON_TOPSOIL_BAND = "mean_0_20"

#################### Meta/WRI 1m Global Canopy Height ##########################
# Tiled ee.ImageCollection (sat-io); mosaic() for wall-to-wall coverage. Single band,
# canopy height in whole metres (confirmed via .first().bandNames() -- undocumented in
# the catalog entry). Fused 2009-2020 baseline (~80% 2018-2020 imagery), not a dated
# annual layer -- do not difference against another epoch to infer change.
META_CANOPY_HEIGHT_COLLECTION = (
    "projects/sat-io/open-datasets/facebook/meta-canopy-height"
)
META_CANOPY_HEIGHT_BAND = "cover_code"
META_CANOPY_HEIGHT_VERSION = "v1 (fused 2009-2020 baseline)"
META_CANOPY_HEIGHT_LICENCE = "CC BY 4.0"
# Other canopy height assets (e.g. Meta/WRI CHMv2 per-project clips, uploaded as
# single images with band canopy_height, EPSG:3857 ~1.19 m) are passed explicitly as
# get_canopy_height(asset=...). Their register row is read from these asset properties.
CANOPY_HEIGHT_ASSET_VERSION_PROPERTY = "version"
CANOPY_HEIGHT_ASSET_LICENCE_PROPERTY = "license"
CANOPY_HEIGHT_ASSET_DATES_PROPERTY = "acq_dates"
# ETH Global Canopy Height 2020, 10 m (Lang et al. 2023; community assets, checked
# 2026-11-13): one image each for height and its standard deviation, band b1, integer
# metres, no-data 255 (built-up, snow/ice, permanent water). CC BY 4.0.
ETH_CANOPY_HEIGHT_2020 = "users/nlang/ETH_GlobalCanopyHeight_2020_10m_v1"
ETH_CANOPY_HEIGHT_SD_2020 = "users/nlang/ETH_GlobalCanopyHeightSD_2020_10m_v1"
ETH_CANOPY_HEIGHT_NODATA = 255
# GLAD Global Forest Canopy Height 2019, 30 m (Potapov et al., RSE 2020/2021): 7 regional
# tiles, band b1. 0-60 = height in m; 101 water, 102 snow/ice, 103 no data. (The GLAD
# page's EE section also says "no data = 0"; 0 is kept as 0 m / non-forest here.) The
# model saturates above ~30 m.
GLAD_CANOPY_HEIGHT_2019 = "projects/sat-io/open-datasets/GLAD/GEDI_V27"
GLAD_CANOPY_HEIGHT_MAX_M = 60
CANOPY_HEIGHT_SOURCE_BAND = "b1"
# GLAD GLCLU2020 forest height (Potapov et al. 2022, CC BY 4.0). Checked
# 2026-12-04: single images, band b1, uint8 metres, values 0 or 3–~30.
# Zero denotes below 3 m, non-forest or water. There is no no-data code.
GLAD_FOREST_HEIGHT_2000 = "projects/glad/GLCLU2020/Forest_height_2000"
GLAD_FOREST_HEIGHT_2020 = "projects/glad/GLCLU2020/Forest_height_2020"
# ECHOSAT annual canopy height 2018-2024, 10 m (AI4Forest; arXiv 2602.21421; data
# CC BY 4.0 per the repo README, read 2026-11-14). 643 tiles on an aggregated
# Sentinel-2 MGRS grid (ECHOSAT_T<zone><band>, e.g. T37M), native UTM. 7 int16 bands
# b1..b7 = 2018..2024 in CENTIMETRES ("7 bands/years of canopy height in centimeters",
# echosat.uni-muenster.de). The band->year order is not published. It was checked
# 2026-11-15 against Hansen loss years in the Mau forest: the height drop for loss
# year Y falls at band Y-2017 (2021 -> b4, 2022 -> b5, 2023 -> b6). The asset has no
# no-data or water mask: open water reads ~2.5-5.8 m (Lake Victoria, Naivasha, Indian
# Ocean), so get_echosat masks ESA WorldCover water (class 80) by default.
ECHOSAT_COLLECTION = "projects/ai4forest/assets/echosat"
ECHOSAT_YEARS: tuple[int, ...] = (2018, 2019, 2020, 2021, 2022, 2023, 2024)
ECHOSAT_SOURCE_BANDS: tuple[str, ...] = ("b1", "b2", "b3", "b4", "b5", "b6", "b7")
ECHOSAT_SCALE_FACTOR = 0.01  # cm -> m
ECHOSAT_SCALE_M = 10
ECHOSAT_BAND_TEMPLATE = "canopy_height_{year}"
ESA_WC_WATER_CLASS = ESA_CLASS_MAP["permanent_water_bodies"]
# Woody fraction from a CHM (woody_fraction_from_chm): share of each output pixel
# covered by canopy >= h m, per height threshold. Bands woody_frac_h<label>, with
# label "2" for 2 m and "2p5" for 2.5 m, plus chm_valid_frac.
WOODY_FRACTION_HEIGHTS_M: tuple[float, ...] = (2, 3, 5)
WOODY_FRACTION_BAND_PREFIX = "woody_frac_h"
CHM_VALID_FRACTION_BAND = "chm_valid_frac"
WOODY_FRACTION_SCALE_M = 10
# reduceResolution's default maxPixels is 64, but 10 m from 1 m needs 100 inputs per
# output pixel (more where the 1 m grid is misaligned), so the default here is 256.
WOODY_FRACTION_MAX_PIXELS = 256

#################### SENTINEL-1 SAR GRD ##########################
# C-band dual-pol Ground Range Detected, log-scaled to dB. Heterogeneous time
# series (mixed polarizations / modes / resolutions / orbit passes), so the
# collection builder always filters to a homogeneous set before use. No spectral
# indices (SAR backscatter, not reflectance); speckle filtering is not applied by
# the source and is added here.
S1_GRD_COLLECTION = "COPERNICUS/S1_GRD"
# Common IW land configuration: dual cross-pol VV+VH. Cross-pol (VH) is the most
# informative for vegetation/water discrimination.
S1_DEFAULT_POLARIZATIONS = ["VV", "VH"]
S1_ANGLE_BAND = "angle"  # incidence angle to the ellipsoid, degrees
S1_HEADING_PROPERTY = "platformHeading"
S1_RELATIVE_ORBIT_PROPERTY = "relativeOrbitNumber_start"
S1_ORBIT_PASS_PROPERTY = "orbitProperties_pass"
S1_DEFAULT_INSTRUMENT_MODE = "IW"  # Interferometric Wide — the standard land mode
# ASCENDING and DESCENDING look geometries differ and must never be mixed in a
# time series; the builder pins one pass (override per analysis).
S1_DEFAULT_ORBIT_PASS = "DESCENDING"
# Scene-edge pixels carry very low backscatter (terrain-correction border noise);
# pixels below this dB value are masked.
S1_EDGE_THRESHOLD_DB = -30.0
# Focal-median speckle-filter neighbourhood radius (median is unbiased in dB).
S1_SPECKLE_RADIUS_M = 50
S1_SCALE = 10
# Timescan: per-pixel temporal statistics over a (seasonal) VV+VH stack. Each input
# band is reduced with every statistic, giving "<band>_<stat>" output bands.
# VVVH_ratio / VVVH_ND_ratio are per-image VV/VH and (VV-VH)/(VV+VH) in linear power.
S1_TIMESCAN_INPUT_BANDS = ["VV", "VH", "VVVH_ratio", "VVVH_ND_ratio"]
S1_TIMESCAN_STATS = ["min", "max", "mean", "stdDev", "median"]
# Full timescan band set and order (matches the GEE book A3.2 mangrove timescans):
# the per-band statistics, then median VV-vs-VH comparisons (dB), then the
# coefficients of variation (linear power) and their normalized difference.
S1_TIMESCAN_BANDS = [
    f"{band}_{stat}" for band in S1_TIMESCAN_INPUT_BANDS for stat in S1_TIMESCAN_STATS
] + [
    "VV_median_VH_median_nat",  # VV_median - VH_median (dB)
    "VV_median_VH_median_db",  # VV_median / VH_median (dB)
    "VV_CV",  # stdDev / mean of VV in linear power
    "VH_CV",  # stdDev / mean of VH in linear power
    "NDCV",  # (VV_CV - VH_CV) / (VV_CV + VH_CV)
]

#################### OPERA DSWx (Dynamic Surface Water Extent) ##########################
# Pre-classified surface-water products (no spectral indexing). Shared
# WTR/BWTR/CONF/DIAG band schema on a 30 m MGRS grid; HLS (optical) and S1 (radar)
# differ in their invalid/mask class codes — see the per-product valid-max below.
DSWX_HLS_COLLECTION = "OPERA/DSWX/L3_V1/HLS"  # optical (Harmonized Landsat/Sentinel-2)
DSWX_S1_COLLECTION = "OPERA/DSWX/L3_V1/S1"  # radar (Sentinel-1), cloud-independent
DSWX_WTR_BAND = "WTR_Water_classification"  # primary water classification
DSWX_BWTR_BAND = "BWTR_Binary_water"  # binary water (1) / not-water (0)
DSWX_CONF_BAND = "CONF_Confidence"
DSWX_DIAG_BAND = "DIAG_diagnostic"
# Shared water-class codes.
DSWX_OPEN_WATER = 1
DSWX_PARTIAL_SURFACE_WATER = 2  # HLS only — subpixel inundation (wetlands/coastline)
DSWX_INUNDATED_VEGETATION = 3  # S1 only — high dual-pol ratio + wetland land cover
# First invalid class code per product; pixels with WTR >= this are sensor masks,
# not water. HLS: 252 snow / 253 cloud / 254 ocean. S1: 250 HAND / 251
# layover-shadow / 254 ocean (the catalog sample code wrongly reuses 252 for S1).
DSWX_HLS_VALID_MAX = 252
DSWX_S1_VALID_MAX = 250
DSWX_SCALE = 30

#################### DYNAMIC WORLD (near-real-time LULC) ##########################
# Per-Sentinel-2-acquisition 10 m LULC: nine class-probability bands (sum to 1 per pixel)
# plus a `label` argmax band (integer class code 0-8). Time series; cloud masking is built
# in (no extra mask needed). The per-acquisition `label` is unstable — composite the
# probability bands for stable LULC / landscape metrics rather than using a single label.
DW_COLLECTION = "GOOGLE/DYNAMICWORLD/V1"
DW_LABEL_BAND = "label"
# Probability bands, ordered so list index == the `label` integer code for that class.
DW_PROBABILITY_BANDS = [
    "water",
    "trees",
    "grass",
    "flooded_vegetation",
    "crops",
    "shrub_and_scrub",
    "built",
    "bare",
    "snow_and_ice",
]
# `label` integer code -> class name (argmax of the probability bands).
DW_CLASSES = {
    0: "water",
    1: "trees",
    2: "grass",
    3: "flooded_vegetation",
    4: "crops",
    5: "shrub_and_scrub",
    6: "built",
    7: "bare",
    8: "snow_and_ice",
}
DW_SCALE = 10

#################### GOOGLE SATELLITE EMBEDDING V1 (AlphaEarth Foundations) ##########################
# Annual, analysis-ready 10 m embeddings: each pixel is a 64-D unit-length vector
# (bands A00-A63) summarizing one calendar year of multi-sensor (optical+radar+LiDAR)
# surface trajectories, from the AlphaEarth Foundations model (Brown et al. 2025). A
# foundation-model OUTPUT, not spectral data: NO scale factor, cloud masking, or
# spectral indexing. The 64 bands are ONE coordinate — use them together; never compute
# per-band indices or select a subset for analysis (only for RGB visualization). Vectors
# are unit-length (no normalization); the space is consistent across years, so the dot
# product of two years' vectors is their cosine similarity (change detection). Each image
# is in its LOCAL UTM zone (UTM_ZONE property) — handle CRS for multi-zone AOIs; annual
# cadence (system:time_start = Jan 1). CC-BY-4.0 with REQUIRED attribution to Google +
# Google DeepMind. Pin DATASET_VERSION + MODEL_VERSION for reproducible deliverables.
SATELLITE_EMBEDDING_COLLECTION = "GOOGLE/SATELLITE_EMBEDDING/V1/ANNUAL"
# The 64 embedding axes, named A00..A63 (zero-padded two digits).
SATELLITE_EMBEDDING_BANDS = [f"A{i:02d}" for i in range(64)]
SATELLITE_EMBEDDING_SCALE = 10

#################### WDPA (World Database on Protected Areas) ##########################
# Vector FeatureCollection of protected-area polygons (UNEP-WCMC / IUCN), updated monthly.
# `current` always resolves to the newest monthly release; pin a YYYYMM snapshot
# (e.g. "WCMC/WDPA/202606/polygons") for reproducible analysis.
# LICENSE: No Commercial Use without prior written UNEP-WCMC permission (commercial =
# any for-profit OR revenue-generating use, incl. by non-profits), and attribution is
# mandatory — flag for any paid/client deliverable.
WDPA_POLYGONS_COLLECTION = "WCMC/WDPA/current/polygons"
WDPA_COUNTRY_FIELD = "ISO3"  # ISO 3166-3 alpha-3 country code (e.g. "BWA", "KEN")
WDPA_ID_FIELD = (
    "SITE_ID"  # whole-site id in the live `current` asset (= WDPAID in older
)
# WDPA releases); SITE_PID is the per-parcel id (= the former WDPA_PID).
WDPA_GIS_AREA_FIELD = (
    "GIS_AREA"  # km^2, Mollweide-computed — use for area, NOT REP_AREA
)

#################### LANDTRENDR (temporal segmentation) ##########################
# LandTrendr runs on ONE annual image per year (medoid composite), band 1 = a
# loss-positive segmentation index, subsequent bands fit-to-vertices (FTV). All sensors
# are harmonized to a common band naming and the OLI family (L8/L9) is brought onto the
# TM/ETM+ (L5/L7) reflectance baseline before indexing.
LANDTRENDR_COMMON_BANDS = HLS_COMMON_BANDS  # BLUE, GREEN, RED, NIR, SWIR1, SWIR2

# Roy et al. 2016 OLI -> ETM+ harmonization, per common band (BLUE,GREEN,RED,NIR,SWIR1,
# SWIR2), replicated from the emaprlab LandTrendr.js `harmonizationRoy`. Applied in C2
# reflectance space as:  etm = (oli - intercept) / slope.
ROY_OLI_TO_ETM_SLOPES = [0.9785, 0.9542, 0.9825, 1.0073, 1.0171, 0.9949]
ROY_OLI_TO_ETM_INTERCEPTS = [
    -0.0095,
    -0.0016,
    -0.0022,
    -0.0021,
    -0.0030,
    0.0029,
]

# The 8 LandTrendr run parameters (Kennedy et al. 2010). `timeSeries` is attached at run
# time. Tune per landscape; these are sensible disturbance-mapping defaults.
LANDTRENDR_DEFAULT_RUN_PARAMS = {
    "maxSegments": 6,
    "spikeThreshold": 0.9,
    "vertexCountOvershoot": 3,
    "preventOneYearRecovery": True,
    "recoveryThreshold": 0.25,
    "pvalThreshold": 0.05,
    "bestModelProportion": 0.75,
    "minObservationsNeeded": 6,
}

# Per-sensor config the annual builder iterates over: (collection ID, reflective bands,
# is_oli). OLI sensors are Roy-harmonized; TM/ETM+ are the baseline.
LANDTRENDR_SENSORS = {
    "L5": (L5_SR_COLLECTION, TM_BANDS, False),
    "L7": (L7_SR_COLLECTION, TM_BANDS, False),
    "L8": (L8_SR_COLLECTION, L8_BANDS, True),
    "L9": (L9_SR_COLLECTION, L9_BANDS, True),
}


# Logical band-map keys -> LandTrendr common band names, so ANY INDEX_REGISTRY index can be
# computed on a common-band medoid composite via the generic index registry. There are no
# red-edge keys (Landsat has no red edge), so red-edge indices (NDRE, CIred_edge, MTCI, ...)
# are correctly reported as non-computable for LandTrendr rather than silently mis-banded.
LANDTRENDR_BAND_MAP = {
    "blue": "BLUE",
    "green": "GREEN",
    "red": "RED",
    "nir": "NIR",
    "swir1": "SWIR1",
    "swir2": "SWIR2",
}

# Disturbance orientation per segmentation index. LandTrendr requires the segmentation band
# to be LOSS-POSITIVE (disturbance = a rising edge). Greenness/moisture indices fall with
# degradation, so they are multiplied by -1 (the default); bare-soil / burned-area indices
# rise with degradation, so they are used as-is (+1). Indices not listed here fall back to
# LANDTRENDR_DEFAULT_DIST_DIR.
LANDTRENDR_DEFAULT_DIST_DIR = -1
LANDTRENDR_DIST_DIR = {
    "BSI": 1,
    "MBI": 1,
    "EMBI": 1,
    "DBSI": 1,
    "NDBI": 1,
    "UI": 1,
    "BAI": 1,
    "BAIS2": 1,
}

# Property carrying the segmentation index's dist_dir from the collection to the LandTrendr
# output, so the output parsers restore natural sign without the caller passing it.
LANDTRENDR_DIST_DIR_PROPERTY = "dist_dir"

# Internal FTV band name build_landtrendr_collection always adds (a duplicate of the
# segmentation index, natural-signed) so get_fitted_stack(index=None) can recover the
# segmentation index's own DENSE annual fitted trajectory via the FTV mechanism, instead of
# the raw "LandTrendr" band's fitted-value row -- which is only populated for years a given
# pixel had a valid (unmasked) input observation, and is therefore genuinely ragged
# (per-pixel-variable column count) rather than a fixed-length array matching the requested
# year range.
LANDTRENDR_SEGMENTATION_SELF_BAND = "segmentation_self"

#################### Baseline Assessment (workflows.run_baseline_assessment) ####
# Layer keys used by build_baseline_layers / export_baseline_layers, in canonical order.
BASELINE_LAYER_NAMES = [
    "dem",
    "slope",
    "hillshade",
    "canopy_height",
    "land_cover",
    "soil_carbon",
    "bii_all",
    "forest_2000",
    "forest_loss",
]
# Continuous (non-categorical) layers combined into one stack for per-site
# mean/median/min/max/stdDev summaries. land_cover is summarized separately by
# class area (see ESA_CLASS_MAP); forest_2000/forest_loss are left out of the
# continuous summary, matching the source TGBS_Kwale baseline notebook.
BASELINE_CONTINUOUS_LAYERS = [
    "dem",
    "slope",
    "hillshade",
    "canopy_height",
    "soil_carbon",
    "bii_all",
]
# Legacy (pre-0.7.1) uniform 30 m export scales, including canopy_height
# downsampled from its native 1m. The default is now each registry export_scale_m
# (BASELINE_LAYER_METADATA); pass this as scale_dict for the old behaviour.
DEFAULT_BASELINE_EXPORT_SCALE = {name: 30 for name in BASELINE_LAYER_NAMES}

#################### IMAGE TEXTURE (sensors/texture.py) ##########################
# Metric suffixes ee.Image.glcmTexture emits (output band = <band>_<metric>).
GLCM_METRICS = (
    "asm",
    "contrast",
    "corr",
    "var",
    "idm",
    "savg",
    "svar",
    "sent",
    "ent",
    "dvar",
    "dent",
    "imcorr1",
    "imcorr2",
    "diss",
    "inertia",
    "shade",
    "prom",
)
# Emitted by glcmTexture but always 0 ("not computed" per the API doc; confirmed 2026-10-14).
GLCM_UNCOMPUTED_METRICS = ("maxcorr",)
# Same quantity (bit-identical in GEE); never request both.
GLCM_EQUIVALENT_METRICS = (("contrast", "inertia"),)
DEFAULT_GLCM_METRICS = ("idm", "ent")  # homogeneity + entropy (Silveira et al. 2026)
# ent1 = first-order (histogram) entropy, distinct from the GLCM "ent".
FIRST_ORDER_STATS = ("mean", "sd", "ent1")

# Hall-Beyer 2017 / Silveira et al. 2026: bit depth barely matters (r 0.90-1.00); keep >= ~24
# levels; beyond 128 only compute cost rises. 256 = 8-bit -> toUint8.
TEXTURE_QUANT_LEVELS = 256
TEXTURE_MIN_QUANT_LEVELS = 24
TEXTURE_MAX_QUANT_LEVELS = 256

# FIXED stretch ranges shared by every site/date (quantization must not be per-image).
# Callers may override per band via value_ranges.
TEXTURE_VALUE_RANGES: dict[str, tuple[float, float]] = {
    "NDVI": (0.0, 1.0),
    "EVI": (0.0, 1.0),
    "SAVI": (0.0, 1.0),
    "MSAVI2": (0.0, 1.0),
    "kNDVI": (0.0, 1.0),
    "VV": (
        -25.0,
        0.0,
    ),  # dB; provisional -- not yet checked against East African histograms
    "VH": (-30.0, -5.0),  # dB; provisional
}

TEXTURE_MAX_RADIUS = 50  # 101x101 px, the largest window Silveira et al. tested

#################### OTSU THRESHOLDING ##########################
# Adaptive (per-scene) thresholds for bimodal bands such as NDWI/MNDWI or SAR dB
# (see thresholding.py). Edge-based Otsu samples only pixels near Canny edges so
# both classes are roughly balanced in the histogram (Donchyts et al. 2016).
OTSU_HISTOGRAM_BUCKETS = 100
CANNY_THRESHOLD = 0.9  # gradient magnitude threshold for CannyEdgeDetector
CANNY_SIGMA = 1.0  # Gaussian smoothing sigma (pixels) before edge detection

#################### ZONAL STATISTICS ##########################
# Site-level zonal functions take `scale` with no default: the caller chooses the
# accuracy/EECU trade-off. A region covering fewer than this many pixels at the
# chosen scale triggers a warning, because its statistics then come mostly from
# outside the region (e.g. a 6 ha site inside one 5566 m CHIRPS pixel).
DEFAULT_MIN_PIXELS_PER_REGION = 4
REGION_AREA_MAX_ERROR_M = 1  # maxError (m) for the geometry.area() size check
# maxError (m) for the bounding box used to filter collections over a set of regions.
# Regions given as planar polygons in a projected CRS (e.g. UTM site windows) need a
# non-zero margin, or EE fails with "Geometry.bounds: ... specify a non-zero error margin".
REGION_BOUNDS_MAX_ERROR_M = 1

#################### GLOBAL DEFAULTS ##########################
SIGMA = 0.15  # default kNDVI sigma

DEFAULT_MAX_PIXELS = 1e13
DEFAULT_CRS = "EPSG:4326"

#################### COMPOSITING (eetools.compositing) ##########################
# Optional per-pixel band: number of unmasked (clear, valid) observations behind a
# composite, counted on the first requested band. uint16, never rescaled on export.
CLEAR_COUNT_BAND = "clear_count"
# Optional per-pixel observation-timing bands (build_period_stack qa_layers "doy"): the
# median, earliest and latest day of the clear observations behind a composite, counted
# from 1 January of the period's start year (1 = 1 January; a window that crosses a
# year end continues past 365/366, so values stay monotonic). Never rescaled on export.
OBS_DOY_BAND = "obs_doy"
OBS_DOY_BANDS: tuple[str, ...] = (
    f"{OBS_DOY_BAND}_median",
    f"{OBS_DOY_BAND}_min",
    f"{OBS_DOY_BAND}_max",
)
# Optional per-pixel gap band (qa_layers "gap"): the longest interval in days between
# consecutive clear observations, bounded by the window's start and end (FORCE's
# clear-sky-observation gap statistic); the window length where there is none.
OBS_GAP_BAND = "obs_gap_max"
# Per-pixel QA layers the composite builders can add, in output order after the bands.
COMPOSITE_QA_LAYERS: tuple[str, ...] = ("clear_count", "doy", "gap")
# Image properties collection_lineage records per scene by default (sensor-agnostic);
# add sensor fields such as CLOUDY_PIXEL_PERCENTAGE or MGRS_TILE per call.
LINEAGE_PROPERTIES: tuple[str, ...] = ("system:index", "system:time_start")
LINEAGE_MAX_SCENES = 5000  # per period; more raises (summarise instead)

#################### CLOUD STORAGE EXPORTS (eetools.io) ##########################
# Per-dtype no-data value for GCS image exports. -9999 is a valid value in an int16
# stack scaled by 10,000 (-0.9999), so int16 uses the type minimum instead. uint8 (RGB
# quick-looks) uses 0; uint16 (counts, where 0 is valid) uses the type maximum.
GCS_EXPORT_DTYPES: tuple[str, ...] = ("int16", "uint8", "uint16", "float32")
GCS_EXPORT_NODATA: dict[str, float] = {
    "int16": -32768,
    "uint8": 0,
    "uint16": 65535,
    "float32": -9999,
}
# GCS exports default to a lower pixel cap than Drive (DEFAULT_MAX_PIXELS): a per-site
# window that trips 1e10 is almost certainly a wrong scale or region.
GCS_EXPORT_MAX_PIXELS = 1e10
GCS_TABLE_FORMATS: dict[str, str] = {
    "CSV": "csv",
    "GeoJSON": "geojson",
    "SHP": "shp",
    "KML": "kml",
}
# EE splits large image exports into tiles named <prefix>-<row>-<col>.tif, with 10-digit
# zero-padded pixel offsets; the first shard is always this suffix.
GCS_FIRST_SHARD_SUFFIX = "-0000000000-0000000000"
# Per-site composite stacks (export_composites_per_site) and their JSON band manifest.
# region ids and product names are restricted (not sanitised) so object names stay
# predictable and a hyphen can never be confused with EE's shard suffix.
SITE_EXPORT_NAME_PATTERN = r"[A-Za-z0-9_]+"
SITE_EXPORT_DTYPES: tuple[str, ...] = ("int16", "float32")
SITE_EXPORT_DTYPE_BYTES: dict[str, int] = {"int16": 2, "float32": 4}
SITE_EXPORT_SCALE_FACTOR = 10000  # stored = round(physical * 10000) for int16 stacks
# Bands stored unscaled (scale_factor 1), as exact names or fnmatch patterns: the bare
# clear_count band, <metric>_<period> names and toBands() "<i>_clear_count" prefixes;
# likewise the observation-timing bands (obs_doy_median_<period>, <i>_obs_doy_min,
# obs_gap_max_<period>, ...),
# which would overflow int16 if scaled. Adding patterns only changes the entries of
# bands that match them, so manifests (and params_hash) of other stacks are unchanged.
SITE_EXPORT_UNSCALED_BANDS: tuple[str, ...] = (
    CLEAR_COUNT_BAND,
    f"{CLEAR_COUNT_BAND}_*",
    f"*_{CLEAR_COUNT_BAND}",
    f"{OBS_DOY_BAND}_*",
    f"*_{OBS_DOY_BAND}_*",
    OBS_GAP_BAND,
    f"{OBS_GAP_BAND}_*",
    f"*_{OBS_GAP_BAND}",
)
SITE_EXPORT_WARN_BYTES = 1e9  # warn above ~1 GB (bands x pixels x bytes) per file
# Grid snapping: a bounds edge within this many pixels of a grid line counts as on it.
# Grid-aligned windows round-tripped through EPSG:4326 (EE table storage) come back
# ~1e-10 px off (523229.9999999997 for 523230); without the tolerance floor() would
# move the origin a whole pixel and add a sliver column.
GRID_SNAP_TOLERANCE_PX = 1e-6
# The per-site export region is the snapped pixel rectangle shrunk by this fraction of
# a pixel, so EE covers exactly the grid's pixels and the tif matches the manifest.
GRID_REGION_INSET_PX = 0.25
# Bump on any breaking change to the manifest shape; consumers refuse unknown versions.
MANIFEST_VERSION = 1
# EE operation states (ee.data.getOperation metadata.state) of a per-site export whose
# manifest exists without its tif. Dead tasks are resubmitted; a task that succeeded
# without leaving a tif is an error; anything else (PENDING, RUNNING, unknown or
# expired history) stays pending.
EE_TASK_DEAD_STATES: tuple[str, ...] = ("FAILED", "CANCELLING", "CANCELLED")
EE_TASK_SUCCEEDED_STATE = "SUCCEEDED"
# Band-entry keys eetools owns; band_meta may not override them.
MANIFEST_RESERVED_BAND_KEYS: tuple[str, ...] = (
    "index",
    "name",
    "scale_factor",
    "offset",
)
# EE batch task descriptions: at most 100 characters from this set.
EE_DESCRIPTION_MAX_LENGTH = 100
EE_DESCRIPTION_ALLOWED_CHARS = r"A-Za-z0-9.,:;_\-"
# Cloud Storage object-name characters kept by the prefix sanitiser ("/" = folders).
GCS_PREFIX_ALLOWED_CHARS = r"A-Za-z0-9._\-/"

# Representative wet/dry season month ranges for tropical East-African sites.
# Format: (start_month, end_month) inclusive; pass directly to build_seasonal_composites.
# Override per AOI and region — these are illustrative defaults, not universal.
SEASON_WET: tuple[int, int] = (3, 5)  # Mar–May  (long rains)
SEASON_DRY: tuple[int, int] = (7, 10)  # Jul–Oct  (boreal dry)

#################### CHIRPS v3 PENTAD ##########################
# Same band name as the daily product, but units are mm per pentad (72 pentads/year).
# Sums over a year or more equal the daily product to < 0.0001 mm (checked 2026-11-05),
# so annual / multi-year totals request the pentad cadence at ~5x fewer image reads.
# There is NO CHIRPS V3 monthly collection.
CHIRPS_PENTAD_COLLECTION = "UCSB-CHC/CHIRPS/V3/PENTAD"
CHIRPS_CADENCE_COLLECTIONS = {
    "daily": CHIRPS_COLLECTION,
    "pentad": CHIRPS_PENTAD_COLLECTION,
}
CHIRPS_NATIVE_SCALE_M = 5566
# Daily CHIRPS versions for side-by-side rainfall tables (never mixed in one series:
# v3's undercatch correction shifts rain thresholds). IDs and extents checked in the EE
# catalog 2026-11-13: all three are mm/day, 5566 m, 1981-01-01 to present.
CHIRPS_V2_COLLECTION = "UCSB-CHG/CHIRPS/DAILY"
CHIRPS_V3_SAT_COLLECTION = "UCSB-CHC/CHIRPS/V3/DAILY_SAT"
CHIRPS_DAILY_VERSIONS: dict[str, str] = {
    "v2": CHIRPS_V2_COLLECTION,
    "v3_rnl": CHIRPS_COLLECTION,
    "v3_sat": CHIRPS_V3_SAT_COLLECTION,
}
CHIRPS_DAILY_TABLE_COLUMNS: tuple[str, ...] = (
    "date",
    "region_id",
    "ppt_mm",
    "chirps_version",
)
# Fixed normal window for rainfall climatologies (inclusive years).
CLIMATOLOGY_START_YEAR = 1991
CLIMATOLOGY_END_YEAR = 2020

#################### TerraClimate (IDAHO_EPSCOR/TERRACLIMATE) ##########################
# Monthly ~4.6 km climate and water balance. Scales differ PER BAND: def/pet/tmmn/tmmx
# are stored x10, but `pr` is NOT scaled (checked 2026-11-05: Nairobi monthly mean pr
# ~90 raw = mm). A blanket x0.1 makes aridity 10x wrong.
TERRACLIMATE_COLLECTION = "IDAHO_EPSCOR/TERRACLIMATE"
TERRACLIMATE_SCALES = {
    "pr": 1.0,
    "pet": 0.1,
    "def": 0.1,
    "tmmn": 0.1,
    "tmmx": 0.1,
}

#################### WorldClim V1 BIO (static ~1 km bioclim) ##########################
WORLDCLIM_BIO_IMAGE = "WORLDCLIM/V1/BIO"
# Catalog scales: temperatures are stored x10 (bio04 x100); precipitation bands and
# bio15 (coefficient of variation, %) are unscaled.
WORLDCLIM_SCALES = {"bio01": 0.1, "bio04": 0.01, "bio12": 1.0, "bio15": 1.0}
WORLDCLIM_DEFAULT_BANDS = ["bio01", "bio04", "bio12", "bio15"]
WORLDCLIM_NATIVE_SCALE_M = 928

#################### RESOLVE Ecoregions 2017 ##########################
# Polygons are split, so always match on ECO_ID (never on the polygon).
RESOLVE_ECOREGIONS_COLLECTION = "RESOLVE/ECOREGIONS/2017"
RESOLVE_ECO_ID_FIELD = "ECO_ID"
RESOLVE_BIOME_FIELD = "BIOME_NUM"

#################### TNC Global Human Modification v3 ##########################
# ImageCollection holding one 2022 image; take .first() (keeps native 90 m projection).
HUMAN_MODIFICATION_COLLECTION = "TNC/HM/v3/90m_s"
HUMAN_MODIFICATION_BAND = "All_threats_combined"
HUMAN_MODIFICATION_YEAR = 2022

#################### OpenLandMap PNV biome (fallback national class) ##########################
PNV_BIOME_IMAGE = "OpenLandMap/PNV/PNV_BIOME-TYPE_BIOME00K_C/v01"
PNV_BIOME_BAND = "biome_type"
PNV_NATIVE_SCALE_M = 1000

#################### MERIT Hydro (HAND) ##########################
MERIT_HYDRO_IMAGE = "MERIT/Hydro/v1_0_1"
MERIT_HAND_BAND = "hnd"
MERIT_NATIVE_SCALE_M = 90

#################### Copernicus DEM water-body mask ##########################
# GLO-30 WBM band: 0 no water, 1 ocean, 2 lake, 3 river (checked 2026-11-05). The DEM
# itself is NOT masked over the ocean, so coastal distance uses WBM == 1.
COPERNICUS_WBM_BAND = "WBM"
COPERNICUS_WBM_OCEAN = 1

#################### iSDAsoil texture / sand / clay ##########################
# Sand and clay content are integer % with no back-transform (checked 2026-11-05);
# texture_class is the USDA texture class code.
ISDA_TEXTURE_IMAGE = "ISDASOIL/Africa/v1/texture_class"
ISDA_SAND_IMAGE = "ISDASOIL/Africa/v1/sand_content"
ISDA_CLAY_IMAGE = "ISDASOIL/Africa/v1/clay_content"
ISDA_NATIVE_SCALE_M = 30

#################### Global Mangrove Watch 2020 (coastal stratum) ##########################
GMW_2020_COLLECTION = "projects/sat-io/open-datasets/GMW/annual-extent/GMW_MNG_2020"
GMW_BAND = "b1"

#################### MODIS MCD43A4 NBAR (NDMI / NBR) ##########################
# Daily 500 m nadir BRDF-adjusted reflectance; each value comes from a 16-day window,
# so consecutive days are near-duplicates and every 8th day is kept. system:index is
# "YYYY_MM_DD".
MODIS_NBAR_COLLECTION = "MODIS/061/MCD43A4"
MODIS_NBAR_BANDS = {
    "nir": "Nadir_Reflectance_Band2",  # 841-876 nm
    "swir1": "Nadir_Reflectance_Band6",  # 1628-1652 nm
    "swir2": "Nadir_Reflectance_Band7",  # 2105-2155 nm
}
MODIS_NBAR_QA_BANDS = {
    "nir": "BRDF_Albedo_Band_Mandatory_Quality_Band2",
    "swir1": "BRDF_Albedo_Band_Mandatory_Quality_Band6",
    "swir2": "BRDF_Albedo_Band_Mandatory_Quality_Band7",
}
MODIS_NBAR_MAX_QA = 1  # 0 full inversion, 1 magnitude inversion
MODIS_NBAR_SCALE_FACTOR = 0.0001
MODIS_NBAR_SUBSAMPLE_DAYS = 8

#################### Uploaded assets (VECEA, SoilGrids WRB) ##########################
# Default asset paths are project-relative and resolve under the configured project.
#
# VECEA v2.0 (van Breugel et al. 2015; Zenodo 10.5281/zenodo.11125645). LICENCE: the
# Zenodo deposit says CC BY 4.0 but the bundled 2015 terms forbid redistribution and
# commercial use without permission, so the asset stays PRIVATE until the VECEA team
# confirms. To reproduce it under another project, follow VECEA_REPRODUCE_STEPS.
VECEA_ASSET_ID = "assets/pnv_vecea_v2_0_Kenya"
VECEA_ASSET_ENV = "EETOOLS_VECEA_ASSET"
VECEA_BAND = "b1"
VECEA_NATIVE_SCALE_M = 92
VECEA_REPRODUCE_STEPS = (
    "1) download pnv_vecea_v2_0_<Country>_raster.zip from Zenodo "
    "10.5281/zenodo.11125645; 2) upload pnv_vecea_v2_0_<Country>.tif as an image "
    "asset with pyramiding policy MODE; 3) set EETOOLS_VECEA_ASSET or "
    "asset_overrides={'vecea': '<asset id>'}."
)
# SoilGrids 2.0 WRB most-probable reference soil group (ISRIC, CC BY 4.0), Kenya clip.
SOILGRIDS_WRB_ASSET_ID = "assets/soilgrids_wrb_mostprobable_kenya"
SOILGRIDS_WRB_ASSET_ENV = "EETOOLS_SOILGRIDS_WRB_ASSET"
SOILGRIDS_WRB_BAND = "b1"
SOILGRIDS_WRB_NATIVE_SCALE_M = 230
# Asset key -> (default ID, environment variable).
UPLOADED_ASSETS = {
    "vecea": (VECEA_ASSET_ID, VECEA_ASSET_ENV),
    "soilgrids_wrb": (SOILGRIDS_WRB_ASSET_ID, SOILGRIDS_WRB_ASSET_ENV),
}

# VECEA Kenya class table (MAP_ID -> (code, name)), from pnv_vecea_v2_0_Kenya.csv.
# All 8 VECEA countries share one MAP_ID space (83 codes, no conflicts), so other
# countries extend this dict.
VECEA_CLASS_TABLE: dict[int, tuple[str, str]] = {
    1: ("A", "Afroalpine vegetation"),
    2: ("Ad", "Afromontane desert"),
    3: ("B", "Afromontane bamboo"),
    4: ("Bd", "Somalia-Masai Acacia-Commiphora deciduous bushland and thicket"),
    5: (
        "Bd/Wcd",
        "Transitional zone Somalia-Masai Acacia-Commiphora deciduous bushland and "
        "thicket and Dry Combretum wooded grassland",
    ),
    8: ("Bds", "Acacia-Commiphora stunted bushland"),
    9: (
        "Bds/S",
        "Somalia-Masai Acacia-Commiphora shrubland + Somalia-Masai semi-desert "
        "grassland and shrubland",
    ),
    10: ("Be", "Evergreen and semi-evergreen bushland and thicket"),
    15: ("CM", "Coastal mosaic"),
    16: ("D", "Desert"),
    17: ("E", "Montane Ericaceous belt"),
    19: ("Fa", "Afromontane rain forest"),
    21: ("Fb", "Afromontane undifferentiated forest"),
    22: (
        "Fb/Be/wd",
        "Complex of Afromontane undifferentiated forest with wooded grasslands and "
        "evergreen or semi-evergreen bushland and thicket at lower margins",
    ),
    24: ("Fd", "Single-dominant Hagenia abyssinica forest"),
    26: ("Fe", "Afromontane moist transitional forest"),
    27: ("Ff", "Lake Victoria transitional rain forest"),
    29: ("Fh", "Afromontane dry transitional forest"),
    30: (
        "Fi",
        "Lake Victoria drier peripheral semi-evergreen Guineo-Congolian rain forest",
    ),
    33: ("Fo", "Zanzibar-Inhambane lowland rain forest"),
    35: ("G", "Climatic grasslands"),
    39: ("M", "Mangrove"),
    40: ("P", "Palm wooded grassland"),
    41: ("R", "Riverine wooded vegetation"),
    42: ("S", "Somalia-Masai semi-desert grassland and shrubland"),
    46: ("Wcd", "Dry combretum wooded grassland"),
    49: ("Wcm", "Moist Combretum wooded grassland"),
    51: (
        "Wd/Wc",
        "Acacia-Commiphora deciduous wooded grassland + Combretum wooded grassland",
    ),
    52: ("WdK", "Acacia tortilis wooded grassland and woodland"),
    53: ("We", "Upland Acacia wooded grassland"),
    67: (
        "Wn/g",
        "Catena of North Zambezian Undifferentiated woodland + edaphic grassland on "
        "drainage-impeded or seasonally flooded soils",
    ),
    73: ("X", "Freshwater swamp"),
    81: ("g", "Edaphic grassland on drainage-impeded or seasonally flooded soils"),
    85: (
        "g/X",
        "Edaphic grassland on drainage-impeded or seasonally flooded soils + "
        "freshwater swamp",
    ),
    86: ("gv", "Edaphic grassland on volcanic soils"),
    87: ("s", "Sand"),
    88: ("w", "Water bodies"),
    89: (
        "wd",
        "Edaphic wooded grassland on drainage-impeded or seasonally flooded soils",
    ),
    92: ("Z", "Halophytic vegetation"),
}
# MAP_ID -> ecological group (spec 2026-11-05 §4.4). Basis: VECEA main groups, with
# "Other types" split by ecology and three documented deviations: B (bamboo) and E
# (Ericaceous belt) are Afromontane belts, R (riverine) is azonal. Composite types take
# the group of their first component. 87 (sand) and 88 (water) are mapping classes, not
# PNV types, and are deliberately absent (never matched by a group).
VECEA_CLASS_GROUPS: dict[int, str] = {
    **dict.fromkeys([19, 21, 22, 24, 26, 27, 29, 30, 33], "forest"),
    **dict.fromkeys([40, 46, 49, 51, 52, 53, 67, 89], "woodland"),
    41: "riverine",
    **dict.fromkeys([4, 5, 8, 9, 10], "bushland"),
    3: "bamboo",
    **dict.fromkeys([1, 2, 17], "afroalpine_ericaceous"),
    35: "climatic_grassland",
    **dict.fromkeys([81, 85, 86], "edaphic_grassland"),
    73: "swamp",
    **dict.fromkeys([16, 42], "semi_desert"),
    39: "mangrove",
    92: "halophytic",
    15: "coastal_mosaic",
}
VECEA_EXCLUDED_CLASSES = frozenset({87, 88})  # sand, water bodies

# SoilGrids WRB 2006 reference soil group codes (MostProbable.rat.json).
WRB_CLASS_TABLE: dict[int, str] = {
    0: "Acrisols",
    1: "Albeluvisols",
    2: "Alisols",
    3: "Andosols",
    4: "Arenosols",
    5: "Calcisols",
    6: "Cambisols",
    7: "Chernozems",
    8: "Cryosols",
    9: "Durisols",
    10: "Ferralsols",
    11: "Fluvisols",
    12: "Gleysols",
    13: "Gypsisols",
    14: "Histosols",
    15: "Kastanozems",
    16: "Leptosols",
    17: "Lixisols",
    18: "Luvisols",
    19: "Nitisols",
    20: "Phaeozems",
    21: "Planosols",
    22: "Plinthosols",
    23: "Podzols",
    24: "Regosols",
    25: "Solonchaks",
    26: "Solonetz",
    27: "Stagnosols",
    28: "Umbrisols",
    29: "Vertisols",
}
# "Related" soil groups (matrix score 1): the FAO Major Soils of the World sets
# (Driessen et al. 2001) with three stated adjustments: Set #3 split into singletons
# (Andosols, Arenosols, Vertisols); Set #4 split into lowland (Fluvisols, Gleysols) and
# upland/erosional (Leptosols, Regosols); Stagnosols join Planosols in Set #9.
WRB_RELATED_GROUPS: dict[str, frozenset[int]] = {
    "1_organic": frozenset({14}),
    "3a_volcanic": frozenset({3}),
    "3b_sandy": frozenset({4}),
    "3c_shrink_swell_clay": frozenset({29}),
    "4a_lowland": frozenset({11, 12}),
    "4b_upland_erosional": frozenset({16, 24}),
    "5_limited_age": frozenset({6}),
    "6_wet_tropical": frozenset({22, 10, 2, 19, 0, 17}),
    "7_arid": frozenset({25, 26, 13, 9, 5}),
    "8_steppic": frozenset({7, 15, 20}),
    "9_subhumid_temperate": frozenset({23, 21, 27, 1, 18, 28}),
    "10_permafrost": frozenset({8}),
}

# Coast distance (also read by tgbs_rs site selection).
COAST_DISTANCE_SCALE_M = 1000
COAST_DISTANCE_MAX_M = 50_000  # coastal mode only matters within ~10-20 km

#################### BASELINE LAYER REGISTRY (eetools.workflows) ##########################
# Metadata for every static baseline layer; workflows.BASELINE_LAYER_REGISTRY pairs it
# with a builder. export_scale_m is the default export pixel size; layers exported
# coarser than native_scale_m are aggregated with reduceResolution(resample), i.e.
# mean for continuous layers and mode for categorical ones. Licences checked against
# the EE catalog / vault dataset pages on 2026-11-12. BASELINE_LAYER_NAMES (above)
# stays the default nine; the extra layers are opt-in via layers=.
BASELINE_EXTRA_LAYER_NAMES = ["forest_lossyear", "soilgrids_wrb", "human_modification"]
BASELINE_RESAMPLE_MAX_PIXELS_CAP = 65536  # reduceResolution maxPixels upper bound
_DEM_LICENCE = (
    "Copernicus DEM GLO-30 licence: free worldwide except Armenia and Azerbaijan; "
    "attribution required"
)
_DEM_VERSION = "GLO-30 2024_1"
_HANSEN_VERSION = "v1.13 (2000-2025)"
BASELINE_LAYER_METADATA: dict[str, dict[str, object]] = {
    "dem": dict(
        export_scale_m=30,
        native_scale_m=30,
        categorical=False,
        resample="mean",
        dataset_id=COPERNICUS_DEM_COLLECTION,
        version=_DEM_VERSION,
        licence=_DEM_LICENCE,
        unit="m (EGM2008)",
        band="elevation",
    ),
    "slope": dict(
        export_scale_m=30,
        native_scale_m=30,
        categorical=False,
        resample="mean",
        dataset_id=COPERNICUS_DEM_COLLECTION,
        version=f"{_DEM_VERSION} (ee.Terrain)",
        licence=_DEM_LICENCE,
        unit="degrees",
        band="slope",
    ),
    "hillshade": dict(
        export_scale_m=30,
        native_scale_m=30,
        categorical=False,
        resample="mean",
        dataset_id=COPERNICUS_DEM_COLLECTION,
        version=f"{_DEM_VERSION} (ee.Terrain)",
        licence=_DEM_LICENCE,
        unit="0-255",
        band="hillshade",
    ),
    # Never export the 1 m CHM over a bbox: 10 m mean is the registry default.
    "canopy_height": dict(
        export_scale_m=10,
        native_scale_m=1,
        categorical=False,
        resample="mean",
        dataset_id=META_CANOPY_HEIGHT_COLLECTION,
        version=META_CANOPY_HEIGHT_VERSION,
        licence=META_CANOPY_HEIGHT_LICENCE,
        unit="m",
        band="canopy_height",
    ),
    "land_cover": dict(
        export_scale_m=10,
        native_scale_m=10,
        categorical=True,
        resample="mode",
        dataset_id=ESA_WC_COLLECTION,
        version="v200 (2021)",
        licence="CC BY 4.0",
        unit="class code",
        band="land_cover",
    ),
    # iSDA stores carbon log-encoded; the catalog's back-transform is exp(x / 10) - 1.
    "soil_carbon": dict(
        export_scale_m=30,
        native_scale_m=30,
        categorical=False,
        resample="mean",
        dataset_id=ISDA_CARBON_COLLECTION,
        version="v1 (0-20 cm mean)",
        licence="CC BY 4.0",
        unit="log-encoded g/kg (g/kg = exp(x / 10) - 1)",
        band="soil_carbon",
    ),
    "bii_all": dict(
        export_scale_m=1000,
        native_scale_m=1000,
        categorical=False,
        resample="mean",
        dataset_id=BII_1KM_COLLECTION,
        version="bii4africa 1 km",
        licence="CC BY 4.0",
        unit="fraction (0-1)",
        band="BII All",
    ),
    "forest_2000": dict(
        export_scale_m=30,
        native_scale_m=30,
        categorical=False,
        resample="mean",
        dataset_id=HANSEN_GFC_COLLECTION,
        version=_HANSEN_VERSION,
        licence="CC BY 4.0",
        unit="% canopy cover",
        band="treecover2000",
    ),
    "forest_loss": dict(
        export_scale_m=30,
        native_scale_m=30,
        categorical=True,
        resample="mode",
        dataset_id=HANSEN_GFC_COLLECTION,
        version=_HANSEN_VERSION,
        licence="CC BY 4.0",
        unit="0/1",
        band="forest_loss",
    ),
    "forest_lossyear": dict(
        export_scale_m=30,
        native_scale_m=30,
        categorical=True,
        resample="mode",
        dataset_id=HANSEN_GFC_COLLECTION,
        version=_HANSEN_VERSION,
        licence="CC BY 4.0",
        unit="year code (1-25 = 2001-2025)",
        band="lossyear",
    ),
    "soilgrids_wrb": dict(
        export_scale_m=230,
        native_scale_m=230,
        categorical=True,
        resample="mode",
        dataset_id=SOILGRIDS_WRB_ASSET_ID,
        version="SoilGrids 2.0 WRB most probable (Kenya clip)",
        licence="CC BY 4.0",
        unit="WRB class code (0-29)",
        band="wrb_group",
    ),
    "human_modification": dict(
        export_scale_m=90,
        native_scale_m=90,
        categorical=False,
        resample="mean",
        dataset_id=HUMAN_MODIFICATION_COLLECTION,
        version=f"v3 {HUMAN_MODIFICATION_YEAR} (90m_s)",
        licence="CC BY 4.0",
        unit="index (0-1)",
        band="ghm",
    ),
}

#################### Per-scene site table (export_scene_site_table, E8) ###############
# Column names around the per-band means; band means sit between the id and fraction
# columns. scene_id is the image's system:index (a "system:index" selector would give
# the row feature's own index instead).
SCENE_TABLE_ID_COLUMNS: tuple[str, ...] = ("date", "scene_id", "region_id")
SCENE_TABLE_FRACTION_COLUMNS: tuple[str, ...] = ("clear_frac", "footprint_frac")
SCENE_TABLE_DEFAULT_NAME = "scene_site_table"
# Standard scene properties per sensor, for scene_site_rows(image_properties=...) and
# collection_lineage(properties=...). The eetools S2 and Landsat builders carry them
# through processing (process_s2_image, process_l8_image, process_landsat_image, which the L5/L7/L9 builders use).
S2_SCENE_PROPERTIES: tuple[str, ...] = (
    "CLOUDY_PIXEL_PERCENTAGE",
    "SPACECRAFT_NAME",
    "MGRS_TILE",
    "MEAN_SOLAR_ZENITH_ANGLE",
)
LANDSAT_SCENE_PROPERTIES: tuple[str, ...] = (
    "CLOUD_COVER",
    "SPACECRAFT_ID",
    "WRS_PATH",
    "WRS_ROW",
    "SUN_ELEVATION",
)

#################### FIRMS active fire (E9) ##########################################
# MODIS C6/C6.1 active-fire detections rasterised at 1 km, one image per day
# (catalog checked 2026-11-13: 2000-11-01 to present; bands T21 (K), confidence (%)).
FIRMS_COLLECTION = "FIRMS"
FIRMS_BANDS: list[str] = ["T21", "confidence"]
FIRMS_CONFIDENCE_BAND = "confidence"
FIRMS_FIRE_BAND = "fire"  # derived 0/1 flag
FIRMS_NATIVE_SCALE_M = 1000
# MODIS C6 confidence classes: low < 30, nominal 30-79, high >= 80. The default drops
# low-confidence detections.
FIRMS_DEFAULT_MIN_CONFIDENCE = 30
FIRMS_COUNT_COLUMNS: tuple[str, ...] = ("region_id", "year", "fire_count")

# NOAA-20 VIIRS: 375 m daily, 2023-10-08 to present, near-real-time (catalog: not
# science quality). Confidence: 0 low, 1 nominal, 2 high. Probe 2026-12-04:
# non-detections have unmasked confidence 0, so use the Bright_ti4 mask to
# identify detections. SNPP is not offered because delivery ended 2026-11-01.
FIRMS_NOAA20_COLLECTION = "NASA/LANCE/NOAA20_VIIRS/C2"
FIRMS_NOAA20_BANDS: list[str] = ["Bright_ti4", "confidence"]
FIRMS_NOAA20_DETECTION_BAND = "Bright_ti4"
FIRMS_NOAA20_NATIVE_SCALE_M = 375
FIRMS_NOAA20_DEFAULT_MIN_CONFIDENCE = 1

#################### MODIS MCD12Q2 land-surface phenology (E9) #######################
# 500 m, one image per product year (catalog checked 2026-11-13: 2001-2024), up to two
# vegetation cycles per year. Date bands are stored as days since 1970-01-01;
# get_mcd12q2 converts them to day-of-year of the product year.
MODIS_MCD12Q2_COLLECTION = "MODIS/061/MCD12Q2"
MODIS_MCD12Q2_DATE_BANDS: list[str] = [
    f"{phase}_{cycle}"
    for cycle in (1, 2)
    for phase in (
        "Greenup",
        "MidGreenup",
        "Peak",
        "Maturity",
        "MidGreendown",
        "Senescence",
        "Dormancy",
    )
]
MODIS_MCD12Q2_DEFAULT_BANDS: list[str] = [
    "NumCycles",
    *MODIS_MCD12Q2_DATE_BANDS,
    "QA_Overall_1",
    "QA_Overall_2",
]
# Catalog scale factors for the EVI bands (not in the default band set).
MODIS_MCD12Q2_SCALES: dict[str, float] = {
    "EVI_Minimum_1": 0.0001,
    "EVI_Minimum_2": 0.0001,
    "EVI_Amplitude_1": 0.0001,
    "EVI_Amplitude_2": 0.0001,
    "EVI_Area_1": 0.1,
    "EVI_Area_2": 0.1,
}
# Date-band fill value in the MCD12Q2 user guide; masked defensively.
MODIS_MCD12Q2_FILL = 32767

#################### VIIRS VNP22Q2 land-surface phenology ############################
# 500 m yearly, 2013–2025 (metadata checked 2026-12-04); no cycle-count band.
# Dates are day-of-year with offset -366 * (year - 2000), i.e. 366 slots per year
# from 2000, not calendar days (VIIRS GLSP User Guide C2, 2023, Table 1). Probe
# 2026-12-04: the 2022 minimum is 8053 = DOY 1.
VIIRS_PHENOLOGY_COLLECTION = "NASA/VIIRS/002/VNP22Q2"
VIIRS_PHENOLOGY_BASE_YEAR = 2000
VIIRS_PHENOLOGY_DAYS_PER_YEAR = 366
VIIRS_PHENOLOGY_FILL = 32767
VIIRS_PHENOLOGY_BAND_MAP: dict[str, str] = {
    f"{modis_phase}_{cycle}": f"{viirs_phase}_{cycle}"
    for cycle in (1, 2)
    for modis_phase, viirs_phase in (
        ("Greenup", "Onset_Greenness_Increase"),
        ("MidGreenup", "Date_Mid_Greenup_Phase"),
        ("Maturity", "Onset_Greenness_Maximum"),
        ("MidGreendown", "Date_Mid_Senescence_Phase"),
        ("Senescence", "Onset_Greenness_Decrease"),
        ("Dormancy", "Onset_Greenness_Minimum"),
    )
}
VIIRS_PHENOLOGY_CYCLE_BAND = "NumCycles"
VIIRS_PHENOLOGY_MID_GREENUP_BANDS = [
    VIIRS_PHENOLOGY_BAND_MAP[band] for band in ("MidGreenup_1", "MidGreenup_2")
]
VIIRS_PHENOLOGY_DEFAULT_BANDS = [
    VIIRS_PHENOLOGY_CYCLE_BAND,
    *(band for band in MODIS_MCD12Q2_DATE_BANDS if band in VIIRS_PHENOLOGY_BAND_MAP),
]

#################### ESA CCI Biomass v6 (E9) #########################################
# Community catalog assets (checked 2026-11-13). Main collection: one image per year,
# bands AGB and SD (Mg/ha, 100 m; ingested with no-data 0, so 0 is masked). Change
# collection: bands AGB_DIFF_SD (Mg/ha) and AGB_DIFF_QF (quality flag) only, with no
# change band, so the change is AGB(end) - AGB(start). Images are named
# CCI_BIOMASS_DIFF_AGB_100m_<end>_<start>. v7 (2023-24) is not in EE.
ESA_CCI_AGB_COLLECTION = "projects/sat-io/open-datasets/ESA/ESA_CCI_AGB"
ESA_CCI_AGB_DIFF_COLLECTION = "projects/sat-io/open-datasets/ESA/ESA_CCI_AGB_DIFF"
ESA_CCI_AGB_BANDS: list[str] = ["AGB", "SD"]
ESA_CCI_AGB_YEARS: tuple[int, ...] = (
    2007,
    2010,
    2015,
    2016,
    2017,
    2018,
    2019,
    2020,
    2021,
    2022,
)
ESA_CCI_AGB_DIFF_PAIRS: tuple[tuple[int, int], ...] = (
    (2007, 2010),
    (2015, 2016),
    (2016, 2017),
    (2017, 2018),
    (2018, 2019),
    (2019, 2020),
    (2020, 2021),
    (2021, 2022),
    (2010, 2020),
)
ESA_CCI_AGB_DIFF_NAME = "CCI_BIOMASS_DIFF_AGB_100m_{end}_{start}"
ESA_CCI_AGB_CHANGE_BANDS: list[str] = ["agb_change", "agb_change_sd", "agb_change_qf"]
ESA_CCI_AGB_SCALE_M = 100

#################### ALOS PALSAR-2 yearly mosaic (E9) ###############################
# JAXA/ALOS/PALSAR/YEARLY/SAR_EPOCH, 25 m, 2015-2024 (catalog checked 2026-11-13).
# HH/HV are 16-bit DN; gamma0 dB = 10*log10(DN^2) - 83.0 = 20*log10(DN) - 83.0.
# qa: 0 no data, 50 ocean/water, 100 layover, 150 shadowing, 255 land.
PALSAR2_YEARLY_COLLECTION = "JAXA/ALOS/PALSAR/YEARLY/SAR_EPOCH"
PALSAR2_POL_BANDS: list[str] = ["HH", "HV"]
PALSAR2_CALIBRATION_DB = -83.0
PALSAR2_QA_BAND = "qa"
PALSAR2_QA_LAND = 255
PALSAR2_SCALE_M = 25

#################### ALOS-2 PALSAR-2 ScanSAR Level 2.2 ###############################
# JAXA/ALOS/PALSAR-2/Level2_2/ScanSAR: per-scene, 25 m, CARD4L ortho-rectified and
# terrain-flattened gamma0 (catalog 2014-08-04 to 2026-10-18, read 2026-11-14). Kenya
# has dual-pol scenes to 2025-10 and none in 2026 (metadata query 2026-11-14).
# HH/HV/VV/VH are uint16 DN; gamma0 dB = 10*log10(DN^2) + PALSAR2_CALIBRATION_DB.
# MSK bits 0-2: 1 valid, 2 layover, 3 shadow, 4 ocean, 5 invalid. LIN: local incidence
# angle in 0.01 deg. The collection mixes single- and dual-pol scenes, listed in the
# `Polarizations` property (e.g. ['HH', 'HV']).
PALSAR2_SCANSAR_COLLECTION = "JAXA/ALOS/PALSAR-2/Level2_2/ScanSAR"
PALSAR2_SCANSAR_POL_PROPERTY = "Polarizations"
PALSAR2_SCANSAR_POLARIZATIONS: tuple[str, ...] = ("HH", "HV", "VV", "VH")
PALSAR2_SCANSAR_DEFAULT_POLS: tuple[str, ...] = ("HH", "HV")
PALSAR2_SCANSAR_QA_BAND = "MSK"
PALSAR2_SCANSAR_QA_BITMASK = 0b111  # bits 0-2 hold the quality class
PALSAR2_SCANSAR_QA_VALID = 1
PALSAR2_SCANSAR_LIN_BAND = "LIN"
PALSAR2_SCANSAR_LIN_SCALE = 0.01  # DN -> degrees
PALSAR2_SCANSAR_REDUCERS: tuple[str, ...] = ("median", "mean")
PALSAR2_SCANSAR_COUNT_BAND = "scene_count"
PALSAR2_SCANSAR_LIN_MEAN_BAND = "lin_mean"

#################### GEDI monthly rasters (E9) #######################################
# 25 m monthly rasters of individual shots, one image per UTM-zone tile. Images run
# 2019-04 to 2025-07 (checked 2026-12-04; GEDI V3 is not in EE), with no shots in
# 2023-04 to 2024-03 (ISS storage). 2025 is much sparser: in a 0.5 deg box in the
# Aberdares (Kenya), good L4A shots were ~3.4/km2 in 2024 and ~0.8/km2 in 2025-01..06,
# and 2025-02..05 and 2025-07 held no shots at all (#59). An image existing for a
# month does not mean it holds shots; per-region counts depend on region size and
# track coverage.
GEDI_L4A_MONTHLY_COLLECTION = "LARSE/GEDI/GEDI04_A_002_MONTHLY"
GEDI_L2A_MONTHLY_COLLECTION = "LARSE/GEDI/GEDI02_A_002_MONTHLY"
GEDI_L4A_DEFAULT_BANDS: list[str] = ["agbd", "agbd_se"]  # Mg/ha
GEDI_L2A_DEFAULT_BANDS: list[str] = ["rh50", "rh75", "rh95", "rh98", "rh100"]  # m
GEDI_DEGRADE_FLAG_BAND = "degrade_flag"  # 0 = not degraded
GEDI_L4A_QUALITY_BAND = "l4_quality_flag"  # 1 = usable
GEDI_L2A_QUALITY_BAND = "quality_flag"  # 1 = valid waveform
GEDI_SCALE_M = 25
GEDI_COUNT_COLUMNS: tuple[str, ...] = ("region_id", "year", "n_footprints")
