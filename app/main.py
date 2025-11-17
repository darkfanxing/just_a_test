from nicegui import ui, events, app
import pandas as pd
from app.routers.data import router as data_router
from io import BytesIO
from datetime import datetime
import httpx
from app.ag_grid_setting import AGGridSetting

app.include_router(data_router, prefix="/api")

grid = None
modified_rows = []
filename = ""
df = pd.DataFrame()
labels = {
    "datetime": "時間",
    "close": "收盤價",
    "amount": "成交金額(萬)",
    "volume": "成交量",
    "total_volume": "累積成交量",
    "tick_type": "成交在內外盤",
    "bid_volume": "委買量",
    "bid_price": "委買價",
    "ask_price": "委賣價",
    "ask_volume": "委賣量",
    "simtrade": "試撮",
    "diff_bid_vol": "委買量變化",
    "diff_ask_vol": "委賣量變化",
}


def on_cell_change(e):
    row_data = e.args["data"]
    df.loc[(df["datetime"] == row_data["datetime"]) & (df["close"] == row_data["close"]), "notes"] = row_data["notes"]



async def reset_table(df: pd.DataFrame, code: str):
    if "notes" not in df.columns:
        df["notes"] = ""

    rows = df.to_dict(orient="records")
    global grid
    if grid != None:
        grid.clear()

    table_container.clear()
    with table_container:
        ui.label(f"{code} 盤中報價資料").classes("text-xl font-bold mx-auto")
        grid = ui.aggrid(
            {
                "columnDefs": AGGridSetting.COLUMN_DEFS,
                "defaultColDef": {"minWidth": 100, "cellClass": "ag-cell-centered"},
                "rowData": rows,
                "rowHeight": 120,
                "localeText": AGGridSetting.AG_GRID_LOCALE,
                ":getRowStyle": "params => params.data.simtrade == 1 ? { background : '#F9EBD9'} : params.data.volume == 0 ? { background: '#ebf8ff' } : (params.data.amount >= "
                + str(int(large_order_amount.value))
                + " || params.data.volume >= "
                + str(int(large_order_volume.value))
                + ") ? { background: '#ffe5e5' } : null",
            },
            html_columns=[13]
        ).classes("w-full h-full").on('cellValueChanged', on_cell_change)


def reset_large_order_table(df: pd.DataFrame):
    tmp_df = df.copy()
    tmp_df = tmp_df[
        (tmp_df["amount"] >= int(large_order_amount.value))
        | (tmp_df["volume"] >= int(large_order_volume.value))
    ]
    tmp_df = tmp_df[(tmp_df["simtrade"] != 1)]
    tmp_df = tmp_df[
        [
            "datetime",
            "close",
            "amount",
            "volume",
            "total_volume",
            "tick_type",
        ]
    ]

    columns = [
        {"name": col, "label": labels[col], "field": col} for col in tmp_df.columns
    ]
    rows = tmp_df.to_dict(orient="records")
    large_order_table_container.clear()
    with large_order_table_container:
        large_order_table = (
            ui.table(
                columns=columns,
                rows=rows,
                row_key="datetime",
                pagination={"rowsPerPage": 500},
                on_pagination_change=lambda: ui.run_javascript(
                    "document.querySelector('.q-table__middle').scrollTop = 0"
                ),
            )
            .classes("my-sticky-grid")
            .style("height: calc(100vh - 285px); width: 100%;")
        )

        large_order_table.add_slot(
            "body",
            rf"""
            <q-tr :props="props" class="bg-red-100">
                <q-td key="datetime" :props="props">
                    {{{{ props.row.datetime.split("T")[1].substring(0, 13) }}}}
                </q-td>
                <q-td key="close" :props="props">
                    {{{{ props.row.close }}}}
                </q-td>
                <q-td key="amount" :props="props">
                    {{{{ props.row.amount }}}}
                </q-td>
                <q-td key="volume" :props="props">
                    {{{{ props.row.volume }}}}
                </q-td>
                <q-td key="total_volume" :props="props">
                    {{{{ props.row.total_volume }}}}
                </q-td>
                <q-td key="tick_type" :props="props">
                    {{{{ props.row.tick_type == 1 ? '外盤' : props.row.tick_type == 2 ? '內盤' : '無法辨識' }}}}
                </q-td>
            </q-tr>
        """,
        )


async def fetch_data():
    code = code_input.value.strip()
    if not code:
        ui.notify("請輸入股票代碼", type="warning")
        return
    else:
        ui.notify(f"正在載入 {code}", type="success")

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            res = await client.get(f"http://localhost:8080/api/data/{code}", timeout=120)

            res.raise_for_status()
            data = res.json()
            global df
            df = pd.DataFrame(data)
            df = df[
                [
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
                ]
            ]
            df.sort_values(by=df.columns[0], inplace=True)
            ui.notify(f"讀取成功！共 {len(df)} 筆資料")

            await reset_table(df, code_input.value.strip())
            reset_large_order_table(df)

    except httpx.RequestError as e:
        ui.notify(f"無法連接到伺服器：{e}", type="negative")
    except httpx.HTTPStatusError as e:
        ui.notify(f"伺服器回應錯誤：{e.response.status_code}", type="negative")
    except Exception as e:
        ui.notify(f"資料載入失敗：{e}", type="negative")


async def load_data(e: events.UploadEventArguments):
    global filename
    filename = e.file.name
    ui.notify(f"正在讀取 {filename}")
    content = BytesIO(await e.file.read())
    global df
    if filename.endswith(".feather"):
        df = pd.read_feather(content)
    else:
        df = pd.read_csv(content)

    if "amount" not in df.columns:
        df["amount"] = 0

    # df = df[
    #     [
    #         "datetime",
    #         "close",
    #         "amount",
    #         "volume",
    #         "total_volume",
    #         "tick_type",
    #         "diff_bid_vol",
    #         "bid_volume",
    #         "bid_price",
    #         "ask_price",
    #         "ask_volume",
    #         "diff_ask_vol",
    #         "simtrade",
    #     ]
    # ]
    df.sort_values(by=df.columns[0], inplace=True)
    ui.notify(f"讀取成功！共 {len(df)} 筆資料")
    code_input.set_value("")
    await reset_table(df, filename.split("-")[3] if len(filename.split("-")) >= 4 else "未知")
    reset_large_order_table(df)


async def download_data(is_csv: bool = False):
    code = code_input.value.strip()
    global filename, df
    if not df.empty:
        filename = f"{datetime.now().strftime('%Y-%m-%d')}-{code}-quote" if code else filename.rsplit(".", 1)[0]

        if is_csv:
            ui.download(
                bytes(df.to_csv(lineterminator="\r\n", index=False), encoding="utf-8"),
                filename=f"{filename}.csv",
            )
        else:
            buffer = BytesIO()
            df.to_feather(buffer)
            buffer.seek(0)
            ui.download(
                buffer.read(),
                filename=f"{filename}.feather",
            )
    else:
        ui.notify("請先載入資料後再下載", type="warning")


ui.label("Data Sioneer 數據豐行者").classes("text-2xl font-bold mx-auto mt-2")
with ui.row().classes("mx-auto items-center"):
    code_input = (
        ui.input("請輸入股票代碼")
        .classes("w-64 mx-auto")
        .on("keydown.enter", lambda e: fetch_data())
    )
    ui.button("載入資料", color="secondary", on_click=fetch_data).classes("mx-auto")
    ui.button(
        "下載 .csv", color="secondary", on_click=lambda: download_data(is_csv=True)
    ).classes("mx-auto")
    ui.button(
        "下載 .feather", color="secondary", on_click=lambda: download_data(is_csv=False)
    ).classes("mx-auto")

    ui.upload(
        label="你也可以選擇上傳 先前下載過的資料",
        on_upload=load_data,
        auto_upload=True,
        max_files=1,
    ).props("accept=.csv,.feather color=teal").classes("upload-container")

with ui.grid(columns="7fr 3fr").classes("w-full gap-4"):
    table_container = ui.column().classes("w-full")
    parameter_container = ui.column().classes("")

with parameter_container:
    with ui.row().classes("items-center gap-4 w-full"):
        ui.label("大單參數").classes("text-xl font-bold")
        large_order_volume = (
            ui.input(label="張數", placeholder="預設 100 張", value="100")
            .props('type="number" min="1"')
            .classes("w-24")
            .bind_value(app.storage.user, "large_order_volume")
        )
        ui.label("或").classes("mx-3")
        large_order_amount = (
            ui.input(label="金額(萬)", placeholder="預設 10000 萬", value="10000")
            .props('type="number" min="1"')
            .classes("w-24")
            .bind_value(app.storage.user, "large_order_amount")
        )
        ui.button(
            "載入至表格",
            color="secondary",
            on_click=lambda: (
                (
                    reset_table(df, code_input.value.strip()),
                    reset_large_order_table(df),
                )
                if not df.empty
                else None
            ),
        ).classes("mx-auto my-4 font-bold")

    large_order_table_container = ui.column().classes("mx-auto")

ui.add_css(
    """
    .my-sticky-grid thead tr th {
        position: sticky;
        top: 0;
        z-index: 1;
        background-color: #eee;
    }
    
    body {
        background-color: #eee;
    }

    .upload-container {
        margin: 0 100px;
    }

    .nicegui-content {
        padding: 0 16px!important;
    }

    .ag-cell-centered {
        display: flex;
        justify-content: center; /* Centers horizontally */
        align-items: center; /* Centers vertically */
        user-select: text;
    }
"""
)

ui.run(
    title="Data Sioneer",
    host="0.0.0.0",
    port=8080,
    reload=False,
    show=False,
    storage_secret="Sinopac5888",
    reconnect_timeout=120
)
