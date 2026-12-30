"""Bounded plain article text; no active HTML, embedded media or mandatory bootstrap import."""
import re

def article_text(value):
    from .steam_localized_projection import plain
    raw=str(value or '')[:200000]
    raw=re.sub(r'(?is)\[(img|previewyoutube|video)(?:=[^\]]*)?\].*?\[/\1\]',' ',raw)
    raw=re.sub(r'(?i)\[/?(?:p|h[1-6]|list|olist)\]|\[\*\]','\n',raw)
    raw=re.sub(r'\[[^\[\]]*\]','',raw)
    text=plain(raw,20001)
    return {'article':text[:20000],'article_truncated':len(text)>20000}
