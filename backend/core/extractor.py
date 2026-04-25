import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).parents[1]))
def extract_pdf(pb,min_chars=50):
    import fitz;doc=fitz.open(stream=pb,filetype='pdf');pages,methods=[],set()
    for page in doc:
        raw=page.get_text('text').strip();ib=page.get_pixmap(dpi=300).tobytes('png')
        if len(raw)>=min_chars:pages.append({'text':raw,'image':ib,'method':'digital'});methods.add('digital')
        else:pages.append({'text':'','image':ib,'method':'ocr'});methods.add('ocr')
    doc.close();method='mixed' if len(methods)>1 else(methods.pop() if methods else 'digital');fp=pages[0] if pages else {}
    return {'pages':pages,'front_page':fp,'answer_pages':pages[1:] if len(pages)>1 else pages,
            'front_page_text':fp.get('text',''),'answer_text':'\n'.join(p.get('text','') for p in pages[1:]),
            'page_count':len(pages),'extraction_method':method}
