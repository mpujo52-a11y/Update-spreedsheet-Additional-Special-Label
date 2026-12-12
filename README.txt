PAKET STREAMLIT + GOOGLE SHEETS UNTUK LOOKER STUDIO

FILE:
- app.py          : aplikasi Streamlit; upload Excel lalu tekan tombol sinkronisasi.
- daily_sync.py   : mengambil file Excel terbaru dari folder Google Drive dan menimpa worksheet tujuan.
- config.py       : isi ID Google Sheets, nama worksheet, lokasi JSON service account, dan ID folder Drive.
- requirements.txt: dependensi Python.

PERSIAPAN GOOGLE:
1. Buka Google Cloud Console dan buat/pilih project.
2. Aktifkan Google Sheets API dan Google Drive API.
3. Buat Service Account, buat JSON key, lalu simpan sebagai service_account.json di folder project.
4. Buka file Google Sheets tujuan dan Share kepada email service account sebagai Editor.
5. Share folder Google Drive sumber kepada email service account minimal sebagai Viewer.
6. Isi config.py:
   - GOOGLE_SHEET_ID: bagian di antara /d/ dan /edit pada URL Google Sheets.
   - WORKSHEET_NAME: nama tab/worksheet yang saat ini dipakai Looker Studio.
   - DRIVE_FOLDER_ID: bagian setelah /folders/ pada URL folder Drive.
7. Pastikan file Excel harian berada di folder tersebut. Script otomatis memilih file Excel dengan modified time paling baru.

JALANKAN STREAMLIT:
  pip install -r requirements.txt
  streamlit run app.py

JALANKAN SINKRONISASI OTOMATIS:
  python daily_sync.py

WINDOWS TASK SCHEDULER:
1. Buka Task Scheduler > Create Basic Task.
2. Atur trigger Daily dan jam yang diinginkan.
3. Action: Start a program.
4. Program/script: path ke python.exe (contoh: C:\Python312\python.exe).
5. Add arguments: "C:\lokasi\project\daily_sync.py"
6. Start in: folder project (contoh: C:\lokasi\project).
7. Simpan dan tes dengan Run.

PENTING:
- Script mengganti seluruh isi worksheet tujuan, bukan menambahkan baris ke bawah.
- Gunakan WORKSHEET_NAME yang sama dengan tab sumber Looker Studio agar koneksi tetap mengarah ke tab yang benar.
- File sumber harus berupa Excel .xlsx/.xls di folder Drive. Jika file sumber adalah Google Sheets native, script perlu disesuaikan.
- Untuk Streamlit Community Cloud, simpan kredensial JSON di Settings > Secrets dengan nama gcp_service_account, berupa isi JSON service account. Jangan upload atau publikasikan JSON key ke repository.
- Jangan menghapus/mengganti kolom yang digunakan chart atau calculated field Looker Studio. Jika struktur kolom berubah, periksa ulang field di Looker Studio.
