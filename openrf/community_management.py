"""Owner-only Community export and explicit, transactional age-based cleanup.

Never export direct messages, reports, credential data or individual reactions.
No scheduled deletion; pending reports are excluded from cleanup.
"""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from .community import Community, REACTIONS
from .request_errors import RequestValidationError


class Management:
    def __init__(self, store):
        self.store = store

    def summary(self):
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN')
            return {name: db.execute('SELECT count(*) FROM community_' + name).fetchone()[0]
                    for name in ('posts', 'comments', 'reactions', 'messages', 'reports')}

    def export_feed(self):
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN')
            posts = []
            for row in db.execute('SELECT id,author_name,created_at,text,edited_at FROM community_posts ORDER BY id'):
                ident = row[0]
                post = dict(zip(('id','author_name','created_at','text','edited_at'), (str(ident), *row[1:])))
                post['comments'] = [dict(zip(('id','author_name','created_at','text'), (str(c[0]), *c[1:])))
                                    for c in db.execute('SELECT id,author_name,created_at,text FROM community_comments WHERE post_id=? ORDER BY id', (ident,))]
                post['reactions'] = dict.fromkeys(REACTIONS, 0)
                for reaction, count in db.execute('SELECT reaction,count(*) FROM community_reactions WHERE post_id=? GROUP BY reaction', (ident,)):
                    if reaction in REACTIONS:
                        post['reactions'][reaction] = count
                posts.append(post)
        return {'format': 'openrf-community-feed', 'format_version': 1, 'exported_at': Community.now(), 'posts': posts}

    @staticmethod
    def cutoff(days):
        if type(days) is not int or not 1 <= days <= 3650:
            raise RequestValidationError('Retention age must be an integer from 1 to 3650 days')
        return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec='seconds')

    @staticmethod
    def candidates(db, cutoff):
        # A post with newer edits or comments stays intact. Reaction timestamps
        # do not exist in E2; reactions follow the parent post.
        posts = tuple(r[0] for r in db.execute('''SELECT p.id FROM community_posts p
            WHERE p.created_at < ? AND (p.edited_at IS NULL OR p.edited_at < ?)
            AND NOT EXISTS (SELECT 1 FROM community_comments c WHERE c.post_id=p.id AND c.created_at>=?)
            AND NOT EXISTS (SELECT 1 FROM community_photos f WHERE f.post_id=p.id AND f.created_at>=?)
            ORDER BY p.id''', (cutoff, cutoff, cutoff, cutoff)))
        comments = tuple(r[0] for p in posts for r in db.execute('SELECT id FROM community_comments WHERE post_id=? ORDER BY id', (p,)))
        reactions = tuple((p, *r) for p in posts for r in db.execute('SELECT participant_id,reaction FROM community_reactions WHERE post_id=? ORDER BY participant_id', (p,)))
        messages = tuple(r[0] for r in db.execute('''SELECT m.id FROM community_messages m WHERE m.created_at < ?
            AND NOT EXISTS (SELECT 1 FROM community_reports r WHERE r.message_id=m.id) ORDER BY m.id''', (cutoff,)))
        photos = tuple(r for p in posts for r in db.execute('SELECT id,approved FROM community_photos WHERE post_id=?', (p,)))
        return posts, comments, reactions, messages, photos

    @staticmethod
    def counts(snapshot):
        counts = dict(zip(('posts','comments','reactions','messages'), map(len, snapshot)))
        if snapshot[4]:
            counts['photos'] = len(snapshot[4])
        return counts

    def preview(self, days):
        cutoff = self.cutoff(days)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN')
            snapshot = self.candidates(db, cutoff)
        return cutoff, snapshot

    def apply(self, cutoff, expected):
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if self.candidates(db, cutoff) != expected:
                raise RequestValidationError('Retention candidates changed; preview again')
            posts, _, _, messages, _ = expected
            for ident in posts:
                db.execute('DELETE FROM community_comments WHERE post_id=?', (ident,))
                db.execute('DELETE FROM community_reactions WHERE post_id=?', (ident,))
                db.execute('DELETE FROM community_posts WHERE id=?', (ident,))
            for ident in messages:
                db.execute('DELETE FROM community_messages WHERE id=?', (ident,))
        return self.counts(expected)
