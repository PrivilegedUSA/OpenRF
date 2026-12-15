#!/usr/bin/env python3
"""Deterministically generate Dart wire models from the published guest OpenAPI.
No third-party generator or network required. Unknown schema keywords fail generation.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / 'docs/api/guest-v1.openapi.json'
OUTPUT = ROOT / 'companion/lib/src/guest_models.g.dart'

def load():
    return json.loads(SCHEMA.read_text('utf-8'))

def model_name(schema):
    return schema['$ref'].rsplit('/', 1)[-1]

def dart_type(schema):
    if '$ref' in schema:
        return model_name(schema)
    if 'anyOf' in schema:
        return dart_type(schema['anyOf'][0]) + '?'
    if schema['type'] == 'array':
        return f"List<{dart_type(schema['items'])}>"
    return {'string':'String','boolean':'bool','integer':'int','number':'num'}[schema['type']]

def expression(schema, value, depth=0):
    if '$ref' in schema:
        return f'{model_name(schema)}.fromJson({value} as Map<String, Object?>)'
    if 'anyOf' in schema:
        return f'({value} == null ? null : {expression(schema["anyOf"][0],value,depth)})'
    if schema['type'] == 'array':
        var = f'item{depth}'
        return f'List<{dart_type(schema["items"])}>.unmodifiable(({value} as List<Object?>).map(({var}) => {expression(schema["items"],var,depth+1)}))'
    return f'{value} as {dart_type(schema)}'

def check_schema(item, all_names):
    allowed = {'$ref','type','properties','required','additionalProperties','items','anyOf','enum','minimum','pattern','minItems','maxItems'}
    if set(item)-allowed:
        raise ValueError(f'Unsupported schema keys: {set(item)-allowed}')
    if '$ref' in item:
        if set(item) != {'$ref'} or model_name(item) not in all_names or not item['$ref'].startswith('#/components/schemas/'):
            raise ValueError('Unsupported reference')
        return
    if 'anyOf' in item:
        if len(item['anyOf']) != 2 or item['anyOf'][1] != {'type':'null'}:
            raise ValueError('Only nullable unions supported')
        check_schema(item['anyOf'][0],all_names)
        return
    kind=item['type']
    if kind=='object':
        if (item.get('additionalProperties') is not False or not set(item['required']) <= set(item['properties'])):
            raise ValueError('Object must have bounded declared fields')
        for child in item['properties'].values():
            check_schema(child, all_names)
    elif kind=='array':
        check_schema(item['items'],all_names)
    elif kind not in {'string','boolean','integer','number','null'}:
        raise ValueError('Unsupported type')

def render():
    schemas=load()['components']['schemas']
    for item in schemas.values():
        check_schema(item,schemas)
    out=['// GENERATED FILE. Do not edit; python tools/generate_guest_dart.py.',
         '// OpenAPI SHA-256: '+hashlib.sha256(SCHEMA.read_bytes()).hexdigest(),
         "import 'dart:convert';", '', "import 'wire_validation.dart';", '',
         "final _schemas = (jsonDecode(r'''"+json.dumps(schemas,separators=(',',':'),sort_keys=True)+"''') as Map<String, Object?>);",
         '', 'abstract class GuestWireModel {',
         '  GuestWireModel(String name, Map<String, Object?> json)',
         '      : _value = validateWireModel(_schemas, name, json);',
         '  final Map<String, Object?> _value;',
         '  Map<String, Object?> toJson() => _value;',
         '}', '']
    for name,item in schemas.items():
        out.extend([f'final class {name} extends GuestWireModel {{',
                    f'  {name}.fromJson(Map<String, Object?> json) : super(\'{name}\', json);'])
        for key, child in item['properties'].items():
            field=''.join([key.split('_')[0],*(x.title() for x in key.split('_')[1:])])
            var=f"_value['{key}']"
            optional=key not in item['required']
            typ=dart_type(child)
            expr=expression(child,var)
            if optional:
                typ=typ.rstrip('?')+'?'
                expr=f'({var} == null ? null : {expr})'
            out.append(f'  {typ} get {field} => {expr};')
        out.extend(['}', ''])
    out.extend(['GuestWireModel decodeGuestWireModel(String name, Map<String, Object?> json) => switch (name) {', *(f"  '{name}' => {name}.fromJson(json)," for name in schemas), "  _ => throw const FormatException('Unknown guest wire model'),", '};', ''])
    return '\n'.join(out)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--output',type=Path,default=OUTPUT)
    args=parser.parse_args()
    output=render()
    if args.check:
        if args.output.read_text('utf-8') != output:
            raise SystemExit('Generated Dart models are stale; regenerate from OpenAPI.')
    else:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(output,'utf-8',newline='\n')
    print('Guest Dart models match OpenAPI.')
if __name__=='__main__':
    main()
