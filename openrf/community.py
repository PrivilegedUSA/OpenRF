"""Bounded local Community text feed, in the private participant store.

No owner data, credential material or other service is exposed by this module.
Callers serialize authorization and actions with the pairing session lock.
"""
from contextlib import closing
from datetime import datetime, timezone
import re

from .request_errors import RequestValidationError

MAX_POSTS = 512
MAX_PER_AUTHOR = 64
PAGE_SIZE = 50
MAX_TEXT = 1000
GRANT = 'community:feed'
MAX_COMMENTS_PER_POST = 16
MAX_COMMENT_TEXT = 500
MAX_REACTIONS_PER_POST = 64
REACTIONS = ('like', 'thanks', 'support')


class Community:
    def __init__(self, participants):
        self.store = participants
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS community_grants (participant_id TEXT PRIMARY KEY)')
            db.execute('''CREATE TABLE IF NOT EXISTS community_posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT, author_id TEXT NOT NULL,
                author_name TEXT NOT NULL, created_at TEXT NOT NULL, text TEXT NOT NULL)''')
            db.execute('CREATE INDEX IF NOT EXISTS community_posts_author ON community_posts(author_id)')
            if 'edited_at' not in {r[1] for r in db.execute('PRAGMA table_info(community_posts)')}:
                db.execute('ALTER TABLE community_posts ADD COLUMN edited_at TEXT')
            db.execute('''CREATE TABLE IF NOT EXISTS community_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL,
                author_id TEXT NOT NULL, author_name TEXT NOT NULL, created_at TEXT NOT NULL, text TEXT NOT NULL)''')
            db.execute('CREATE INDEX IF NOT EXISTS community_comments_post ON community_comments(post_id)')
            db.execute('''CREATE TABLE IF NOT EXISTS community_reactions (
                post_id INTEGER NOT NULL, participant_id TEXT NOT NULL, reaction TEXT NOT NULL,
                PRIMARY KEY(post_id,participant_id))''')

    def allowed(self, ident):
        with closing(self.store.connect()) as db:
            return self._allowed(db, ident)

    @staticmethod
    def _allowed(db, ident):
        return bool(db.execute('''SELECT 1 FROM community_grants g JOIN guest_participants_v2 p
            ON p.id=g.participant_id WHERE p.id=? AND p.revoked=0 AND p.enabled=1''', (ident,)).fetchone())

    def grants(self):
        with closing(self.store.connect()) as db:
            return {r[0] for r in db.execute("SELECT participant_id FROM community_grants")}

    def grant(self, ident, enabled):
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT 1 FROM guest_participants_v2 WHERE id=? AND revoked=0 AND (enabled=1 OR ?=0)', (ident,int(enabled))).fetchone():
                raise RequestValidationError('Participant must be active')
            if enabled:
                db.execute('INSERT OR IGNORE INTO community_grants VALUES (?)', (ident,))
            else:
                db.execute('DELETE FROM community_grants WHERE participant_id=?', (ident,))

    def forget(self, ident):
        with closing(self.store.connect()) as db, db:
            db.execute('DELETE FROM community_grants WHERE participant_id=?', (ident,))

    @staticmethod
    def post_id(value):
        if not isinstance(value, str) or not re.fullmatch(r'[1-9][0-9]{0,14}', value):
            raise RequestValidationError('Invalid post ID')
        return int(value)

    def feed(self, ident=None, before=None):
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN')
            if ident is not None and not self._allowed(db, ident):
                raise PermissionError('Community access required')
            rows = db.execute('''SELECT id,author_id,author_name,created_at,text,edited_at FROM community_posts
                WHERE (? IS NULL OR id < ?) ORDER BY id DESC LIMIT ?''', (before, before, PAGE_SIZE+1)).fetchall()
            posts = []
            for r in rows[:PAGE_SIZE]:
                post = dict(zip(('id','author_id','author_name','created_at','text','edited_at'), (str(r[0]), *r[1:])))
                post['comments'] = [dict(zip(('id','author_id','author_name','created_at','text'), (str(c[0]), *c[1:])))
                    for c in db.execute('SELECT id,author_id,author_name,created_at,text FROM community_comments WHERE post_id=? ORDER BY id', (r[0],))]
                post['reactions'] = dict.fromkeys(REACTIONS, 0)
                for reaction, count in db.execute('SELECT reaction,count(*) FROM community_reactions WHERE post_id=? GROUP BY reaction', (r[0],)):
                    if reaction in REACTIONS:
                        post['reactions'][reaction] = count
                mine = db.execute('SELECT reaction FROM community_reactions WHERE post_id=? AND participant_id=?', (r[0],ident)).fetchone()
                post['my_reaction'] = mine[0] if mine else None
                posts.append(post)
        return {'posts': posts, 'next_before': posts[-1]['id'] if len(rows)>PAGE_SIZE else None}

    @staticmethod
    def text(value, limit):
        if not isinstance(value, str):
            raise RequestValidationError('Content must be text')
        value = value.strip()
        if not 1 <= len(value) <= limit or any(not c.isprintable() and c != '\n' for c in value):
            raise RequestValidationError(f'Enter 1–{limit} printable characters (newlines allowed)')
        return value

    @staticmethod
    def now():
        return datetime.now(timezone.utc).isoformat(timespec='seconds')

    def publish(self, ident, text):
        text = self.text(text, MAX_TEXT)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if not self._allowed(db, ident):
                raise PermissionError('Community access required')
            name = db.execute('SELECT name FROM guest_participants_v2 WHERE id=?', (ident,)).fetchone()[0]
            if (db.execute('SELECT count(*) FROM community_posts').fetchone()[0] >= MAX_POSTS or
                    db.execute('SELECT count(*) FROM community_posts WHERE author_id=?', (ident,)).fetchone()[0] >= MAX_PER_AUTHOR):
                raise RequestValidationError('Post capacity reached; remove existing posts first')
            created = self.now()
            cur = db.execute('INSERT INTO community_posts(author_id,author_name,created_at,text) VALUES (?,?,?,?)', (ident,name,created,text))
            return {'id':str(cur.lastrowid),'author_id':ident,'author_name':name,'created_at':created,'text':text}

    def delete(self, value, ident=None):
        post_id = self.post_id(value)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if ident is not None and not self._allowed(db, ident):
                raise PermissionError('Community access required')
            result = db.execute('DELETE FROM community_posts WHERE id=? AND (? IS NULL OR author_id=?)', (post_id,ident,ident))
            if not result.rowcount:
                raise RequestValidationError('No removable post with that ID')
            db.execute('DELETE FROM community_comments WHERE post_id=?', (post_id,))
            db.execute('DELETE FROM community_reactions WHERE post_id=?', (post_id,))

    def edit(self, ident, value, text):
        post_id, text = self.post_id(value), self.text(text, MAX_TEXT)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if not self._allowed(db, ident):
                raise PermissionError('Community access required')
            edited = self.now()
            if not db.execute('UPDATE community_posts SET text=?,edited_at=? WHERE id=? AND author_id=?', (text,edited,post_id,ident)).rowcount:
                raise RequestValidationError('No editable post with that ID')
            return {'id':value,'text':text,'edited_at':edited}

    def comment(self, ident, value, text):
        post_id, text = self.post_id(value), self.text(text, MAX_COMMENT_TEXT)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if not self._allowed(db, ident):
                raise PermissionError('Community access required')
            if not db.execute('SELECT 1 FROM community_posts WHERE id=?', (post_id,)).fetchone():
                raise RequestValidationError('Post unavailable')
            if db.execute('SELECT count(*) FROM community_comments WHERE post_id=?', (post_id,)).fetchone()[0] >= MAX_COMMENTS_PER_POST:
                raise RequestValidationError('Comment capacity reached')
            name = db.execute('SELECT name FROM guest_participants_v2 WHERE id=?', (ident,)).fetchone()[0]
            created = self.now()
            cur = db.execute('INSERT INTO community_comments(post_id,author_id,author_name,created_at,text) VALUES (?,?,?,?,?)', (post_id,ident,name,created,text))
            return {'id':str(cur.lastrowid),'post_id':value,'author_id':ident,'author_name':name,'created_at':created,'text':text}

    def delete_comment(self, value, ident=None):
        comment_id = self.post_id(value)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if ident is not None and not self._allowed(db, ident):
                raise PermissionError('Community access required')
            if not db.execute('DELETE FROM community_comments WHERE id=? AND (? IS NULL OR author_id=?)', (comment_id,ident,ident)).rowcount:
                raise RequestValidationError('No removable comment with that ID')

    def react(self, ident, value, reaction):
        post_id = self.post_id(value)
        if reaction not in (*REACTIONS, 'none'):
            raise RequestValidationError('Invalid reaction')
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if not self._allowed(db, ident):
                raise PermissionError('Community access required')
            if not db.execute('SELECT 1 FROM community_posts WHERE id=?', (post_id,)).fetchone():
                raise RequestValidationError('Post unavailable')
            if reaction == 'none':
                db.execute('DELETE FROM community_reactions WHERE post_id=? AND participant_id=?', (post_id,ident))
            else:
                exists = db.execute('SELECT 1 FROM community_reactions WHERE post_id=? AND participant_id=?', (post_id,ident)).fetchone()
                if not exists and db.execute('SELECT count(*) FROM community_reactions WHERE post_id=?', (post_id,)).fetchone()[0] >= MAX_REACTIONS_PER_POST:
                    raise RequestValidationError('Reaction capacity reached')
                db.execute('INSERT INTO community_reactions VALUES (?,?,?) ON CONFLICT(post_id,participant_id) DO UPDATE SET reaction=excluded.reaction', (post_id,ident,reaction))
            return {'id':value,'my_reaction':None if reaction == 'none' else reaction}
