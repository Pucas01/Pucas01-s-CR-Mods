import numpy as np

from . import bmd
from .bmd import chunks, get_chunk, shape_count

QUANT = 16
MAX_MATRICES_PER_PACKET = 10
OPEN_EDGE_LIMIT = 0.02
PRECISION = 3


def quantize(ws):
    items = sorted((j, round(w * QUANT)) for j, w in ws.items())
    items = [(j, w) for j, w in items if w > 0]
    total = sum(w for _, w in items)
    if total != QUANT:
        k = max(range(len(items)), key=lambda i: items[i][1])
        items[k] = (items[k][0], items[k][1] + QUANT - total)
    return tuple((j, w / QUANT) for j, w in items)


class Pool:
    def __init__(self, decimals):
        self.map = {}
        self.items = []
        self.decimals = decimals

    def add(self, v):
        k = tuple(np.round(v, self.decimals))
        i = self.map.get(k)
        if i is None:
            i = len(self.items)
            self.map[k] = i
            self.items.append(k)
        return i


def open_edge_fraction(P, tris):
    welded = {}
    ids = [welded.setdefault(tuple(np.round(p, 4)), len(welded)) for p in P]
    count = {}
    for t in tris:
        for k in range(3):
            a, b = ids[t[k]], ids[t[(k + 1) % 3]]
            key = (min(a, b), max(a, b))
            count[key] = count.get(key, 0) + 1
    if not count:
        return 0.0
    return sum(1 for v in count.values() if v == 1) / len(count)


def build_skinned_bmd(
    template, parts, atlas, world, joints_chunk, body_shape, material_chunk=None, texture_slot=None
):
    c = chunks(template)
    shapes = shape_count(template, c)
    positions, normals, uvs = Pool(PRECISION), Pool(PRECISION), Pool(PRECISION)
    envelopes, envelope_ids = [], {}

    def envelope_of(weights):
        q = quantize(weights)
        i = envelope_ids.get(q)
        if i is None:
            i = len(envelopes)
            envelope_ids[q] = i
            envelopes.append(q)
        return i

    tris, doubled = [], []
    for p in parts:
        P = p['P']
        venv = [envelope_of(w) for w in p['W']]
        double = open_edge_fraction(P, p['I']) > OPEN_EDGE_LIMIT
        if double:
            doubled.append(p['name'])
        for t in p['I']:
            shift = np.floor(p['U'][t].min(axis=0))
            tri_uv = {vi: atlas.uv(p['tex'], p['U'][vi], shift) for vi in t}
            for flip in (False, True) if double else (False,):
                order = list(t[::-1])
                if flip:
                    order = order[::-1]
                verts = []
                for vi in order:
                    n = -p['N'][vi] if flip else p['N'][vi]
                    verts.append(
                        (venv[vi], positions.add(P[vi]), normals.add(n), uvs.add(tri_uv[vi]))
                    )
                tris.append((min(v[0] for v in verts), tuple(verts)))
    tris.sort(key=lambda x: x[0])
    packets, current, current_set = [], [], []
    for _, t in tris:
        merged = set(current_set) | {v[0] for v in t}
        if len(merged) > MAX_MATRICES_PER_PACKET and current:
            packets.append((current_set, current))
            current, current_set, merged = [], [], {v[0] for v in t}
        current.append(t)
        current_set = sorted(merged)
    if current:
        packets.append((current_set, current))
    shape_packets = [[] for _ in range(shapes)]
    for matrices, packet_tris in packets:
        slot = {e: i for i, e in enumerate(matrices)}
        shape_packets[body_shape].append((matrices, bmd.dl_skinned(packet_tris, slot)))
    for s in range(shapes):
        if s != body_shape:
            shape_packets[s].append(([0], bmd.dl_skinned([[(0, 0, 0, 0)] * 3], {0: 0})))
    shp, packet_count = bmd.make_shp1(shapes, shape_packets, True)
    vtx = bmd.make_vtx1(positions.items, normals.items, uvs.items)
    if texture_slot is None:
        tex1 = get_chunk(template, c, 'TEX1')
    else:
        tex1 = bmd.make_tex1(get_chunk(template, c, 'TEX1'), texture_slot, atlas.image)
    mat3 = material_chunk if material_chunk is not None else get_chunk(template, c, 'MAT3')
    print(
        'envelopes',
        len(envelopes),
        'packets',
        len(packets),
        'tris',
        len(tris),
        'verts',
        len(positions.items),
        'doubled',
        doubled,
    )
    return bmd.assemble(
        [
            bmd.patch_inf1(get_chunk(template, c, 'INF1'), packet_count, len(positions.items)),
            vtx,
            bmd.make_evp1(envelopes, world),
            bmd.make_drw1_weighted(len(envelopes)),
            joints_chunk,
            shp,
            mat3,
            tex1,
        ]
    )
