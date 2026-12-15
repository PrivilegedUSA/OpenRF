"""Collaborative albums reference approved photos, never duplicate image bytes."""
from contextlib import closing
import secrets
from .community import Community
from .community_media import Media
from .request_errors import RequestValidationError

MAX_ALBUMS = 16
MAX_PER_CREATOR = 4
MAX_ITEMS = 32


class Albums:
    def __init__(self, community):
        self.community = community
        self.store = community.store
        with closing(self.store.connect()) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS community_albums (
                id TEXT PRIMARY KEY, creator_id TEXT NOT NULL, title TEXT NOT NULL, created_at TEXT NOT NULL)''')
            db.execute('''CREATE TABLE IF NOT EXISTS community_album_items (
                position INTEGER PRIMARY KEY AUTOINCREMENT, album_id TEXT NOT NULL, photo_id TEXT NOT NULL,
                UNIQUE(album_id, photo_id))''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_album_photo_cleanup AFTER DELETE ON community_photos
                BEGIN DELETE FROM community_album_items WHERE photo_id=OLD.id; END''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_album_cleanup AFTER DELETE ON community_albums
                BEGIN DELETE FROM community_album_items WHERE album_id=OLD.id; END''')

    def check(self, db, ident):
        if ident is not None and not self.community._allowed(db, ident):
            raise PermissionError('Community access required')

    def listing(self, ident=None):
        with closing(self.store.connect()) as db:
            self.check(db, ident)
            albums = []
            for aid, creator, title, created in db.execute('SELECT id,creator_id,title,created_at FROM community_albums ORDER BY created_at DESC,id'):
                photos = [r[0] for r in db.execute('''SELECT p.id FROM community_album_items i JOIN community_photos p ON p.id=i.photo_id
                    WHERE i.album_id=? AND p.approved=1 ORDER BY i.position''', (aid,))]
                albums.append(dict(id=aid,creator_id=creator,title=title,created_at=created,photos=photos))
            return albums

    def own_photos(self, ident):
        with closing(self.store.connect()) as db:
            self.check(db,ident)
            return list(db.execute("SELECT id,post_id FROM community_photos WHERE approved=1 AND author_id=? ORDER BY post_id DESC", (ident,)))

    def create(self, ident, title):
        if not isinstance(title,str) or not 1 <= len(title.strip()) <= 80 or not title.isprintable():
            raise RequestValidationError('Invalid album title')
        try:
            title.encode('utf-8')
        except UnicodeError as exc:
            raise RequestValidationError('Invalid album title') from exc
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self.check(db,ident)
            if (db.execute('SELECT count(*) FROM community_albums').fetchone()[0]>=MAX_ALBUMS or
                db.execute('SELECT count(*) FROM community_albums WHERE creator_id=?',(ident,)).fetchone()[0]>=MAX_PER_CREATOR):
                raise RequestValidationError('Album capacity reached')
            aid=secrets.token_hex(16)
            db.execute('INSERT INTO community_albums VALUES (?,?,?,?)',(aid,ident,title.strip(),Community.now()))
            return {'id':aid}

    def change(self, ident, aid, photo=None, *, add=False):
        Media.validate_id(aid)
        if photo is not None:
            Media.validate_id(photo)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self.check(db,ident)
            album=db.execute('SELECT creator_id FROM community_albums WHERE id=?',(aid,)).fetchone()
            if not album:
                raise RequestValidationError('Album unavailable')
            if photo is None:
                if ident is not None and ident!=album[0]:
                    raise PermissionError('Album creator required')
                db.execute('DELETE FROM community_albums WHERE id=?',(aid,))
            else:
                owner=db.execute('SELECT author_id FROM community_photos WHERE id=? AND approved=1',(photo,)).fetchone()
                if not owner:
                    raise RequestValidationError('Approved photo required')
                if add:
                    if owner[0]!=ident:
                        raise PermissionError('Only your own approved photo can be added')
                    if db.execute('SELECT 1 FROM community_album_items WHERE album_id=? AND photo_id=?',(aid,photo)).fetchone():
                        return {'updated':True}
                    if db.execute('SELECT count(*) FROM community_album_items WHERE album_id=?',(aid,)).fetchone()[0]>=MAX_ITEMS:
                        raise RequestValidationError('Album full')
                    db.execute('INSERT INTO community_album_items(album_id,photo_id) VALUES (?,?)',(aid,photo))
                else:
                    if ident not in (None,owner[0],album[0]):
                        raise PermissionError('Album creator or photo author required')
                    db.execute('DELETE FROM community_album_items WHERE album_id=? AND photo_id=?',(aid,photo))
            return {'updated':True}
