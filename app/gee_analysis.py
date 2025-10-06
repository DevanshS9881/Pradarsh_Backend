import ee
import os
from app.core.config import settings
from shapely.geometry import mapping

def initialize_gee():
    """Initializes the Earth Engine API with service account credentials."""
    try:
        credentials = ee.ServiceAccountCredentials(
            settings.GEE_SERVICE_ACCOUNT_EMAIL, 
            settings.GEE_PRIVATE_KEY_PATH
        )
        ee.Initialize(credentials=credentials, project=settings.GEE_PROJECT_ID)
        print("Google Earth Engine initialized successfully.")
    except Exception as e:
        print(f"Error initializing Earth Engine: {e}")
        raise

# Initialize GEE when the module is loaded
initialize_gee()

def perform_gee_analysis(claim_geometry):
    """
    Performs land cover analysis on a given geometry.
    Returns statistics and a map layer.
    """
    try:
        # Convert Shapely geometry from DB to EE-compatible format
        geo_json = mapping(claim_geometry)
        roi = ee.Geometry.Polygon(geo_json['coordinates'])

        # Load the ESA WorldCover dataset
        world_cover = ee.ImageCollection("ESA/WorldCover/v200").first()
        
        # Create masks for forest (class 10) and water (class 80)
        forest_mask = world_cover.eq(10)
        water_mask = world_cover.eq(80)

        # Calculate areas
        pixel_area = ee.Image.pixelArea()
        
        forest_area_image = forest_mask.multiply(pixel_area)
        forest_stats = forest_area_image.reduceRegion(
            reducer=ee.Reducer.sum(),
            geometry=roi,
            scale=10,
            maxPixels=1e9
        )
        forest_area_sqm = forest_stats.get('Map').getInfo() or 0

        water_area_image = water_mask.multiply(pixel_area)
        water_stats = water_area_image.reduceRegion(
            reducer=ee.Reducer.sum(),
            geometry=roi,
            scale=10,
            maxPixels=1e9
        )
        water_area_sqm = water_stats.get('Map').getInfo() or 0

        total_roi_area_sqm = roi.area().getInfo() or 1
        forest_percentage = (forest_area_sqm / total_roi_area_sqm) * 100
        water_percentage = (water_area_sqm / total_roi_area_sqm) * 100

        # Create a visualization layer
        forest_viz = forest_mask.selfMask().visualize(palette=['006400']) # Dark Green
        water_viz = water_mask.selfMask().visualize(palette=['4169E1'])  # Royal Blue
        analysis_image = ee.ImageCollection([forest_viz, water_viz]).mosaic()

        map_id_dict = analysis_image.getMapId({'region': roi.toGeoJSON()})

        # Return results in a structured dictionary
        return {
            "stats": {
                "forest_percentage": round(forest_percentage, 2),
                "water_percentage": round(water_percentage, 2),
                "total_area_acres": (total_roi_area_sqm * 0.000247105),
            },
            "map_data": {
                "mapid": map_id_dict['mapid'],
                "token": map_id_dict['token']
            }
        }

    except ee.EEException as e:
        print(f"An Earth Engine error occurred: {e}")
        raise
    except Exception as e:
        print(f"An unexpected server error occurred during GEE analysis: {e}")
        raise
