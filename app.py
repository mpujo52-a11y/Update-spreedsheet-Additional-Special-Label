
import streamlit as st
import pandas as pd
import numpy as np
import gspread
import datetime

from decimal import Decimal
from google.oauth2.service_account import Credentials
from google.oauth2.service_account import Credentials as SACredentials

from config import (
    GOOGLE_SHEET_ID,
    WORKSHEET_NAME,
    SERVICE_ACCOUNT_FILE
)


# =====================================================
# CONFIGURATION
# =====================================================

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

CHUNK_SIZE = 500


# =====================================================
# GOOGLE AUTHENTICATION
# =====================================================

def get_credentials():

    # Streamlit Cloud Secrets
    if "gcp_service_account" in st.secrets:

        return SACredentials.from_service_account_info(
            dict(st.secrets["gcp_service_account"]),
            scopes=SCOPES
        )

    # Local environment
    return Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE,
        scopes=SCOPES
    )


# =====================================================
# GOOGLE SHEETS CONNECTION
# =====================================================

def get_google_sheet():

    creds = get_credentials()

    gc = gspread.authorize(creds)

    sh = gc.open_by_key(GOOGLE_SHEET_ID)

    return sh


# =====================================================
# DATA CLEANING
# =====================================================

def clean_dataframe(df):

    df = df.copy()

    # ---------------------------------------------
    # DATE COLUMNS
    # ---------------------------------------------

    date_columns = [
        "Order Date",
        "Taken Date",
        "LPD",
        "PODD"
    ]

    for col in date_columns:

        if col in df.columns:

            parsed = pd.to_datetime(
                df[col],
                errors="coerce"
            )

            df[col] = parsed.dt.strftime("%Y-%m-%d")

            df[col] = df[col].fillna("")


    # ---------------------------------------------
    # CONVERT ALL DATA TYPES
    # ---------------------------------------------

    def convert_value(value):

        # Empty / NaN
        if value is None:
            return ""

        if isinstance(value, (float, np.floating)) and np.isnan(value):
            return ""

        if pd.isna(value):
            return ""

        # Python time
        if isinstance(value, datetime.time):

            return value.strftime("%H:%M:%S")

        # Datetime
        if isinstance(value, (datetime.datetime, pd.Timestamp)):

            return value.strftime("%Y-%m-%d %H:%M:%S")

        # Date
        if isinstance(value, datetime.date):

            return value.strftime("%Y-%m-%d")

        # NumPy values
        if isinstance(value, np.generic):

            return convert_value(value.item())

        # Decimal
        if isinstance(value, Decimal):

            return float(value)

        # JSON-compatible primitive
        if isinstance(value, (str, int, float, bool)):

            return value

        # Fallback for unsupported types
        return str(value)


    for col in df.columns:

        df[col] = df[col].apply(convert_value)

    return df.astype(object)


# =====================================================
# GET OR CREATE WORKSHEET
# =====================================================

def get_worksheet(sh, df):

    try:

        ws = sh.worksheet(WORKSHEET_NAME)

    except gspread.WorksheetNotFound:

        ws = sh.add_worksheet(
            title=WORKSHEET_NAME,
            rows=max(len(df) + 10, 100),
            cols=max(len(df.columns) + 5, 26)
        )

    return ws


# =====================================================
# WRITE DATA TO GOOGLE SHEETS
# =====================================================

def write_to_google_sheet(df):

    sh = get_google_sheet()

    ws = get_worksheet(sh, df)

    # Prepare upload data
    data = [
        df.columns.tolist()
    ]

    data.extend(
        [list(row) for row in df.itertuples(
            index=False,
            name=None
        )]
    )

    total_rows = len(data)
    total_cols = len(df.columns)

    # Expand worksheet before uploading.
    # Existing data is preserved until clear().
    ws.resize(
        rows=max(total_rows, 1),
        cols=max(total_cols, 1)
    )

    # Clear old data only after the new data
    # has been prepared and validated.
    ws.clear()

    # Upload in chunks
    for start in range(0, total_rows, CHUNK_SIZE):

        chunk = data[start:start + CHUNK_SIZE]

        ws.update(
            range_name=f"A{start + 1}",
            values=chunk,
            value_input_option="USER_ENTERED"
        )

    return len(df), total_cols


# =====================================================
# STREAMLIT UI
# =====================================================

st.set_page_config(
    page_title="Looker Studio Data Sync",
    page_icon="📊",
    layout="wide"
)


# =====================================================
# HEADER
# =====================================================

st.title("📊 Looker Studio – Google Sheets Data Sync")

st.caption(
    "Upload file Excel harian dan perbarui worksheet "
    "sumber Looker Studio."
)

st.info(
    "Mode ini menjalankan sinkronisasi saat tombol ditekan. "
    "Untuk update otomatis tanpa membuka aplikasi, "
    "gunakan daily_sync.py bersama Windows Task Scheduler / cron."
)


# =====================================================
# GOOGLE SHEETS CONNECTION TEST
# =====================================================

st.subheader("🔌 Google Sheets Connection")

if st.button("Test Google Sheets Connection"):

    try:

        with st.spinner("Menghubungkan ke Google Sheets..."):

            sh = get_google_sheet()

            worksheets = sh.worksheets()

        st.success("Koneksi Google Sheets BERHASIL!")

        st.write("Nama Spreadsheet:", sh.title)

        st.write("Daftar Worksheet:")

        for ws in worksheets:

            st.write(f"- {ws.title}")

    except Exception as e:

        st.error(f"Koneksi gagal: {str(e)}")


# =====================================================
# EXCEL FILE UPLOAD
# =====================================================

st.divider()

st.subheader("📁 Upload Excel File")

uploaded_file = st.file_uploader(
    "Pilih file Excel (.xlsx)",
    type=["xlsx"]
)


if uploaded_file:

    try:

        # Read Excel
        df = pd.read_excel(
            uploaded_file,
            engine="openpyxl"
        )

        # Validate empty file
        if df.empty:

            st.warning("File Excel tidak memiliki data.")

            st.stop()

        # Remove unnamed empty columns
        df = df.loc[
            :,
            ~df.columns.astype(str).str.contains("^Unnamed")
        ]

        st.success(
            f"File terbaca: {len(df):,} baris × "
            f"{len(df.columns)} kolom"
        )


        # -----------------------------------------
        # DATA INFORMATION
        # -----------------------------------------

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Total Rows",
            f"{len(df):,}"
        )

        col2.metric(
            "Total Columns",
            len(df.columns)
        )

        col3.metric(
            "Total Cells",
            f"{len(df) * len(df.columns):,}"
        )


        # -----------------------------------------
        # PREVIEW DATA
        # -----------------------------------------

        st.subheader("👀 Data Preview")

        st.dataframe(
            df.head(20),
            use_container_width=True
        )


        # -----------------------------------------
        # COLUMN INFORMATION
        # -----------------------------------------

        with st.expander("Lihat Struktur Kolom"):

            column_info = pd.DataFrame({

                "Column Name": df.columns,

                "Data Type": [
                    str(dtype)
                    for dtype in df.dtypes
                ],

                "Non-Null Values": [
                    df[col].notna().sum()
                    for col in df.columns
                ]

            })

            st.dataframe(
                column_info,
                use_container_width=True
            )


        # -----------------------------------------
        # CLEAN DATA
        # -----------------------------------------

        cleaned = clean_dataframe(df)


        # -----------------------------------------
        # UPLOAD BUTTON
        # -----------------------------------------

        st.divider()

        st.subheader("🚀 Synchronization")

        st.write(
            f"Target Worksheet: **{WORKSHEET_NAME}**"
        )

        if st.button(
            "🔄 Update Google Sheets sekarang",
            type="primary",
            use_container_width=True
        ):

            try:

                with st.spinner(
                    "Mengirim data ke Google Sheets..."
                ):

                    rows, cols = write_to_google_sheet(
                        cleaned
                    )

                st.success(
                    f"Berhasil! {rows:,} baris dan "
                    f"{cols} kolom telah dikirim "
                    f"ke worksheet '{WORKSHEET_NAME}'."
                )

                st.balloons()

            except Exception as e:

                st.error(
                    f"Gagal mengirim data ke Google Sheets: {str(e)}"
                )


    except Exception as e:

        st.error(
            f"Gagal membaca atau memproses file: {str(e)}"
        )


# =====================================================
# FOOTER
# =====================================================

st.divider()

st.caption(
    "Looker Studio Data Sync | Powered by Streamlit + Google Sheets API"
)
