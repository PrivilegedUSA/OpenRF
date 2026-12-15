"""Local bounded direct messages; reports intentionally disclose one message to host."""
from contextlib import closing
import re
from .community import Community
from .request_errors import RequestValidationError

MAX_MESSAGES = 2048
MAX_SENT = 256
MAX_REPORTS = 128
PAGE = 50


class Messages:
    def __init__(self, community):
        self.community = community
        self.store = community.store
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('''CREATE TABLE IF NOT EXISTS community_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT NOT NULL, recipient TEXT NOT NULL,
                sender_name TEXT NOT NULL, recipient_name TEXT NOT NULL, created_at TEXT NOT NULL, text TEXT NOT NULL)''')
            db.execute('CREATE INDEX IF NOT EXISTS community_messages_sender ON community_messages(sender,id)')
            db.execute('CREATE INDEX IF NOT EXISTS community_messages_recipient ON community_messages(recipient,id)')
            db.execute('''CREATE TABLE IF NOT EXISTS community_blocks (owner TEXT NOT NULL, peer TEXT NOT NULL, PRIMARY KEY(owner,peer))''')
            db.execute('''CREATE TABLE IF NOT EXISTS community_reports (message_id INTEGER PRIMARY KEY, reported_at TEXT NOT NULL)''')

    @staticmethod
    def peer(value):
        if not isinstance(value,str) or not re.fullmatch(r'[0-9a-f]{32}',value):
            raise RequestValidationError('Invalid participant ID')
        return value

    def require(self, db, ident):
        if not self.community._allowed(db, ident):
            raise PermissionError('Community access required')

    @staticmethod
    def record(row):
        return dict(zip(('id','sender','recipient','sender_name','recipient_name','created_at','text'), (str(row[0]),*row[1:])))

    def inbox(self, ident, before=None):
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN')
            self.require(db, ident)
            rows = db.execute('''SELECT * FROM community_messages WHERE (sender=? OR recipient=?)
                AND (? IS NULL OR id<?) ORDER BY id DESC LIMIT ?''', (ident,ident,before,before,PAGE+1)).fetchall()
            peers = [{'id':r[0],'name':r[1]} for r in db.execute('''SELECT p.id,p.name FROM guest_participants_v2 p
                JOIN community_grants g ON g.participant_id=p.id WHERE p.id!=? AND p.enabled=1 AND p.revoked=0
                ORDER BY p.name,p.id''',(ident,))]
            blocks = [r[0] for r in db.execute('SELECT peer FROM community_blocks WHERE owner=? ORDER BY peer',(ident,))]
            messages = [self.record(r) for r in rows[:PAGE]]
            return {'messages':messages,'peers':peers,'blocked':blocks,'next_before':messages[-1]['id'] if len(rows)>PAGE else None}

    def send(self, ident, peer, text):
        peer, text = self.peer(peer), Community.text(text,1000)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self.require(db,ident)
            if peer==ident or not self.community._allowed(db,peer) or db.execute('''SELECT 1 FROM community_blocks
                WHERE (owner=? AND peer=?) OR (owner=? AND peer=?)''',(ident,peer,peer,ident)).fetchone():
                raise RequestValidationError('Recipient unavailable')
            if db.execute('SELECT count(*) FROM community_messages').fetchone()[0]>=MAX_MESSAGES or db.execute('SELECT count(*) FROM community_messages WHERE sender=?',(ident,)).fetchone()[0]>=MAX_SENT:
                raise RequestValidationError('Message capacity reached')
            names = dict(db.execute('SELECT id,name FROM guest_participants_v2 WHERE id IN (?,?)',(ident,peer)))
            created = Community.now()
            cur = db.execute('INSERT INTO community_messages(sender,recipient,sender_name,recipient_name,created_at,text) VALUES (?,?,?,?,?,?)',(ident,peer,names[ident],names[peer],created,text))
            return self.record((cur.lastrowid,ident,peer,names[ident],names[peer],created,text))

    def block(self, ident, peer, enabled):
        peer = self.peer(peer)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self.require(db,ident)
            if enabled:
                if peer==ident or not db.execute('SELECT 1 FROM guest_participants_v2 WHERE id=?',(peer,)).fetchone():
                    raise RequestValidationError('Participant unavailable')
                db.execute('INSERT OR IGNORE INTO community_blocks VALUES (?,?)',(ident,peer))
            else:
                db.execute('DELETE FROM community_blocks WHERE owner=? AND peer=?',(ident,peer))

    def report(self, ident, value):
        mid = Community.post_id(value)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self.require(db,ident)
            if not db.execute('SELECT 1 FROM community_messages WHERE id=? AND recipient=?',(mid,ident)).fetchone():
                raise RequestValidationError('Only received messages can be reported')
            if db.execute('SELECT 1 FROM community_reports WHERE message_id=?',(mid,)).fetchone():
                return
            if db.execute('SELECT count(*) FROM community_reports').fetchone()[0]>=MAX_REPORTS:
                raise RequestValidationError('Report capacity reached')
            db.execute('INSERT INTO community_reports VALUES (?,?)',(mid,Community.now()))

    def reports(self):
        with closing(self.store.connect()) as db:
            return [dict(self.record(r[:-1]),reported_at=r[-1]) for r in db.execute('''SELECT m.*,r.reported_at
                FROM community_reports r JOIN community_messages m ON m.id=r.message_id ORDER BY m.id DESC''')]

    def resolve(self, value, remove):
        mid = Community.post_id(value)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('DELETE FROM community_reports WHERE message_id=?',(mid,)).rowcount:
                raise RequestValidationError('Report unavailable')
            if remove:
                db.execute('DELETE FROM community_messages WHERE id=?',(mid,))

    def delete(self, ident, value):
        mid = Community.post_id(value)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self.require(db,ident)
            # Reported content is retained until the host resolves the report.
            if not db.execute('''DELETE FROM community_messages WHERE id=? AND sender=?
                AND NOT EXISTS (SELECT 1 FROM community_reports WHERE message_id=?)''',(mid,ident,mid)).rowcount:
                raise RequestValidationError('No removable message with that ID')

    def forget(self, ident):
        with closing(self.store.connect()) as db, db:
            db.execute('DELETE FROM community_blocks WHERE owner=? OR peer=?',(ident,ident))
