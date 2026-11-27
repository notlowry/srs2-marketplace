"""DOCX из русского исходника docs/REPORT.md; без подмены тестовых результатов.

Зависимости оформления: python-docx==1.2.0, Pillow==11.3.0.
PDF создаётся офисным приложением, отдельно от этого генератора.
"""
import argparse
from pathlib import Path
import re
from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]

def cell_text(s):
    return re.sub(r'`([^`]+)`',r'\1',s).replace('**','')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',default='artifacts/private/final/SRS2_FINAL_REPORT.docx');args=parser.parse_args()
    text=(ROOT/'docs/REPORT.md').read_text()
    assert '{{' not in text, 'Исходник отчёта должен содержать реальные результаты, а не заполнители блоков'
    d=Document();s=d.sections[0]
    def section(sec):
        sec.page_width=Cm(21);sec.page_height=Cm(29.7);sec.left_margin=Cm(3);sec.right_margin=Cm(1);sec.top_margin=Cm(2);sec.bottom_margin=Cm(2.5);sec.footer_distance=Cm(1.25)
    section(s)
    normal=d.styles['Normal'];normal.font.name='Times New Roman';normal.font.size=Pt(14);normal.font.color.rgb=RGBColor(0,0,0)
    pf=normal.paragraph_format;pf.line_spacing=1;pf.first_line_indent=Cm(1.25);pf.space_after=Pt(0);pf.widow_control=True
    for name in ['Heading 1','Heading 2','Heading 3','Caption','TOC 1','TOC 2']:
        try:style=d.styles[name]
        except KeyError:style=d.styles.add_style(name,1)
        style.font.name='Times New Roman';style.font.size=Pt(14);style.font.color.rgb=RGBColor(0,0,0)
        style.paragraph_format.line_spacing=1;style.paragraph_format.space_after=Pt(6);style.paragraph_format.first_line_indent=Cm(1.25)
        if name.startswith('Heading'):style.font.bold=True;style.paragraph_format.keep_with_next=True;style.paragraph_format.space_before=Pt(12)
    d.core_properties.author='';d.core_properties.last_modified_by='';d.core_properties.title='СРС2. Высоконагруженный онлайн-маркетплейс';d.core_properties.subject='Реализация и проверка backend';d.core_properties.comments=''
    from datetime import datetime, timezone
    d.core_properties.created=datetime.now(timezone.utc)
    # Первая страница зарезервирована под титул; без текста и номера.
    d.add_page_break()
    p=d.add_paragraph('СОДЕРЖАНИЕ');p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Cm(0)
    p=d.add_paragraph();p.paragraph_format.first_line_indent=Cm(0)
    for typ,body in [('begin',None),(None,' TOC \\o "1-2" \\h \\z \\u '),('separate',None)]:
        r=OxmlElement('w:r');el=OxmlElement('w:fldChar' if typ else 'w:instrText')
        if typ:el.set(qn('w:fldCharType'),typ)
        else:el.text=body;el.set(qn('xml:space'),'preserve')
        r.append(el);p._p.append(r)
    p.add_run('Обновить оглавление')
    r=OxmlElement('w:r');el=OxmlElement('w:fldChar');el.set(qn('w:fldCharType'),'end');r.append(el);p._p.append(r)
    s=d.add_section(WD_SECTION_START.NEW_PAGE);section(s);s.footer.is_linked_to_previous=False
    p=s.footer.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Cm(0)
    fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');p._p.append(fld)
    # Нумерация продолжается, титул и содержание входят в счёт.
    first=True;lines=text.splitlines();i=0;appendix=False
    def format_para(p,center=False):
        p.alignment=WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.JUSTIFY
    def plain(s):
        p=d.add_paragraph(cell_text(s));format_para(p);return p
    while i<len(lines):
        line=lines[i].strip();i+=1
        if not line:continue
        if line.startswith('# '):
            heading=line[2:]
            p=d.add_paragraph(heading,'Heading 1')
            if not first:p.paragraph_format.page_break_before=True
            first=False;appendix=heading.startswith('ПРИЛОЖЕНИЕ');continue
        if line.startswith('## '):d.add_paragraph(line[3:],'Heading 2');continue
        if line.startswith('!['):
            m=re.match(r'!\[(.*?)\]\((.*?)\)',line);assert m,line
            path=ROOT/'docs'/m[2];assert path.is_file(),path
            p=d.add_paragraph();p.paragraph_format.first_line_indent=Cm(0);p.paragraph_format.keep_with_next=True;p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            w,h=Image.open(path).size;maxw=17;maxh=21 if appendix else 18
            width=min(maxw,maxh*w/h)
            p.add_run().add_picture(str(path),width=Cm(width))
            p=d.add_paragraph(m[1]);p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Cm(0);p.paragraph_format.space_after=Pt(6)
            continue
        if line.startswith('```'):
            block=[]
            while i<len(lines) and not lines[i].startswith('```'):block.append(lines[i]);i+=1
            i+=1
            for item in block:
                p=d.add_paragraph(item);p.paragraph_format.first_line_indent=Cm(0);p.alignment=WD_ALIGN_PARAGRAPH.LEFT
                p.paragraph_format.space_after=Pt(0)
                for run in p.runs:run.font.size=Pt(12)
            continue
        if line.startswith('|'):
            rows=[line]
            while i<len(lines) and lines[i].strip().startswith('|'):rows.append(lines[i].strip());i+=1
            values=[[cell_text(s.strip()) for s in row.split('|')[1:-1]] for row in rows if not re.match(r'^\|\s*[-:]+',row)]
            table=d.add_table(rows=1,cols=len(values[0]));table.style='Table Grid';table.autofit=False
            widths=([4.5,7.5,5] if len(values[0])==3 else [4.5,5,4.5,3] if len(values[0])==4 else [17/len(values[0])]*len(values[0]))
            if values[0][0]=='ID':widths=[1.2,5,10.8]
            if values[0][0].startswith('ID и'):widths=[5,7,5]
            if values[0][0]=='№':widths=[1,10,6]
            for col,w in zip(table.columns,widths):col.width=Cm(w)
            for rid,row in enumerate(values):
                cells=table.rows[0].cells if rid==0 else table.add_row().cells
                for c,value,w in zip(cells,row,widths):
                    c.width=Cm(w);p=c.paragraphs[0];p.paragraph_format.first_line_indent=Cm(0);p.paragraph_format.space_after=Pt(3);p.alignment=WD_ALIGN_PARAGRAPH.LEFT
                    # Мягкие возможности переноса длинных идентификаторов.
                    value=value.replace('/','/\u200b').replace('_','_\u200b')
                    run=p.add_run(value);run.font.size=Pt(12 if rid==0 else 14);run.bold=rid==0
                pr=table.rows[rid]._tr.get_or_add_trPr();pr.append(OxmlElement('w:cantSplit'))
                if rid==0:pr.append(OxmlElement('w:tblHeader'))
                for c in cells:
                    for para in c.paragraphs:
                        if rid==0 or len(values)<=5 and rid<len(values)-1:para.paragraph_format.keep_with_next=True
            d.add_paragraph().paragraph_format.space_after=Pt(0);continue
        if line.startswith('Таблица '):
            p=plain(line);p.paragraph_format.first_line_indent=Cm(0);p.paragraph_format.keep_with_next=True;p.alignment=WD_ALIGN_PARAGRAPH.LEFT;continue
        # Markdown абзац занимает несколько строк только при явном продолжении.
        para=[line]
        while i<len(lines) and lines[i].strip() and not lines[i].startswith(('#','!','|','```','Таблица ')):para.append(lines[i].strip());i+=1
        plain(' '.join(para))
    settings=d.settings.element;update=OxmlElement('w:updateFields');update.set(qn('w:val'),'true');settings.append(update)
    # Язык задаётся явно, чтобы переносы/проверка правописания были русскими.
    for style in d.styles:
        if style.type==1:
            lang=OxmlElement('w:lang');lang.set(qn('w:val'),'ru-RU');style.element.get_or_add_rPr().append(lang)
    target=ROOT/args.output;target.parent.mkdir(parents=True,exist_ok=True);d.save(str(target))
    (ROOT/'artifacts/private/final/report-resolved.md').write_text(text)
    print(target)

if __name__=='__main__':main()
