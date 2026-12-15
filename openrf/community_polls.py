"""Host-published local polls. Only aggregate tallies and one's own vote leave storage."""
from contextlib import closing
import json
import secrets
from .community import Community
from .community_media import Media
from .request_errors import RequestValidationError

MAX_POLLS = 16
MAX_VOTES = 128


def label(value, limit):
    if not isinstance(value, str) or not value.isprintable() or not 1 <= len(value.strip()) <= limit:
        raise RequestValidationError('Invalid poll label')
    try:
        value.encode('utf-8')
    except UnicodeError as exc:
        raise RequestValidationError('Invalid poll label') from exc
    return value.strip()


class Polls:
    def __init__(self, community):
        self.community = community
        self.store = community.store
        with closing(self.store.connect()) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS community_polls (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, choices TEXT NOT NULL,
                created_at TEXT NOT NULL, closed INTEGER NOT NULL DEFAULT 0)''')
            db.execute('''CREATE TABLE IF NOT EXISTS community_poll_votes (
                poll_id TEXT NOT NULL, participant_id TEXT NOT NULL, choice INTEGER NOT NULL,
                PRIMARY KEY(poll_id,participant_id))''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_poll_cleanup AFTER DELETE ON community_polls
                BEGIN DELETE FROM community_poll_votes WHERE poll_id=OLD.id; END''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_poll_forget AFTER DELETE ON guest_participants_v2
                BEGIN DELETE FROM community_poll_votes WHERE participant_id=OLD.id; END''')

    def create(self, value):
        if not isinstance(value, dict) or set(value) != {'kind','title','choices'} or value['kind'] not in ('general','movie'):
            raise RequestValidationError('Invalid poll')
        title = label(value['title'],80)
        if not isinstance(value['choices'],list) or not 2 <= len(value['choices']) <= 6:
            raise RequestValidationError('Enter two to six choices')
        choices = [label(c,48) for c in value['choices']]
        if len(set(c.casefold() for c in choices)) != len(choices):
            raise RequestValidationError('Choices must be distinct')
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT count(*) FROM community_polls').fetchone()[0] >= MAX_POLLS:
                raise RequestValidationError('Poll capacity reached; remove an old poll')
            pid = secrets.token_hex(16)
            db.execute('INSERT INTO community_polls VALUES (?,?,?,?,?,0)',(pid,value['kind'],title,json.dumps(choices),Community.now()))
            return pid

    def listing(self, ident=None):
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN')
            if ident is not None and not self.community._allowed(db,ident):
                raise PermissionError('Community access required')
            result=[]
            for pid,kind,title,raw,created,closed in db.execute('SELECT * FROM community_polls ORDER BY created_at DESC,id'):
                choices=json.loads(raw); counts=[0]*len(choices); own=None
                for voter,choice in db.execute('SELECT participant_id,choice FROM community_poll_votes WHERE poll_id=?',(pid,)):
                    counts[choice]+=1
                    if voter==ident: own=choice
                item=dict(id=pid,kind=kind,title=title,choices=choices,created_at=created,closed=bool(closed),counts=counts)
                if ident is not None: item['my_vote']=own
                result.append(item)
            return result

    def vote(self, ident, pid, choice):
        Media.validate_id(pid)
        if choice not in ('0','1','2','3','4','5','withdraw'):
            raise RequestValidationError('Invalid vote')
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if not self.community._allowed(db,ident):
                raise PermissionError('Community access required')
            row=db.execute('SELECT choices,closed FROM community_polls WHERE id=?',(pid,)).fetchone()
            if not row or row[1]: raise RequestValidationError('Poll unavailable or closed')
            if choice=='withdraw':
                db.execute('DELETE FROM community_poll_votes WHERE poll_id=? AND participant_id=?',(pid,ident))
            else:
                n=int(choice)
                if n>=len(json.loads(row[0])): raise RequestValidationError('Invalid choice')
                if not db.execute('SELECT 1 FROM community_poll_votes WHERE poll_id=? AND participant_id=?',(pid,ident)).fetchone() and db.execute('SELECT count(*) FROM community_poll_votes WHERE poll_id=?',(pid,)).fetchone()[0]>=MAX_VOTES:
                    raise RequestValidationError('Poll ballot capacity reached')
                db.execute('INSERT INTO community_poll_votes VALUES (?,?,?) ON CONFLICT(poll_id,participant_id) DO UPDATE SET choice=excluded.choice',(pid,ident,n))
            return {'updated':True}

    def change(self, pid, *, remove=False):
        Media.validate_id(pid)
        with closing(self.store.connect()) as db, db:
            cursor=db.execute('DELETE FROM community_polls WHERE id=?' if remove else 'UPDATE community_polls SET closed=1 WHERE id=?',(pid,))
            if not cursor.rowcount: raise RequestValidationError('Poll unavailable')
