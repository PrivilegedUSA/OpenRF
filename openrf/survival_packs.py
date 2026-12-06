"""Curated English catalog selectors; no embedded download URLs or third-party content."""
from .request_errors import RequestValidationError
import re

# Explicit filename families only, not fuzzy description matches. Missing families remain visible.
FAMILIES = {
    'medical': ('WikiMed medical encyclopedia', r'(?:wikipedia_en_medicine|wikimed_en(?:_all)?)'),
    'repair': ('iFixit repair guides', r'ifixit_en(?:_all)?'),
    'appropriate': ('Appropedia appropriate technology', r'appropedia(?:\.org)?_en(?:_all)?'),
    'radio': ('Amateur Radio Stack Exchange', r'(?:ham\.stackexchange\.com|stackexchange_ham)_en(?:_all)?'),
    'electronics': ('Electronics Stack Exchange', r'(?:electronics\.stackexchange\.com|stackexchange_electronics)_en(?:_all)?'),
    'garden': ('Gardening Stack Exchange', r'(?:gardening\.stackexchange\.com|stackexchange_gardening)_en(?:_all)?'),
    'books': ('Wikibooks', r'wikibooks_en_all'),
    'wiki': ('English Wikipedia', r'wikipedia_en_all'),
    'dictionary': ('Wiktionary', r'wiktionary_en_all'),
    'travel': ('Wikivoyage', r'wikivoyage_en_all'),
    'gutenberg': ('Project Gutenberg', r'(?:gutenberg|gutenberg\.org)_en(?:_all)?'),
}
PACKS = {
    'essentials': ('Emergency essentials', ('medical','appropriate','repair','travel')),
    'medical': ('Medical and first aid', ('medical',)),
    'homestead': ('Homesteading and food', ('appropriate','garden','books')),
    'radio': ('Radio and communications', ('radio','electronics')),
    'repair': ('Repair and engineering', ('repair','electronics','books')),
    'power': ('Off-grid power', ('appropriate','electronics','books')),
    'education': ('Education and books', ('books','dictionary','gutenberg')),
    'complete': ('Comprehensive general knowledge', tuple(FAMILIES)),
}
SOURCES = [
    ('Ready.gov publications','https://www.ready.gov/publications','Emergency planning and preparedness'),
    ('CDC water emergencies','https://www.cdc.gov/water-emergency/','Water treatment and sanitation guidance'),
    ('Project Gutenberg','https://www.gutenberg.org/','Download EPUB or plain text books'),
    ('Hesperian Health Guides','https://hesperian.org/','Community health references; check access and license'),
    ('Appropedia','https://www.appropedia.org/','Appropriate technology and sustainability'),
    ('iFixit','https://www.ifixit.com/','Equipment repair guides; check archive and reuse terms'),
]

def select(items, packs, profile):
    if not isinstance(packs,list) or not packs or len(packs)>len(PACKS) or any(not isinstance(p,str) or p not in PACKS for p in packs) or len(set(packs))!=len(packs):
        raise RequestValidationError('Select one or more distinct known packs')
    if profile not in ('compact','illustrated'): raise RequestValidationError('Unknown edition preference')
    chosen = {}
    missing = []
    for key in dict.fromkeys(k for p in packs for k in PACKS[p][1]):
        label, family = FAMILIES[key]
        candidates=[]
        for item in items:
            m=re.fullmatch(f'(?:{family})(?:_(maxi|nopic|mini))?_([0-9]{{4}}-(?:0[1-9]|1[0-2]))\\.zim',item['filename'])
            if not m or not {'en','eng'}.intersection(item['languages']) or not isinstance(item['size_bytes'],int) or item['size_bytes']<=0: continue
            variant=m[1] or 'standard'
            order=('mini','nopic','standard','maxi') if profile=='compact' else ('maxi','standard','nopic','mini')
            candidates.append((order.index(variant),m[2],item))
        if not candidates:
            missing.append(label); continue
        # Prefer the requested edition type, then latest date, then deterministic ID.
        _,_,item=sorted(candidates,key=lambda c:(-c[0],c[1],c[2]['id']),reverse=True)[0]
        chosen[item['filename']]={**item,'family':label}
    return list(chosen.values()),missing
