"""Phase 8: Power BI star-schema CSVs and an Excel summary workbook."""
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font, PatternFill

ROOT = Path(__file__).resolve().parents[1]
bi = ROOT/"powerbi/data"; bi.mkdir(parents=True, exist_ok=True)
p = pd.read_csv(ROOT/"data/processed/payments_clean.csv", parse_dates=["initiated_at"])
s = pd.read_csv(ROOT/"data/processed/anomaly_scores.csv")
f = p.merge(s, on="payment_id")
f["date"] = f.initiated_at.dt.date
f.to_csv(bi/"fact_payments.csv", index=False)
pd.read_csv(ROOT/"data/raw/customers.csv").drop(columns="country_code").to_csv(bi/"dim_customer.csv", index=False)
pd.read_csv(ROOT/"data/raw/countries.csv").to_csv(bi/"dim_destination.csv", index=False)
d = pd.DataFrame({"date":pd.date_range("2025-01-01","2026-11-30")})
d["year"], d["month_no"], d["month"] = d.date.dt.year, d.date.dt.month, d.date.dt.strftime("%Y-%m")
d.to_csv(bi/"dim_date.csv", index=False)

wb = Workbook(); wb.remove(wb.active)
def style(ws):
    for row in ws.iter_rows():
        for c in row: c.font = Font(name="Arial", bold=c.row == 1, color="FFFFFF" if c.row == 1 else "000000")
    for c in ws[1]: c.fill = PatternFill("solid", fgColor="1F3864")
    for col in ws.columns: ws.column_dimensions[col[0].column_letter].width = 22

m = p.merge(pd.read_csv(ROOT/"data/raw/customers.csv")[["customer_id","industry"]], on="customer_id")
for title, col in [("Country","destination_country"),("Industry","industry"),("Payment type","payment_type")]:
    g = m.assign(failed=m.status.eq("Failed")).groupby(col).agg(n=("payment_id","size"), failed=("failed","sum"),
        delayed=("delayed","sum"), value=("amount_usd","sum")).reset_index()
    ws = wb.create_sheet(title)
    ws.append([title,"Payments","Failed","Delayed","Value USD","Failure rate","Delay rate"])
    for i, r in enumerate(g.itertuples(index=False), 2):
        ws.append([r[0], int(r.n), int(r.failed), int(r.delayed), float(r.value),
                   f"=IFERROR(C{i}/B{i},0)", f"=IFERROR(D{i}/(B{i}-C{i}),0)"])
    last = ws.max_row
    ws.append(["Total", *[f"=SUM({c}2:{c}{last})" for c in "BCDE"],
               f"=IFERROR(C{last+1}/B{last+1},0)", f"=IFERROR(D{last+1}/(B{last+1}-C{last+1}),0)"])
    style(ws)
    for row in ws.iter_rows(min_row=2):
        for c in row[1:4]: c.number_format = "#,##0"
        row[4].number_format = "$#,##0"; row[5].number_format = row[6].number_format = "0.0%"
    ch = BarChart(); ch.title = f"Delay rate by {title.lower()}"
    ch.add_data(Reference(ws, min_col=7, min_row=1, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=2, max_row=last))
    ch.roundedCorners = False; ch.title.overlay = False; ch.legend = None
    ch.x_axis.delete = ch.y_axis.delete = False; ch.width, ch.height = 24, 9
    ws.add_chart(ch, f"A{last+4}")

top = f[f.is_flagged == 1].nlargest(100, "anomaly_score")
ws = wb.create_sheet("Alert queue")
cols = ["payment_id","customer_id","destination_country","amount_usd","initiated_at","anomaly_score"]
ws.append(cols)
for r in top[cols].itertuples(index=False): ws.append(list(r))
style(ws)
for row in ws.iter_rows(min_row=2):
    row[3].number_format = "$#,##0"; row[4].number_format = "yyyy-mm-dd hh:mm"; row[5].number_format = "0.000"
ws = wb.create_sheet("Notes", 0)
for line in ["Note","All data is synthetic; banks and companies are fictitious.",
             "Country risk scores, industry effects and FX rates are illustrative assumptions.",
             "Alert queue: top 100 Isolation Forest scores. Flags need human review and are not proof of wrongdoing."]:
    ws.append([line])
style(ws); ws.column_dimensions["A"].width = 100
wb.save(ROOT/"reports/payment_risk_report.xlsx")
print("Exports written")
