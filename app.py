import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from google.oauth2.service_account import Credentials as SACredentials
from config import GOOGLE_SHEET_ID, WORKSHEET_NAME, SERVICE_ACCOUNT_FILE

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

def get_credentials():
    # Streamlit Cloud: simpan service account di Settings > Secrets
    if "gcp_service_account" in st.secrets:
        return SACredentials.from_service_account_info(
            dict(st.secrets["gcp_service_account"]), scopes=SCOPES
        )
    # Jalankan lokal: gunakan file JSON service account
    return Credentials.from_service_account_file(SERVICE_ACCOUNT_FILE, scopes=SCOPES)

def clean_dataframe(df):
    df = df.copy()
    # Kolom tanggal dari file contoh
    date_columns = ["Order Date", "Taken Date", "LPD", "PODD"]
    for col in date_columns:
        if col in df.columns:
            parsed = pd.to_datetime(df[col], errors="coerce")
            df[col] = parsed.dt.strftime("%Y-%m-%d")
            df[col] = df[col].fillna("")
    df = df.where(pd.notna(df), "")
    # Pastikan nilai pandas/numpy dapat dikirim ke Google Sheets
    return df.astype(object)

def write_to_google_sheet(df):
    creds = get_credentials()
    gc = gspread.authorize(creds)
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

    # Kirim bertahap agar request tidak terlalu besar
    chunk_size = 500
    for start in range(0, len(data), chunk_size):
        chunk = data[start:start + chunk_size]
        ws.update(
            range_name=f"A{start + 1}",
            values=chunk,
            value_input_option="USER_ENTERED",
        )
    return len(df), len(df.columns)

st.set_page_config(page_title="Looker Studio Data Sync", page_icon="📊", layout="wide")
st.title("📊 Looker Studio – Google Sheets Data Sync")
st.caption("Upload file Excel harian dan perbarui worksheet sumber Looker Studio.")

st.info(
    "Mode ini menjalankan sinkronisasi saat tombol ditekan. "
    "Untuk update otomatis tanpa membuka aplikasi, gunakan daily_sync.py "
    "bersama Windows Task Scheduler / cron."
)

# TEST GOOGLE SHEETS CONNECTION
if st.button("Test Google Sheets Connection"):
    try:
        creds = get_credentials()
        gc = gspread.authorize(creds)

        sh = gc.open_by_key(GOOGLE_SHEET_ID)

        st.success("Koneksi Google Sheets BERHASIL!")

        st.write("Nama Spreadsheet:", sh.title)

        worksheets = sh.worksheets()

        st.write("Daftar Worksheet:")
        for ws in worksheets:
            st.write("- " + ws.title)

    except Exception as e:
        st.error(f"Koneksi gagal: {e}")

uploaded_file = st.file_uploader("Pilih file Excel (.xlsx)", type=["xlsx"])
if uploaded_file:
    try:
        df = pd.read_excel(uploaded_file)
        st.success(f"File terbaca: {len(df):,} baris × {len(df.columns)} kolom")
        st.write("Preview data:")
        st.dataframe(df.head(20), use_container_width=True)

        if st.button("🔄 Update Google Sheets sekarang", type="primary"):
            with st.spinner("Mengirim data ke Google Sheets..."):
                cleaned = clean_dataframe(df)
                rows, cols = write_to_google_sheet(cleaned)
            st.success(
                f"Berhasil! {rows:,} baris dan {cols} kolom telah dikirim "
                f"ke worksheet '{WORKSHEET_NAME}'."
            )
    except Exception as e:
        st.error(f"Gagal membaca atau mengirim file: {e}")
