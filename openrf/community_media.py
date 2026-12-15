"""Bounded, host-reviewed Community photo attachments; never serve originals."""
from contextlib import closing
from io import BytesIO
import re
import secrets
import warnings

from .community import Community
from .request_errors import RequestValidationError

MAX_UPLOAD = 4 * 1024 * 1024
MAX_STORED = 1024 * 1024
MAX_PIXELS = 8_000_000
MAX_PHOTOS = 32
MAX_PER_AUTHOR = 8


def available():
    try:
        from PIL import Image, ImageOps  # noqa: F401
        return True
    except ImportError:
        return False


def sanitize(raw):
    if not 0 < len(raw) <= MAX_UPLOAD:
        raise RequestValidationError('Photo exceeds upload limit')
    if not available():
        raise RequestValidationError('Optional Pillow photo support unavailable')
    from PIL import Image, ImageOps
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw), formats=['JPEG', 'PNG']) as im:
                if im.width * im.height > MAX_PIXELS or getattr(im, 'n_frames', 1) != 1:
                    raise ValueError('Unsupported image dimensions or animation')
                im.load()
                oriented = ImageOps.exif_transpose(im)
                oriented.thumbnail((1280, 1280))
                # A fresh image drops EXIF, GPS, text, ICC and other source metadata.
                clean = Image.new('RGB', oriented.size, 'white')
                rgba = oriented.convert('RGBA')
                clean.paste(rgba, mask=rgba.getchannel('A'))
                out = BytesIO()
                clean.save(out, format='JPEG', quality=82)
                data = out.getvalue()
                if len(data) > MAX_STORED:
                    raise ValueError('Normalized photo too large')
                return data, clean.width, clean.height
    except (OSError, ValueError, SyntaxError, OverflowError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise RequestValidationError('Invalid or unsupported JPEG/PNG photo') from exc


class Media:
    def __init__(self, community):
        self.community = community
        self.store = community.store
        with closing(self.store.connect()) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS community_photos (
                id TEXT PRIMARY KEY, post_id INTEGER NOT NULL UNIQUE, author_id TEXT NOT NULL,
                created_at TEXT NOT NULL, approved INTEGER NOT NULL DEFAULT 0,
                width INTEGER NOT NULL, height INTEGER NOT NULL, data BLOB NOT NULL)''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_photo_cascade AFTER DELETE ON community_posts
                BEGIN DELETE FROM community_photos WHERE post_id=OLD.id; END''')

    @staticmethod
    def metadata(row):
        return dict(zip(('id','post_id','created_at','approved','width','height','bytes'),
                        (row[0], str(row[1]), row[2], bool(row[3]), *row[4:])))

    def listing(self, ident=None):
        with closing(self.store.connect()) as db:
            if ident is not None and not self.community._allowed(db, ident):
                raise PermissionError('Community access required')
            return [self.metadata(r) for r in db.execute('''SELECT id,post_id,created_at,approved,width,height,length(data)
                FROM community_photos WHERE (? IS NULL OR approved=1 OR author_id=?) ORDER BY post_id DESC''', (ident,ident))]

    def upload(self, ident, post, normalized):
        post = Community.post_id(post)
        data, width, height = normalized
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if not self.community._allowed(db, ident):
                raise PermissionError('Community access required')
            if not db.execute('SELECT 1 FROM community_posts WHERE id=? AND author_id=?', (post,ident)).fetchone():
                raise RequestValidationError('Only your own post can receive a photo')
            if db.execute('SELECT 1 FROM community_photos WHERE post_id=?', (post,)).fetchone():
                raise RequestValidationError('Remove existing attachment first')
            if (db.execute('SELECT count(*) FROM community_photos').fetchone()[0] >= MAX_PHOTOS or
                    db.execute('SELECT count(*) FROM community_photos WHERE author_id=?', (ident,)).fetchone()[0] >= MAX_PER_AUTHOR):
                raise RequestValidationError('Photo capacity reached')
            photo = secrets.token_hex(16)
            created = Community.now()
            db.execute('INSERT INTO community_photos VALUES (?,?,?,?,0,?,?,?)', (photo,post,ident,created,width,height,data))
            return self.metadata((photo,post,created,0,width,height,len(data)))

    @staticmethod
    def validate_id(photo):
        if not isinstance(photo,str) or not re.fullmatch(r'[a-f0-9]{32}',photo):
            raise RequestValidationError('Invalid photo ID')

    def read(self, photo, ident=None):
        self.validate_id(photo)
        with closing(self.store.connect()) as db:
            if ident is not None and not self.community._allowed(db, ident):
                raise PermissionError('Community access required')
            row = db.execute('SELECT data FROM community_photos WHERE id=? AND (? IS NULL OR approved=1 OR author_id=?)', (photo,ident,ident)).fetchone()
            return row[0] if row else None

    def moderate(self, photo, approve=False, ident=None):
        self.validate_id(photo)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if ident is not None and (approve or not self.community._allowed(db,ident)):
                raise PermissionError('Community access required')
            if approve:
                cur = db.execute('UPDATE community_photos SET approved=1 WHERE id=?', (photo,))
            else:
                cur = db.execute('DELETE FROM community_photos WHERE id=? AND (? IS NULL OR author_id=?)', (photo,ident,ident))
            if not cur.rowcount:
                raise RequestValidationError('Photo unavailable')
