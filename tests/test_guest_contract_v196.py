"""Shared OpenAPI shape contract, actual HTTPS responses and generated Dart parity."""
import ast
import json
import math
from pathlib import Path
import re
import sys
import unittest
import secrets

from openrf import community_media, survival_tls
import test_companion_cache_v193 as fixture
import test_community_media_v178 as media

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT/'docs/api/guest-v1.openapi.json').read_text())
SCHEMAS = SPEC['components']['schemas']
API = '/api/guest/v1/'
FIXTURES = ROOT/'docs/api/guest-v1-fixtures.json'

def validate(schema, value, path='root'):
    """Test-only subset of JSON Schema used by the versioned wire contract."""
    if '$ref' in schema:
        return validate(SCHEMAS[schema['$ref'].split('/')[-1]], value, path)
    if 'anyOf' in schema:
        if value is not None:
            return validate(schema['anyOf'][0], value, path)
        return
    kind = schema['type']
    valid = {'object':lambda: type(value) is dict,'array':lambda:type(value) is list,
             'string':lambda:type(value) is str,'boolean':lambda:type(value) is bool,
             'integer':lambda:type(value) is int,'number':lambda:type(value) in (int,float) and math.isfinite(value),
             'null':lambda:value is None}[kind]
    if not valid():
        raise ValueError(path)
    if kind=='object':
        if not set(schema['required']) <= set(value) <= set(schema['properties']):
            raise ValueError(path)
        for name, item in value.items():
            validate(schema['properties'][name],item,path+'.'+name)
    if kind=='array':
        if not schema.get('minItems',0)<=len(value)<=schema.get('maxItems',len(value)):
            raise ValueError(path)
        for item in value:
            validate(schema['items'],item,path+'[]')
    if 'enum' in schema and not any(type(v) is type(value) and v==value for v in schema['enum']):
        raise ValueError(path)
    if 'minimum' in schema and value < schema['minimum']:
        raise ValueError(path)
    if 'pattern' in schema and not re.search(schema['pattern'],value):
        raise ValueError(path)

class ContractTests(unittest.TestCase):
    def test_fixture_parity_and_generator(self):
        fixtures=json.loads(FIXTURES.read_text())
        self.assertEqual(set(fixtures),set(SCHEMAS))
        for name, cases in fixtures.items():
            with self.subTest(model=name):
                validate(SCHEMAS[name],cases['valid'])
                for value in cases['invalid']:
                    with self.assertRaises(ValueError):
                        validate(SCHEMAS[name],value)
        sys.path.insert(0,str(ROOT/'tools'))
        try:
            from generate_guest_dart import render
            dart=render()
            for name in SCHEMAS:
                self.assertIn(f'final class {name} extends GuestWireModel',dart)
            generated=ROOT/'companion/lib/src/guest_models.g.dart'
            if generated.exists():
                self.assertEqual(dart,generated.read_text())
        finally:
            sys.path.pop(0)

    def test_route_inventory_and_request_fields(self):
        tree=ast.parse((ROOT/'openrf/guest_pairing.py').read_text())
        routes=set()
        action_fields=None
        for node in ast.walk(tree):
            if isinstance(node,ast.FunctionDef) and node.name=='community_post':
                for child in ast.walk(node):
                    if isinstance(child,ast.Assign) and isinstance(child.targets[0],ast.Name) and child.targets[0].id=='fields':
                        action_fields=ast.literal_eval(child.value.value)
            if isinstance(node,ast.Constant) and isinstance(node.value,str) and node.value.startswith(API):
                tail=node.value[len(API):]
                if tail and not tail.endswith('/') and not tail.startswith('community/rsvp_receipt/'):
                    routes.add(node.value)
        self.assertIsNotNone(action_fields)
        routes |= {API+'community/'+name for name in action_fields}
        routes |= {API+'community/'+name for name in ('event_route/{id}','photo/{id}','upload/{id}','rsvp_receipt/{epoch}/{operation_id}')}
        self.assertEqual(routes,set(SPEC['paths']))
        for action,fields in action_fields.items():
            operation=SPEC['paths'][API+'community/'+action]['post']
            ref=operation['requestBody']['content']['application/json']['schema']['$ref']
            self.assertEqual(set(SCHEMAS[ref.split('/')[-1]]['required']),fields)
        for path, methods in SPEC['paths'].items():
            for method,operation in methods.items():
                self.assertEqual(operation['security'],[] if path==API+'pair' else [{'guestBearer':[]}])
                self.assertIn(method,('get','post'))

    def test_pi_zip_excludes_companion(self):
        sys.path.insert(0,str(ROOT/'tools'))
        try:
            from build_release_zip import generated_path, check_name
            for parts in [('companion','lib','main.dart'),('.github','workflows','openrf-companion.yml')]:
                self.assertTrue(generated_path(parts))
                with self.assertRaises(ValueError):
                    check_name('project/'+'/'.join(parts))
        finally:
            sys.path.pop(0)

@unittest.skipUnless(survival_tls.available(),'OpenSSL required')
class ContractHTTPTests(unittest.TestCase):
    for name in ('setUp','start','request','invite','pair','joined','action','login','call','people',
                 'setup_people','owner','create','events','attach','prepared'):
        locals()[name]=getattr(fixture.CompanionCacheTests,name)
    api_base=fixture.CompanionCacheTests.api_base
    trail=fixture.CompanionCacheTests.trail

    def check(self, endpoint, *, key=None, data=None, path=None, raw=None, mime=None):
        path=path or API+endpoint
        method='POST' if data is not None or raw is not None else 'GET'
        spec=SPEC['paths'][API+endpoint][method.lower()]
        headers={'Authorization':'Bearer '+key} if key else {}
        if data is not None:
            validate(spec['requestBody']['content']['application/json']['schema'],data)
            headers['Content-Type']='application/json'; raw=json.dumps(data)
        elif raw is not None:
            headers['Content-Type']=mime
        status,body,received=self.request(path,method,raw,headers)
        expected=next(k for k in spec['responses'] if k!='default')
        self.assertEqual(status,int(expected),body)
        self.assertEqual(received['Cache-Control'],'no-store')
        content=spec['responses'][expected]['content']
        if 'image/jpeg' in content:
            self.assertEqual(received['Content-Type'],'image/jpeg')
            self.assertTrue(body.startswith(b'\xff\xd8'))
            return body
        payload=json.loads(body)
        validate(content['application/json']['schema'],payload,endpoint)
        self.covered.add(endpoint)
        return payload

    def test_actual_guest_shapes(self):
        self.covered=set()
        self.prepared()
        pair=self.check('pair',data={'code':self.invite('Contract Guest')})
        self.check('me',key=pair['key'])
        self.check('capabilities',key=pair['key'])
        self.check('capabilities',key=self.a)
        validate(SCHEMAS['BaseProfile'],self.profile)
        def op(name,data=None,key=None,path=None):
            return self.check('community/'+name,key=key or self.a,data=data,path=path)
        post=op('post',{'text':'Contract post'})['id']
        comment=op('comment',{'id':post,'text':'Reply'},self.b)['id']
        op('edit',{'id':post,'text':'Edited'})
        op('react',{'id':post,'reaction':'like'},self.b)
        op('feed')
        message=op('send_message',{'peer':self.bid,'text':'Hello'})['id']
        op('messages')
        op('report_message',{'id':message},self.b)
        op('delete_message',{'id':op('send_message',{'peer':self.bid,'text':'Remove me'})['id']})
        op('block',{'peer':self.bid})
        op('unblock',{'peer':self.bid})
        aid=op('album_create',{'title':'Trip'})['id']
        if community_media.available():
            photo=self.check('community/upload/{id}',key=self.a,path=API+'community/upload/'+post,raw=media.photo_bytes(),mime='image/png')['id']
            self.owner('community_photo_approve',photo)
            op('album_add',{'id':aid,'photo':photo})
            op('albums')
            self.check('community/photo/{id}',key=self.b,path=API+'community/photo/'+photo)
            op('album_remove_photo',{'id':aid,'photo':photo})
            op('delete_photo',{'id':photo})
        op('photos'); op('albums'); op('album_delete',{'id':aid})
        poll=self.owner('community_poll_create',{'kind':'movie','title':'Night','choices':['A','B']})['poll_id']
        op('poll_vote',{'id':poll,'choice':'0'}); op('polls')
        game=op('game_invite',{'peer':self.bid,'code':'ORF1 '+'a'*24+' I c'})['id']
        op('game_change',{'id':game,'choice':'accept'},self.b); op('games',key=self.b)
        op('event_rsvp',{'id':self.eid,'choice':'maybe'})
        op('event_checkin',{'id':self.eid,'choice':'withdraw'})
        op('events')
        op('event_route/{id}',path=API+'community/event_route/'+self.eid)
        intent=op('rsvp_prepare',{'event_id':self.eid,'operation_id':secrets.token_hex(16),'choice':'going'})['intent']
        receipt=op('rsvp_submit',intent)['receipt']
        self.assertEqual(op('rsvp_receipt/{epoch}/{operation_id}',path=API+'community/rsvp_receipt/'+intent['epoch']+'/'+intent['operation_id'])['receipt'],receipt)
        op('delete_comment',{'id':comment},self.b); op('delete',{'id':post})
        expected={p[len(API):] for p in SPEC['paths']} - {'community/photo/{id}'}
        if not community_media.available():
            expected-={'community/upload/{id}','community/album_add','community/album_remove_photo','community/delete_photo'}
        self.assertEqual(self.covered,expected)
