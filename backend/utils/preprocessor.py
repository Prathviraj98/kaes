import re,unicodedata
def preprocess(t):
    t=unicodedata.normalize('NFKC',t);t=re.sub(r'[,;:!?]',' ',t)
    return ' '.join(x for x in t.split() if len(x)>1)
