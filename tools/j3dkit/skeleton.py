import struct

import numpy as np

from .bmd import chunks

JNT_ENTRY = 0x40
JNT_SCALE_AT, JNT_ROTATION_AT, JNT_TRANSLATION_AT = 4, 16, 24
ROTATION_HALF_TURN = 32768
OPEN_NODE, CLOSE_NODE, JOINT_NODE, MATERIAL_NODE, SHAPE_NODE = 1, 2, 0x10, 0x11, 0x12


def load_skeleton(d):
    c = chunks(d)
    o = c['JNT1']
    (count,) = struct.unpack('>H', d[o + 8 : o + 10])
    table, remap_off, name_off = struct.unpack('>III', d[o + 12 : o + 24])
    names_at = o + name_off
    (name_count,) = struct.unpack('>H', d[names_at : names_at + 2])
    names = []
    for i in range(name_count):
        _, off = struct.unpack('>HH', d[names_at + 4 + i * 4 : names_at + 8 + i * 4])
        end = d.index(b'\0', names_at + off)
        names.append(d[names_at + off : end].decode('latin1'))
    remap = struct.unpack(f'>{count}H', d[o + remap_off : o + remap_off + 2 * count])
    joints = []
    for i in range(count):
        base = o + table + remap[i] * JNT_ENTRY
        f = struct.unpack('>HBBfffhhhHffffffffff', d[base : base + JNT_ENTRY])
        joints.append(
            {
                'name': names[i],
                's': f[3:6],
                'r': [x * np.pi / ROTATION_HALF_TURN for x in f[6:9]],
                't': f[10:13],
                'noinh': f[1],
            }
        )
    inf = c['INF1']
    (hierarchy_off,) = struct.unpack('>I', d[inf + 0x14 : inf + 0x18])
    p = inf + hierarchy_off
    stack, parent, current = [], {}, None
    while True:
        kind, index = struct.unpack('>HH', d[p : p + 4])
        p += 4
        if kind == 0:
            break
        if kind == OPEN_NODE:
            stack.append(current)
        elif kind == CLOSE_NODE:
            stack.pop()
        elif kind == JOINT_NODE:
            parent[index] = stack[-1] if stack else None
            current = index
    for i in range(count):
        joints[i]['parent'] = parent.get(i)
    return joints


def euler_matrix(r):
    x, y, z = r
    cx, sx, cy, sy, cz, sz = np.cos(x), np.sin(x), np.cos(y), np.sin(y), np.cos(z), np.sin(z)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return rz @ ry @ rx


def world_matrices(joints):
    cache = [None] * len(joints)

    def get(i):
        if cache[i] is not None:
            return cache[i]
        m = np.eye(4)
        m[:3, :3] = euler_matrix(joints[i]['r']) @ np.diag(joints[i]['s'])
        m[:3, 3] = joints[i]['t']
        p = joints[i]['parent']
        cache[i] = get(p) @ m if p is not None else m
        return cache[i]

    for i in range(len(joints)):
        get(i)
    return cache


def place_joints(joints, placements, scale=1.0):
    for joint, parent, point in sorted(placements):
        parent_world = world_matrices(joints)[parent]
        target = np.array(point) * scale
        local = np.linalg.inv(parent_world[:3, :3]) @ (target - parent_world[:3, 3])
        joints[joint]['s'] = (1.0, 1.0, 1.0)
        joints[joint]['r'] = [0.0, 0.0, 0.0]
        joints[joint]['t'] = tuple(float(x) for x in local)
    return joints


def patch_placed_joints(chunk, joints, placed):
    d = bytearray(chunk)
    count = struct.unpack('>H', d[8:10])[0]
    table, remap_off = struct.unpack('>II', d[12:20])
    remap = struct.unpack(f'>{count}H', d[remap_off : remap_off + 2 * count])
    for joint in sorted(placed):
        base = table + remap[joint] * JNT_ENTRY
        d[base + JNT_SCALE_AT : base + JNT_SCALE_AT + 12] = struct.pack('>3f', 1.0, 1.0, 1.0)
        d[base + JNT_ROTATION_AT : base + JNT_ROTATION_AT + 6] = struct.pack('>3h', 0, 0, 0)
        d[base + JNT_TRANSLATION_AT : base + JNT_TRANSLATION_AT + 12] = struct.pack(
            '>3f', *joints[joint]['t']
        )
    return bytes(d)


def flat_matrix(m):
    return [round(float(x), 5) for x in m[:3].reshape(-1)]


def shape_of_material(d, material):
    inf = chunks(d)['INF1']
    (hierarchy_off,) = struct.unpack('>I', d[inf + 0x14 : inf + 0x18])
    p = inf + hierarchy_off
    found = False
    while True:
        kind, index = struct.unpack('>HH', d[p : p + 4])
        p += 4
        if kind == 0:
            raise ValueError(f'material {material} has no shape')
        if kind == MATERIAL_NODE and index == material:
            found = True
        elif kind == SHAPE_NODE and found:
            return index
