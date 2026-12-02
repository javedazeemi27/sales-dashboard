"""Usage: python3 make_report.py <folder or PDFs...>  -> Excel + PDF in output/"""
import glob, os, sys
import combine as C, reports as R
args = sys.argv[1:] or ['../Sales Dash Board']
paths = [f for a in args for f in (sorted(glob.glob(os.path.join(a, '*.pdf'))) if os.path.isdir(a) else [a])]
data = C.build(paths)
t = R.build_tables(data)
os.makedirs('output', exist_ok=True)
base = f"output/Sales_Report_{data['as_on']}"
print(R.to_excel(t, data['as_on'], base + '.xlsx'))
print(R.to_pdf(t, data['as_on'], base + '.pdf'))
