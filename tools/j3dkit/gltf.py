import json
import os
from pathlib import Path

import numpy as np
from PIL import Image

from .atlas import Atlas

COMPONENT_TYPES = {5120: 'b', 5121: 'B', 5122: 'h', 5123: 'H', 5125: 'I', 5126: 'f'}
COMPONENT_COUNTS = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def read_accessor(g, buf, index):
    a = g['accessors'][index]
    view = g['bufferViews'][a['bufferView']]
    count = COMPONENT_COUNTS[a['type']]
    offset = view.get('byteOffset', 0) + a.get('byteOffset', 0)
    dtype = '<' + COMPONENT_TYPES[a['componentType']]
    return np.frombuffer(buf, dtype=dtype, count=a['count'] * count, offset=offset).reshape(
        a['count'], count
    )


def map_weights(joints, weights, joint_names, joint_map, max_influences=4, min_weight=0.02):
    out = {}
    for j, w in zip(joints, weights):
        if w <= 0:
            continue
        target = joint_map(joint_names[j])
        out[target] = out.get(target, 0) + w
    top = sorted(out.items(), key=lambda kv: -kv[1])[:max_influences]
    top = [(j, w) for j, w in top if w >= min_weight] or top[:1]
    total = sum(w for _, w in top)
    return {j: w / total for j, w in top}


def load_atlas(g, root, slots, width, height):
    atlas = Atlas(width, height, slots)
    for texture in slots:
        uri = g['images'][g['textures'][texture]['source']]['uri']
        atlas.add(texture, Image.open(os.path.join(root, uri)))
    return atlas


def load_skinned_gltf(root, joint_map, scale, atlas_slots, atlas_size, keep_node=None, finish=None):
    g = json.loads(Path(root, 'scene.gltf').read_text())
    buf = Path(root, 'scene.bin').read_bytes()
    atlas = load_atlas(g, root, atlas_slots, *atlas_size)
    parts = []
    for node, n in enumerate(g['nodes']):
        if 'mesh' not in n or (keep_node and not keep_node(node, n['name'])):
            continue
        prim = g['meshes'][n['mesh']]['primitives'][0]
        at = prim['attributes']
        texture = g['materials'][prim['material']]['pbrMetallicRoughness']['baseColorTexture'][
            'index'
        ]
        names = [g['nodes'][j]['name'] for j in g['skins'][n['skin']]['joints']]
        raw = read_accessor(g, buf, at['POSITION']).astype(float)
        joints = read_accessor(g, buf, at['JOINTS_0']).astype(int)
        weights = read_accessor(g, buf, at['WEIGHTS_0']).astype(float)
        part = {
            'name': n['name'],
            'tex': texture,
            'P_raw': raw,
            'P': raw * scale,
            'N': read_accessor(g, buf, at['NORMAL']).astype(float),
            'U': read_accessor(g, buf, at['TEXCOORD_0']).astype(float),
            'I': read_accessor(g, buf, prim['indices']).reshape(-1, 3).astype(int),
            'W': [map_weights(joints[i], weights[i], names, joint_map) for i in range(len(raw))],
        }
        if finish:
            finish(part)
        parts.append(part)
    return parts, atlas
