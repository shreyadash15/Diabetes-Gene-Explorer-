from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet

def csv_bytes(df):
    return df.to_csv(index=False).encode('utf-8')

def pdf_report(title, fields):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles['Title']), Spacer(1, 12),
             Paragraph('Educational bioinformatics summary. Verify primary database records before interpretation.', styles['BodyText']),
             Spacer(1, 12)]
    rows = [['Field', 'Value']] + [[str(k), str(v)[:500]] for k, v in fields.items()]
    table = Table(rows, colWidths=[130, 360], repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#18324A')),
        ('TEXTCOLOR',(0,0),(-1,0),colors.white),
        ('GRID',(0,0),(-1,-1),0.4,colors.grey),
        ('VALIGN',(0,0),(-1,-1),'TOP'),
        ('PADDING',(0,0),(-1,-1),7)
    ]))
    story.append(table)
    doc.build(story)
    return buffer.getvalue()
