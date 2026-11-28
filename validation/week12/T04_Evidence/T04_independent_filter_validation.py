"""Read-only independent SQL comparison for T04, no mutation of project DB."""
import csv, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent/'t04_work'))
from dss_core import review_queue, review_dates
DB=Path(__file__).parent/'t04_work'/'supplier_risk.db'
OUT=Path(__file__).parent/'T04_Independent_Filter_Results.csv'
SQL='''SELECT DISTINCT a.PO_ID FROM DSS_Assessments a JOIN Purchase_Orders p ON p.PO_ID=a.PO_ID JOIN Suppliers s ON s.Supplier_ID=p.Supplier_ID JOIN Items i ON i.Item_ID=p.Item_ID WHERE a.Review_Date=? AND (?='All' OR (?='Flagged' AND a.Management_Review_Flag=1) OR (?='Not flagged' AND a.Management_Review_Flag=0) OR (?='Undetermined' AND a.Management_Review_Flag IS NULL)) AND (? IS NULL OR s.Supplier_Name=?) AND (? IS NULL OR i.Item_Name=?)'''
con=sqlite3.connect(f'file:{DB}?mode=ro',uri=True)
dates=review_dates(DB)
indices=sorted(set([0,len(dates)//3,2*len(dates)//3,len(dates)-1]))
rows=[]
for di in indices:
 date=dates[di]; queue=review_queue(DB,date)
 for screening in ['All','Flagged','Not flagged','Undetermined']:
  q=queue if screening=='All' else queue.loc[(queue.Management_Review_Flag==1) if screening=='Flagged' else (queue.Management_Review_Flag==0) if screening=='Not flagged' else queue.Management_Review_Flag.isna()]
  suppliers=sorted(q.Supplier_Name.dropna().unique().tolist())
  for variant in range(4):
   supplier= None if variant in (0,2) or not suppliers else suppliers[(di+variant*7)%len(suppliers)]
   sub=q if supplier is None else q.loc[q.Supplier_Name==supplier]
   items=sorted(sub.Item_Name.dropna().unique().tolist())
   item=None if variant in (0,1) or not items else items[(di+variant*3)%len(items)]
   ui=sub if item is None else sub.loc[sub.Item_Name==item]
   expected={int(x[0]) for x in con.execute(SQL,(date,screening,screening,screening,screening,supplier,supplier,item,item))}
   actual=set(ui.PO_ID.astype(int))
   rows.append(dict(review_date=date,screening=screening,supplier=supplier or 'All',item=item or 'All',expected_count=len(expected),application_count=len(actual),missing_ids=';'.join(map(str,sorted(expected-actual))),extra_ids=';'.join(map(str,sorted(actual-expected))),result='PASS' if expected==actual else 'FAIL'))
with OUT.open('w',newline='',encoding='utf-8') as f:
 w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
print('Dates:',[dates[i] for i in indices]);print('Checks:',len(rows),'PASS:',sum(r['result']=='PASS' for r in rows),'FAIL:',sum(r['result']=='FAIL' for r in rows));print(OUT)
