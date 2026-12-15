"""Private, bounded invitations for existing ORF1 manual camp games; no move transport."""
from contextlib import closing
import re
import secrets
from .community import Community
from .community_messages import Messages
from .request_errors import RequestValidationError

MAX_INVITES = 64
MAX_SENT = 8
CODE = re.compile(r'ORF1 [0-9a-f]{24} I [ct]')


class Games:
    def __init__(self, community):
        self.community = community
        self.store = community.store
        with closing(self.store.connect()) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS community_game_invites (
                id TEXT PRIMARY KEY, sender TEXT NOT NULL, recipient TEXT NOT NULL,
                code TEXT NOT NULL, created_at TEXT NOT NULL, state TEXT NOT NULL,
                UNIQUE(sender,code))''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_game_forget AFTER DELETE ON guest_participants_v2
                BEGIN DELETE FROM community_game_invites WHERE sender=OLD.id OR recipient=OLD.id; END''')

    def require(self, db, ident):
        if not self.community._allowed(db, ident):
            raise PermissionError('Community access required')

    def available(self, db, ident, peer):
        return (ident != peer and self.community._allowed(db, peer) and not db.execute('''SELECT 1 FROM community_blocks
            WHERE (owner=? AND peer=?) OR (owner=? AND peer=?)''',(ident,peer,peer,ident)).fetchone())

    def create(self, ident, peer, code):
        peer = Messages.peer(peer)
        if not isinstance(code,str) or not CODE.fullmatch(code):
            raise RequestValidationError('Paste a Camp Games ORF1 invitation')
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self.require(db,ident)
            if not self.available(db,ident,peer):
                raise RequestValidationError('Recipient unavailable')
            existing=db.execute('SELECT id,recipient,state FROM community_game_invites WHERE sender=? AND code=?',(ident,code)).fetchone()
            if existing:
                if existing[1]==peer and existing[2]=='pending': return {'id':existing[0]}
                raise RequestValidationError('Game code already used; prepare a new game')
            if db.execute('SELECT count(*) FROM community_game_invites').fetchone()[0]>=MAX_INVITES or db.execute('SELECT count(*) FROM community_game_invites WHERE sender=?',(ident,)).fetchone()[0]>=MAX_SENT:
                raise RequestValidationError('Invitation capacity reached; remove finished invitations')
            iid=secrets.token_hex(16)
            db.execute('INSERT INTO community_game_invites VALUES (?,?,?,?,?,?)',(iid,ident,peer,code,Community.now(),'pending'))
            return {'id':iid}

    def listing(self, ident):
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN')
            self.require(db,ident)
            peers=[{'id':pid,'name':name} for pid,name in db.execute('SELECT id,name FROM guest_participants_v2 ORDER BY name,id') if self.available(db,ident,pid)]
            available={p['id'] for p in peers}
            invites=[]
            for iid,sender,recipient,code,created,state,name in db.execute('''SELECT i.*,p.name FROM community_game_invites i
                JOIN guest_participants_v2 p ON p.id=CASE WHEN i.sender=? THEN i.recipient ELSE i.sender END
                WHERE i.sender=? OR i.recipient=? ORDER BY i.created_at DESC,i.id''',(ident,ident,ident)):
                outgoing=sender==ident
                peer=recipient if outgoing else sender
                active=peer in available
                # Do not distribute handoff codes until the recipient consents; hide after blocking/revocation.
                invites.append(dict(id=iid,peer=peer,peer_name=name,outgoing=outgoing,game='chess' if code.endswith(' c') else 'tic-tac-toe',created_at=created,state=state,peer_available=active,code=code if active and state=='accepted' else None))
            return {'invites':invites,'peers':peers}

    def change(self, ident, iid, action):
        Messages.peer(iid)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self.require(db,ident)
            row=db.execute('SELECT sender,recipient,state FROM community_game_invites WHERE id=? AND (sender=? OR recipient=?)',(iid,ident,ident)).fetchone()
            if not row: raise RequestValidationError('Invitation unavailable')
            sender,recipient,state=row
            if action=='remove' and state!='pending':
                db.execute('DELETE FROM community_game_invites WHERE id=?',(iid,))
            elif state=='pending' and ((action=='cancel' and ident==sender) or (action in ('accept','decline') and ident==recipient)):
                if action=='accept' and not self.available(db,ident,sender): raise RequestValidationError('Sender unavailable')
                db.execute('UPDATE community_game_invites SET state=? WHERE id=?',({'accept':'accepted','decline':'declined','cancel':'cancelled'}[action],iid))
            else: raise RequestValidationError('Invalid invitation transition')
            return {'updated':True}

    def count(self):
        with closing(self.store.connect()) as db:
            return db.execute('SELECT count(*) FROM community_game_invites').fetchone()[0]
