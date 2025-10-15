import httpx
from datetime import date, timedelta

async def get_average_rainfall(lat: float, lon: float) -> dict:
    """
    Fetches historical rainfall for the past 30 days from the free
    Open-Meteo API and calculates the average.
    """
    # --- THIS IS THE FIX ---
    # The archive API only has data up to yesterday.
    end_date = date.today() - timedelta(days=1)
    start_date = end_date - timedelta(days=30)
    
    # Construct the API URL for Open-Meteo
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date": end_date.strftime("%Y-%m-%d"),
        "daily": "precipitation_sum", # Daily total rainfall in mm
        "timezone": "auto"
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

            daily_rainfall = data.get("daily", {}).get("precipitation_sum", [])
            
            # Calculate the average rainfall over the period
            if daily_rainfall and len(daily_rainfall) > 0:
                average = sum(daily_rainfall) / len(daily_rainfall)
            else:
                average = 0
            
            return {
                "period_days": 30,
                "average_daily_rainfall_mm": round(average, 2)
            }
        except httpx.RequestError as e:
            print(f"Error calling Open-Meteo API: {e}")
            return {"error": "Could not fetch weather data."}