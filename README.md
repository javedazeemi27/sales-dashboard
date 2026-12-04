# Sales Dashboard (Karachi 1, 2, 3 and Hyderabad)

Upload the three daily reports, see the dashboard, and download Excel/PDF.

| Upload box | Reports |
|---|---|
| 1. Agency Structure | Agency - K1, K2, K3, Hyderabad (PQ_AM_MIS_005). Kept until a new one is uploaded. |
| 2. MBS Business Retention | Manager wise (010307) and Consultant wise (010308) |
| 3. Product Wise Business | Manager wise (010330) and Consultant wise |

## Run on a Windows PC (local copy)
1. Copy the folder to the PC and double-click `Setup (run once).bat`. It installs Python if needed,
   the libraries (in a private `.venv` folder) and Poppler (the PDF reader, in `tools/`),
   asks for the login password (saved in `.streamlit/secrets.toml`) and makes a Desktop icon.
2. Double-click **Sales Dashboard** on the Desktop. It opens at http://localhost:8501.
3. `Change Password.bat` changes the password. Data is kept in the `data` folder.
See `HOW TO INSTALL.txt` for the client steps.

## Run on Linux / cloud
```
sudo apt install poppler-utils     # provides pdftotext
pip install -r requirements.txt
APP_PASSWORD=yourpassword streamlit run app.py
```

## Files
- `parsers.py` reads each PDF report
- `combine.py` joins them by Agent Code and builds the reporting line from the Agency report
- `reports.py` builds the Region / Branch / Manager / Producer tables and writes Excel and PDF
- `analysis.py` daily comparison, month on month, manager ranking, inactive producers, new joiners
- `app.py` the web app (login, upload, dashboard, analysis, downloads)
- `ui.py` the look: dark theme, Pak Qatar colours, cards and charts (colours are at the top)
- `make_report.py` command line: `python3 make_report.py <folder with PDFs>`

Business = New Business (Investment), MTD and YTD, from the Retention reports.
Upload each day's reports (several days at once is fine); each file is saved under its own "As On" date, which the daily and monthly comparisons use.

Manager figures are taken as-is from the official Manager reports. Region and branch totals are the sum of producers.
