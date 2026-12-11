import io,json
import streamlit as st
import pandas as pd
from engine import *
st.set_page_config(page_title='MarketAnalytics Research',layout='wide')
st.title('MarketAnalytics | Research Intelligence')
st.caption('Local AI • Annual reports • Evidence-linked research')
model=st.sidebar.selectbox('Local model',['qwen3:8b','qwen3:14b','deepseek-r1:8b'])
files=st.file_uploader('Upload annual reports',type='pdf',accept_multiple_files=True)
metadata=[]
for i,f in enumerate(files):
 a,b,c=st.columns([3,2,1]); a.write(f.name); company=b.text_input('Company',key=f'c{i}'); year=c.text_input('Fiscal year',key=f'y{i}'); metadata.append((f,company,year))
if st.button('Extract and index reports',disabled=not files):
 if any(not c.strip() or not y.strip() for _,c,y in metadata):st.error('Enter company and fiscal year for every report.');st.stop()
 try:
  chunks=[]; coverage=[]
  with st.spinner('Extracting and indexing locally…'):
   for f,c,y in metadata:
    rows,missing,total=extract(f.getvalue(),c,y,f.name); chunks+=rows; coverage.append(dict(company=c,year=y,document=f.name,pages=total,empty_pages=str(missing),chunks=len(rows)))
   if not chunks:raise ValueError('No extractable text. Scanned PDFs need OCR.')
   st.session_state.chunks=chunks; st.session_state.vectors=index(chunks); st.session_state.coverage=coverage; st.session_state.results=[]
 except Exception as e:st.error(str(e))
if 'chunks' not in st.session_state:st.stop()
chunks=st.session_state.chunks; vectors=st.session_state.vectors
st.subheader('Document coverage');st.dataframe(st.session_state.coverage,hide_index=True)
st.warning('Retrieval samples relevant excerpts, not every page. Scanned pages and complex tables may be missed. Citation matching does not verify conclusions.')
mode=st.radio('Research mode',['Company / historical assessment','Competitor comparison','Ask reports'],horizontal=True)
question=st.text_area('Research question',value='What differentiates these businesses and what risks should we monitor?') if mode=='Ask reports' else ''
if st.button('Analyze'):
 import numpy as np
 groups={}
 for i,c in enumerate(chunks):groups.setdefault((c['company'],c['year'],c['document']),[]).append(i)
 jobs=[]
 for topic in ([question] if mode=='Ask reports' else TOPICS):
  for group,ids in groups.items():jobs.append((topic,ids))
 progress=st.progress(0); results=[]; failures=[]
 for n,(topic,ids) in enumerate(jobs):
  try:results+=analyze(topic,retrieve([chunks[i] for i in ids],vectors[ids],topic,k=2),model)
  except Exception as e:failures.append(f'{topic}: {e}')
  progress.progress((n+1)/len(jobs))
 st.session_state.results=results; st.session_state.failures=failures
 if mode=='Competitor comparison':st.info('Compare the evidence matrix across companies. No automatic winner ranking is imposed.')
for e in st.session_state.get('failures',[]):st.error(e)
rows=st.session_state.get('results',[])
if rows:
 df=pd.DataFrame(rows).drop_duplicates('finding_id');st.subheader('Evidence matrix');st.dataframe(df,hide_index=True)
 st.download_button('Structured JSON',df.to_json(orient='records',indent=2),'research.json','application/json')
 st.download_button('CSV',df.to_csv(index=False),'research.csv','text/csv')
 from docx import Document
 doc=Document();doc.add_heading('MarketAnalytics | Research assessment',0);doc.add_paragraph('AI-generated research. Citation matching is not independent verification.')
 for (company,year),g in df.groupby(['company','year']):
  doc.add_heading(f'{company} | {year}',1)
  for _,r in g.iterrows():
   doc.add_heading(r.topic,2);doc.add_paragraph(r.observation);doc.add_paragraph(r.interpretation);doc.add_paragraph('Counterevidence: '+r.counterevidence);doc.add_paragraph(f'{r.document}, PDF page {r.page}: {r.quote}');doc.add_paragraph(r.citation_status)
 buf=io.BytesIO();doc.save(buf);st.download_button('Word report',buf.getvalue(),'research.docx')
 st.subheader('BigQuery publication (optional)');st.caption('Explicit publication only. Uses Google Application Default Credentials; may incur cloud charges. Separate research table, no changes to fundamental tables.')
 table=st.text_input('Destination table','market-intelligence-us.fundamental_us.research_findings_v1')
 if st.button('Publish citation-matched findings'):
  try:
   from google.cloud import bigquery
   client=bigquery.Client(); valid=df[df.citation_status.str.startswith('Exact')].copy(); valid['page']=valid['page'].astype('Int64')
   if valid.empty:raise ValueError('No citation-matched findings to publish.')
   # Append-only audit records; downstream consumers deduplicate finding_id.
   schema=[bigquery.SchemaField(c,'INTEGER' if c=='page' else 'STRING') for c in valid.columns]
   job=client.load_table_from_json(json.loads(valid.to_json(orient='records')),table,job_config=bigquery.LoadJobConfig(schema=schema,write_disposition='WRITE_APPEND'));job.result();st.success(f'Published {len(valid)} rows. Repeated publications may duplicate finding IDs.')
  except Exception as e:st.error(str(e))
