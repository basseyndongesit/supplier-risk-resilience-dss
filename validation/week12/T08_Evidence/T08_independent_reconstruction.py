"""Independent diagnostic reconstruction of T08 using a documented 28-day, 30-day SMA model.
This is NOT the generator; disagreements are recorded, not hidden.
Usage: python T08_independent_reconstruction.py --db path/to/supplier_risk.db --audit path/to/T02.csv --output T08_results.csv
"""
import argparse,csv,sqlite3,datetime as dt
from collections import defaultdict

def date(s):return dt.date.fromisoformat(s)
def sim(start,rate,receipts,days=28):
    stock=float(start);unmet=0.;stockouts=0
    for day in range(1,days+1):
        stock+=receipts.get(day,0.) # receipts before demand
        short=max(0.,rate-stock)
        if short>1e-8:stockouts+=1
        unmet+=short
        stock=max(0.,stock-rate)
    return unmet,stockouts

def main(a):
    c=sqlite3.connect(a.db);c.row_factory=sqlite3.Row
    with open(a.audit,newline='',encoding='utf-8-sig') as f:cases=list({(int(r['PO_ID']),r['Review_Date']):r for r in csv.DictReader(f)}.values())
    rows=[]
    for x in cases:
        po=int(x['PO_ID']);review=x['Review_Date'];t=date(review)
        order=c.execute('select * from Purchase_Orders where PO_ID=?',(po,)).fetchone()
        item,loc=order['Item_ID'],order['Location_ID']
        inv=c.execute('select Available_Inventory from Inventory_Snapshots where Item_ID=? and Location_ID=? and Snapshot_Date=?',(item,loc,review)).fetchone()
        prior=(t-dt.timedelta(days=29)).isoformat()
        d=c.execute('select sum(Demand_Units) s,count(*) n from Demand_Observations where Item_ID=? and Location_ID=? and Demand_Date between ? and ?',(item,loc,prior,review)).fetchone()
        if inv is None or d['n']!=30:
            rows.append({'PO_ID':po,'Review_Date':review,'Result':'INSUFFICIENT_INPUT','Detail':'Missing inventory or incomplete 30-day demand'});continue
        rate=d['s']/30;receipts=defaultdict(float)
        # Assumption: all other POs expected in horizon arrive on promised date; target PO is shifted.
        for other in c.execute('select PO_ID,Promised_Delivery_Date,Order_Quantity from Purchase_Orders where Item_ID=? and Location_ID=? and Promised_Delivery_Date>? and Promised_Delivery_Date<=? and PO_Date<=?', (item,loc,review,(t+dt.timedelta(days=35)).isoformat(),review)):
            offset=(date(other['Promised_Delivery_Date'])-t).days
            receipts[offset]+=other['Order_Quantity']
        target_day=(date(order['Promised_Delivery_Date'])-t).days
        for delay in (3,5,7):
            base_receipts=dict(receipts)
            shifted=dict(receipts)
            shifted[target_day]=shifted.get(target_day,0)-order['Order_Quantity']
            shifted[target_day+delay]=shifted.get(target_day+delay,0)+order['Order_Quantity']
            b,bs=sim(inv['Available_Inventory'],rate,base_receipts)
            v,vs=sim(inv['Available_Inventory'],rate,shifted)
            observed=c.execute('select * from DSS_Assessments where PO_ID=? and Review_Date=? and Delay_Scenario_Days=?',(po,review,delay)).fetchone()
            if observed is None: continue
            delta=max(0,v-b)
            row={'PO_ID':po,'Review_Date':review,'Delay_Days':delay,'Starting_Inventory':inv['Available_Inventory'],'Daily_SMA':round(rate,6),'Baseline_Reconstructed':round(b,5),'Baseline_Stored':round(observed['Baseline_Unmet_Demand_Units'],5),'Incremental_Reconstructed':round(delta,5),'Incremental_Stored':round(observed['Incremental_Shortage_Units'],5),'Baseline_Stockout_Days_Reconstructed':bs,'Baseline_Stockout_Days_Stored':observed['Baseline_Stockout_Days'],'Result':'MATCH' if abs(b-observed['Baseline_Unmet_Demand_Units'])<.015 and abs(delta-observed['Incremental_Shortage_Units'])<.015 and bs==observed['Baseline_Stockout_Days'] else 'DIFFERENCE'}
            rows.append(row)
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with open(a.output,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    print('Cases:',len(cases),'Scenario rows:',len(rows),'Matches:',sum(r['Result']=='MATCH' for r in rows),'Differences:',sum(r['Result']=='DIFFERENCE' for r in rows),'Output:',a.output)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--db',required=True);p.add_argument('--audit',required=True);p.add_argument('--output',default='T08_Reconstruction_Results.csv');main(p.parse_args())
