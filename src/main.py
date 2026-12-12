from pathlib import Path
import sys
import pandas as pd
import streamlit as st
import plotly.express as px

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data_sources import ncbi_gene, ensembl_gene, uniprot_protein
from src.analysis import protein_statistics
from src.reports import csv_bytes, pdf_report

st.set_page_config(page_title='Diabetes Gene Explorer', page_icon='🧬', layout='wide')
genes = pd.read_csv(ROOT / 'data' / 'genes.csv')
st.markdown('''<div style="padding:26px;border-radius:16px;background:linear-gradient(110deg,#102A43,#176B87);color:white">
<h1 style="color:white;margin:0">🧬 Diabetes Gene Explorer</h1>
<p style="margin:6px 0 0;color:#E4F1F5">Explore the molecular biology and diabetes relevance of ten human genes.</p></div>''', unsafe_allow_html=True)
st.caption('Educational bioinformatics project · Not a diagnostic or clinical decision tool')

page = st.sidebar.radio('Navigate', ['Overview', 'Gene explorer', 'Compare genes', 'About'])
if page == 'Overview':
    a,b,c = st.columns(3)
    a.metric('Genes included', len(genes))
    b.metric('Organism', 'Homo sapiens')
    c.metric('Live sources', 'NCBI · Ensembl · UniProt')
    st.subheader('Gene collection')
    st.dataframe(genes[['symbol','full_name','category','chromosome']], use_container_width=True, hide_index=True)
    st.plotly_chart(px.pie(genes, names='category', title='Functional categories'), use_container_width=True)

elif page == 'Gene explorer':
    symbol = st.selectbox('Choose a gene', genes.symbol.tolist())
    row = genes.loc[genes.symbol == symbol].iloc[0]
    st.title(f'{symbol} — {row.full_name}')
    st.write(row.summary)
    st.info(row.diabetes_relevance)
    if st.button('Fetch live database records', type='primary'):
        try:
            with st.spinner('Contacting public databases...'):
                st.session_state['record'] = {
                    'symbol':symbol, 'ncbi':ncbi_gene(symbol),
                    'ensembl':ensembl_gene(symbol), 'uniprot':uniprot_protein(symbol)
                }
        except Exception as e:
            st.error(f'Lookup failed: {e}. Check your internet connection and retry.')
    rec = st.session_state.get('record')
    if rec and rec['symbol'] == symbol:
        ncbi, ens, uni = rec['ncbi'], rec['ensembl'], rec['uniprot']
        fields = {'Gene':symbol, 'Full name':row.full_name, 'Summary':row.summary, 'Diabetes relevance':row.diabetes_relevance}
        t1,t2,t3 = st.tabs(['Gene details', 'Protein analysis', 'Database links'])
        with t1:
            if ens:
                st.subheader('Ensembl')
                x,y,z = st.columns(3)
                x.metric('Ensembl ID', ens.get('id','—'))
                y.metric('Chromosome', ens.get('seq_region_name','—'))
                z.metric('Biotype', ens.get('biotype','—'))
                if ens.get('start') and ens.get('end'):
                    coords = f"{ens.get('seq_region_name')}:{ens['start']:,}–{ens['end']:,}"
                    st.write('**Coordinates:**', coords)
                    fields['Ensembl coordinates'] = coords
            else:
                st.warning('No Ensembl record found.')
            if ncbi:
                st.write('**NCBI Gene ID:**', ncbi.get('uid','—'))
                st.write('**NCBI description:**', ncbi.get('description','—'))
                fields['NCBI Gene ID'] = ncbi.get('uid','')
            else:
                st.warning('No NCBI Gene record found.')
            st.warning('DNA sequence composition is not calculated from coordinates alone. A verified DNA sequence input is required for GC-content analysis.')
        with t2:
            if uni and uni.get('sequence'):
                stats = protein_statistics(uni['sequence'])
                st.subheader(uni.get('name') or 'UniProt protein')
                x,y,z = st.columns(3)
                x.metric('Protein length', f"{stats['length']} aa")
                y.metric('Molecular weight', f"{stats['molecular_weight']:,.2f} Da")
                z.metric('Theoretical pI', stats['isoelectric_point'])
                comp = pd.DataFrame({'Amino acid':list(stats['composition']), 'Percent':list(stats['composition'].values())})
                st.plotly_chart(px.bar(comp, x='Amino acid', y='Percent', title='Amino-acid composition'), use_container_width=True)
                st.download_button('Download protein FASTA', f">{symbol}|{uni['accession']}\n{uni['sequence']}\n", file_name=f'{symbol}.fasta')
                fields.update({'UniProt accession':uni.get('accession'), 'Protein length (aa)':stats['length'],
                               'Molecular weight (Da)':stats['molecular_weight'], 'Theoretical pI':stats['isoelectric_point']})
            else:
                st.warning('No UniProt protein sequence found for this gene.')
        with t3:
            if uni and uni.get('url'): st.markdown(f"- [UniProt record]({uni['url']})")
            if ens and ens.get('id'): st.markdown(f"- [Ensembl record](https://www.ensembl.org/Homo_sapiens/Gene/Summary?g={ens['id']})")
            if ncbi and ncbi.get('uid'): st.markdown(f"- [NCBI Gene record](https://www.ncbi.nlm.nih.gov/gene/{ncbi['uid']})")
        st.divider()
        st.download_button('Download PDF report', pdf_report(f'{symbol} Gene Report', fields),
                           file_name=f'{symbol}_report.pdf', mime='application/pdf')
        st.download_button('Download CSV report', csv_bytes(pd.DataFrame([fields])),
                           file_name=f'{symbol}_report.csv', mime='text/csv')

elif page == 'Compare genes':
    st.subheader('Compare gene profiles')
    chosen = st.multiselect('Select at least two genes', genes.symbol.tolist(), default=['INS','TCF7L2'])
    if len(chosen) >= 2:
        subset = genes[genes.symbol.isin(chosen)]
        st.dataframe(subset, use_container_width=True, hide_index=True)
        st.plotly_chart(px.bar(subset, x='symbol', color='category', title='Gene functional categories'), use_container_width=True)
        st.download_button('Download comparison CSV', csv_bytes(subset), file_name='gene_comparison.csv')
    else:
        st.info('Choose two or more genes.')

else:
    st.subheader('About this project')
    st.write('This project explores ten genes involved in insulin production, insulin signalling, pancreatic beta-cell function and glucose metabolism.')
    st.markdown('- [NCBI Gene](https://www.ncbi.nlm.nih.gov/gene/)\n- [Ensembl](https://www.ensembl.org/)\n- [UniProt](https://www.uniprot.org/)')
    st.write('Protein molecular weight, amino-acid composition and theoretical isoelectric point are calculated from retrieved sequences using Biopython. Public annotations can change. This tool is for education and research, not diagnosis.')
