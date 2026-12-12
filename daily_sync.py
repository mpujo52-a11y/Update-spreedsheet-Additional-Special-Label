"""
Jalankan file ini setiap hari menggunakan Windows Task Scheduler atau cron.
Script mencari file Excel terbaru di folder Google Drive, lalu mengganti isi
worksheet tujuan dengan data dari file tersebut.
"""
import io
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
from config import (
    GOOGLE_SHEET_ID, WORKSHEET_NAME, SERVICE_ACCOUNT_FILE, DRIVE_FOLDER_ID
)

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.readonly",
]

def get_latest_excel(drive):
    query = (
        f"'{DRIVE_FOLDER_ID}' in parents and trashed = false and "
        "(mimeType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' "
        "or mimeType='application/vnd.ms-excel')"
    )
    result = drive.files().list(
        q=query,
        pageSize=100,
        orderBy="modifiedTime desc",
        fields="files(id,name,mimeType,modifiedTime)",
        supportsAllDrives=True,
        includeItemsFromAllDrives=True,
    ).execute()
    files = result.get("files", [])
    if not files:
        raise RuntimeError("Tidak ditemukan file Excel di folder Google Drive sumber.")
    return files[0]

def download_drive_file(drive, file_id):
    request = drive.files().get_media(fileId=file_id, supportsAllDrives=True)
    buffer = io.BytesIO()
    downloader = MediaIoBaseDownload(buffer, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    buffer.seek(0)
    return buffer

def clean_dataframe(df):
    df = df.copy()
    for col in ["Order Date", "Taken Date", "LPD", "PODD"]:
        if col in df.columns:
            parsed = pd.to_datetime(df[col], errors="coerce")
            df[col] = parsed.dt.strftime("%Y-%m-%d").fillna("")
    return df.where(pd.notna(df), "").astype(object)

def write_to_google_sheet(df, gc):
    sh = gc.open_by_key(GOOGLE_SHEET_ID)
    try:
        ws = sh.worksheet(WORKSHEET_NAME)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(
            title=WORKSHEET_NAME,
            rows=max(len(df) + 10, 100),
            cols=max(len(df.columns) + 5, 26),
        )
    data = [df.columns.tolist()] + df.values.tolist()
    ws.clear()
    ws.resize(rows=max(len(data), 1), cols=max(len(df.columns), 1))
    for start in range(0, len(data), 500):
        ws.update(
            range_name=f"A{start + 1}",
            values=data[start:start + 500],
            value_input_option="USER_ENTERED",
        )

def main():
    creds = Credentials.from_service_account_file(SERVICE_ACCOUNT_FILE, scopes=SCOPES)
    drive = build("drive", "v3", credentials=creds, cache_discovery=False)
    gc = gspread.authorize(creds)

    latest = get_latest_excel(drive)
    print(f"Mengunduh file terbaru: {latest['name']} ({latest['modifiedTime']})")
    content = download_drive_file(drive, latest["id"])
    df = pd.read_excel(content)
    df = clean_dataframe(df)
    write_to_google_sheet(df, gc)
    print(
        f"SELESAI: {len(df):,} baris × {len(df.columns)} kolom "
        f"dari '{latest['name']}' telah disinkronkan."
    )

if __name__ == "__main__":
    main()
