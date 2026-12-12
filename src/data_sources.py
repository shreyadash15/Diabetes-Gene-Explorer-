import requests
from urllib.parse import quote

HEADERS = {'User-Agent': 'DiabetesGeneExplorer/1.0 educational project'}

def ncbi_gene(symbol):
    base = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
    r = requests.get(base + 'esearch.fcgi', params={'db':'gene','term':f'{symbol}[Gene Name] AND human[Organism]','retmode':'json'}, headers=HEADERS, timeout=25)
    r.raise_for_status()
    ids = r.json().get('esearchresult', {}).get('idlist', [])
    if not ids:
        return None
    r = requests.get(base + 'esummary.fcgi', params={'db':'gene','id':ids[0],'retmode':'json'}, headers=HEADERS, timeout=25)
    r.raise_for_status()
    return r.json().get('result', {}).get(ids[0])

def ensembl_gene(symbol):
    url = 'https://rest.ensembl.org/lookup/symbol/homo_sapiens/' + quote(symbol)
    r = requests.get(url, headers={**HEADERS, 'Content-Type':'application/json'}, timeout=25)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()

def uniprot_protein(symbol):
    url = 'https://rest.uniprot.org/uniprotkb/search'
    params = {'query':f'(gene_exact:{symbol}) AND (organism_id:9606)', 'format':'json', 'size':1, 'fields':'accession,protein_name,sequence'}
    r = requests.get(url, params=params, headers=HEADERS, timeout=25)
    r.raise_for_status()
    results = r.json().get('results', [])
    if not results:
        return None
    item = results[0]
    try:
        name = item['proteinDescription']['recommendedName']['fullName']['value']
    except (KeyError, TypeError):
        name = ''
    accession = item.get('primaryAccession')
    return {'accession':accession, 'name':name, 'sequence':item.get('sequence',{}).get('value',''),
            'url':f'https://www.uniprot.org/uniprotkb/{accession}' if accession else None}
