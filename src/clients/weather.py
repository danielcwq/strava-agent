"""Short, bounded Open-Meteo forecasts for coaching chats."""

import asyncio

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
FORECAST_TIMEOUT_SECONDS = 6
HOURLY_FIELDS = (
    "temperature_2m",
    "apparent_temperature",
    "wind_speed_10m",
    "wind_gusts_10m",
    "wind_direction_10m",
    "precipitation",
)


class ForecastInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    latitude: float = Field(ge=-90, le=90, description="Latitude for the requested city or area.")
    longitude: float = Field(ge=-180, le=180, description="Longitude for the requested area.")
    forecast_days: int = Field(default=3, ge=1, le=7, description="Days starting today.")


TOOL = {
    "name": "get_weather_forecast",
    "description": (
        "Get hourly local weather for the next 1 to 7 days: temperature and feels-like in °C, "
        "wind and gusts in km/h, wind direction in degrees, and precipitation in mm. "
        "Use for weather relevant to the current request. If unavailable, continue with the "
        "training data and say the weather could not be verified. Do not retry in this reply."
    ),
    "input_schema": ForecastInput.model_json_schema(),
}


async def forecast(args: dict) -> dict:
    try:
        location = ForecastInput.model_validate(args)
    except ValidationError:
        return {"error": "Invalid coordinates or forecast days. Use a location and 1 to 7 days."}

    try:
        async with asyncio.timeout(FORECAST_TIMEOUT_SECONDS), httpx.AsyncClient() as client:
            response = await client.get(
                FORECAST_URL,
                params={
                    **location.model_dump(),
                    "hourly": ",".join(HOURLY_FIELDS),
                    "timezone": "auto",
                },
            )
            response.raise_for_status()
            data = response.json()
        if isinstance(data, dict) and isinstance(data.get("hourly"), dict):
            return {key: data[key] for key in ("timezone", "hourly_units", "hourly") if key in data}
        return {"error": "Open-Meteo returned no hourly forecast."}
    except (TimeoutError, httpx.TimeoutException):
        return {"error": "Weather lookup timed out. Continue without weather data."}
    except (httpx.HTTPError, ValueError):
        return {"error": "Weather data is unavailable. Continue without weather data."}
