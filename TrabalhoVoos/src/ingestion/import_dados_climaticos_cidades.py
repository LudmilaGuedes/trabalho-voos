import openmeteo_requests
import pandas as pd
import requests_cache
from retry_requests import retry
import time

cache_session = requests_cache.CachedSession('.cache', expire_after=3600)
retry_session = retry(cache_session, retries=5, backoff_factor=0.2)
openmeteo = openmeteo_requests.Client(session=retry_session)

url = "https://api.open-meteo.com/v1/forecast"

df_coord = pd.read_csv("C:/Users/isabe/Documents/projeto_ciencia_dados_4/projetocd4/TrabalhoVoos/data/silver/codigos_coordenadas_aerodromos.csv")

df_coord["latitude"] = df_coord["latitude"].astype(float)
df_coord["longitude"] = df_coord["longitude"].astype(float)

latitudes = df_coord["latitude"].tolist()
longitudes = df_coord["longitude"].tolist()

lista_hourly = []
lista_daily = []

for i, (lat, lon) in enumerate(zip(latitudes, longitudes)):

    print(f"Baixando cidade {i+1} de {len(latitudes)}")

    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": ["showers_sum", "precipitation_hours"],
        "hourly": [
            "temperature_2m",
            "rain",
            "precipitation",
            "apparent_temperature",
            "cloud_cover",
            "visibility",
            "is_day"
        ],
        "start_date": "2025-12-16",
        "end_date": "2026-02-23",
    }

    while True:
        try:
            responses = openmeteo.weather_api(url, params=params)
            break
        except Exception as e:
            print("Limite da API atingido. Aguardando 65 segundos...")
            time.sleep(65)

    response = responses[0]

    hourly = response.Hourly()

    hourly_df = pd.DataFrame({
        "date": pd.date_range(
            start=pd.to_datetime(hourly.Time(), unit="s", utc=True),
            end=pd.to_datetime(hourly.TimeEnd(), unit="s", utc=True),
            freq=pd.Timedelta(seconds=hourly.Interval()),
            inclusive="left"
        ),
        "latitude": lat,
        "longitude": lon,
        "temperature_2m": hourly.Variables(0).ValuesAsNumpy(),
        "rain": hourly.Variables(1).ValuesAsNumpy(),
        "precipitation": hourly.Variables(2).ValuesAsNumpy(),
        "apparent_temperature": hourly.Variables(3).ValuesAsNumpy(),
        "cloud_cover": hourly.Variables(4).ValuesAsNumpy(),
        "visibility": hourly.Variables(5).ValuesAsNumpy(),
        "is_day": hourly.Variables(6).ValuesAsNumpy()
    })

    lista_hourly.append(hourly_df)

    daily = response.Daily()

    daily_df = pd.DataFrame({
        "date": pd.date_range(
            start=pd.to_datetime(daily.Time(), unit="s", utc=True),
            end=pd.to_datetime(daily.TimeEnd(), unit="s", utc=True),
            freq=pd.Timedelta(seconds=daily.Interval()),
            inclusive="left"
        ),
        "latitude": lat,
        "longitude": lon,
        "showers_sum": daily.Variables(0).ValuesAsNumpy(),
        "precipitation_hours": daily.Variables(1).ValuesAsNumpy()
    })

    lista_daily.append(daily_df)

    time.sleep(1.2)   

hourly_final = pd.concat(lista_hourly, ignore_index=True)
daily_final = pd.concat(lista_daily, ignore_index=True)

hourly_final.to_csv("clima_horario_cidades.csv", index=False, encoding="utf-8-sig")
daily_final.to_csv("clima_diario_cidades.csv", index=False, encoding="utf-8-sig")
