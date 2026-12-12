from Bio.SeqUtils.ProtParam import ProteinAnalysis
from collections import Counter

def protein_statistics(sequence):
    seq = ''.join(sequence.upper().split()).replace('*', '')
    seq = ''.join(x for x in seq if x in 'ACDEFGHIKLMNPQRSTVWY')
    if not seq:
        return None
    p = ProteinAnalysis(seq)
    return {
        'length': len(seq),
        'molecular_weight': round(p.molecular_weight(), 2),
        'isoelectric_point': round(p.isoelectric_point(), 2),
        'composition': {k: round(v * 100, 2) for k, v in p.get_amino_acids_percent().items()}
    }

def dna_statistics(sequence):
    seq = ''.join(sequence.upper().split()).replace('U', 'T')
    counts = Counter(x for x in seq if x in 'ATGC')
    valid = sum(counts.values())
    return {
        'length': len(seq),
        'gc_percent': round((counts['G'] + counts['C']) / valid * 100, 2) if valid else None,
        'base_counts': dict(counts)
    }
