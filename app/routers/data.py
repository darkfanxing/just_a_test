from fastapi import APIRouter
from app.config import CONFIG
import redis
from datetime import datetime
import pandas as pd
import json

router = APIRouter()

r = redis.Redis(host=CONFIG.REDIS_HOST, port=CONFIG.REDIS_PORT, decode_responses=True)

@router.get("/data/{code}")
async def get_data(code: str):
    batch_size = 3000
    last_id = "+"
    data = []
    date = datetime.now().strftime("%Y-%m-%d")
    while True:
        batch = r.xrevrange(f"quote-{date}:{code}", max=last_id, min="-", count=batch_size)
        if not batch:
            break

        data.extend([json.loads(x[-1]["quote"]) for x in batch])
        last_id = batch[-1][0]
        if len(batch) < batch_size:
            break

    data = pd.DataFrame(data)
    data = data[[
        "datetime",
        "close",
        "amount",
        "volume",
        "total_volume",
        "tick_type",
        "diff_bid_vol",
        "bid_volume",
        "bid_price",
        "ask_price",
        "ask_volume",
        "diff_ask_vol",
        "simtrade",
    ]]

    data["amount"] = round(data["amount"].astype(int) / 10000)
    data.loc[data["volume"] == 0, "amount"] = 0


    for col in ["diff_bid_vol", "diff_ask_vol", "bid_volume", "bid_price", "ask_price", "ask_volume"]:
        data[col] = data[col].astype(str)

    return data.to_dict(orient="records")

@router.get("avaliable-codes")
async def get_avaliable_codes():
    cursor = 0
    date = datetime.now().strftime("%Y-%m-%d")
    infos = {
        "codes": [],
        "date": date
    }
    while True:
        cursor, keys = r.scan(cursor=cursor, match=f"quote-{date}:*", count=1000)
        codes = [key.split(":")[1] for key in keys]
        infos["codes"].extend(codes)
        if cursor == 0:
            break

    return infos