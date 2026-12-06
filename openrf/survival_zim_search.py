"""Bounded offline ZIM retrieval using temporary single-archive Kiwix readers."""
from __future__ import annotations
from .request_errors import RequestValidationError
from . import survival_documents as documents
from .survival_kiwix import KiwixReader

MAX_ARTICLES = 3
MAX_TEXT = 64 * 1024


def retrieve(library, relative, revision, query, tokenize):
    """Return candidate excerpts from one selected archive, not a new index.

    No navigation history or main reader changes. Fail explicitly if the
    selected archive cannot be searched; skipped unreadable articles are noted.
    """
    with documents.indexed(library, relative, revision, allow_zim=True) as (_, row, _identity):
        if row['format'] != 'zim':
            raise RequestValidationError('Select an indexed ZIM archive')
    terms = tokenize(query)
    if not terms:
        return [], 'No searchable keywords for ZIM retrieval.'
    # Preserve term order, omit common question words and cap query length.
    import re
    words = list(dict.fromkeys(w for w in re.findall(r'[\w]{2,}', query.casefold()) if w in terms))
    pattern = ' '.join(words[:8])[:200].strip()
    if not pattern:
        return [], 'No searchable keywords for ZIM retrieval.'
    reader = KiwixReader(library)
    excerpts, skipped = [], 0
    try:
        reader.start(relative)
        with documents.indexed(library, relative, revision, allow_zim=True):
            result = reader.search(pattern)
        for hit in result['results'][:MAX_ARTICLES]:
            try:
                raw = reader.article_html(hit['path'], result['root'], result['fingerprint'])
            except ValueError:
                skipped += 1
                continue
            text = documents.html_text(raw)
            limited = text[:MAX_TEXT]
            candidates = []
            for offset in range(0, len(limited), 1200):
                excerpt = limited[offset:offset+1500].strip()
                if not excerpt:
                    continue
                score = len(terms & tokenize(excerpt))
                if score:
                    candidates.append((score, offset, excerpt))
            candidates.sort(key=lambda x:x[0], reverse=True)
            for _, offset, excerpt in candidates[:2]:
                excerpts.append({'kind':'zim', 'title':hit['title'], 'text':excerpt,
                    'archive':relative, 'root':result['root'], 'fingerprint':result['fingerprint'],
                    'path':hit['path'], 'offset':offset, 'truncated':len(text)>MAX_TEXT,
                    'notice':'First 64 Ki characters of each of the top three search hits; not exhaustive.'})
        # Ensure selection still matches at the end, including after skipped hits.
        with documents.indexed(library, relative, revision, allow_zim=True):
            if reader.fingerprint(relative) != (result['root'],result['fingerprint']):
                raise RequestValidationError('Archive changed during retrieval; rescan')
        notice = f'{relative}: searched up to {MAX_ARTICLES} articles; {skipped} unreadable or oversized articles skipped.'
        if not result['results']:
            notice = f'{relative}: no article links returned; archive may lack a compatible search index.'
        return excerpts, notice
    finally:
        reader.close()
