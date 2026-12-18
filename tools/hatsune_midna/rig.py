import re

import numpy as np

SCALE = 17.2
JAW_WEIGHT = 0.5
JAW_PART = 'Object_937'
JAW_TOP_Y = 3.62
JAW_BOTTOM_Y = 3.3

DROPPED = {'Object_9', 'Object_241', 'Object_1199'}
HAND_NODES = {
    1155,
    1157,
    1159,
    1161,
    1163,
    1165,
    1167,
    1169,
    1171,
    1173,
    1175,
    1177,
    1179,
    1181,
    1183,
    1185,
    1187,
    1189,
    1191,
    1193,
    1195,
    1197,
    1201,
    1203,
}
KEPT_HANDS = {1163, 1187}

ARM_WARP_FROM = [0.0, 0.2, 0.5, 1.11, 1.72, 2.3]
ARM_WARP_TO = [0.0, 3.4, 7.0, 20.5, 36.2, 46.1]
ARM_JOINTS_STRICT = {13, 14, 15, 17, 18, 19}
ARM_ELBOW_X, ARM_ELBOW_HALF = 1.11, 0.3
ARM_WRIST_X, ARM_WRIST_HALF = 1.68, 0.12

TAIL_JOINTS = {'l': (6, 7), 'r': (9, 10)}
EYE_JOINTS = {'l': 8, 'r': 11}
PLACED_PARENTS = {6: 4, 7: 6, 8: 7, 9: 8, 10: 9, 11: 4}
TAIL_BIND = {
    'l': [(1.2, 5.49, -0.93), (1.752, 4.198, -1.289)],
    'r': [(-1.2, 5.49, -0.93), (-1.752, 4.198, -1.289)],
}
EYE_BIND = {'l': (0.25, 4.0, 0.12), 'r': (-0.25, 4.0, 0.12)}

ATLAS_SIZE = (1024, 640)
ATLAS_SLOTS = {
    5: (0, 0),
    4: (512, 0),
    7: (512, 256),
    2: (768, 256),
    6: (768, 384),
    8: (512, 512),
    1: (768, 512),
    9: (896, 512),
}

WAIST, SPINE_LOW, SPINE_HIGH, NECK, HEAD, CHIN = 20, 1, 2, 3, 4, 5
LEG = {'l': (22, 23, 24), 'r': (26, 27, 28)}
ARM = {'l': (12, 13, 14, 15), 'r': (16, 17, 18, 19)}

BACK_ATTACHMENTS = ('kthair', 'lukh_bone_b', 'ribnb', 'rinb_bone', 'maff', 'kaib')
HEAD_TOKENS = ('kao', 'eye', 'face', 'hair', 'osage', 'ribn', 'lukh', 'mikh', 'rinh', 'lenh')


def side_of(name):
    tokens = name.lower().split('_')
    if 'l' in tokens:
        return 'l'
    if 'r' in tokens:
        return 'r'
    return None


def midna_joint(name):
    n = name.lower()
    side = side_of(n)
    tokens = n.split('_')
    if 'skirt' in n or 'kosi' in n:
        return WAIST
    if 'j_osage' in n:
        return TAIL_JOINTS[side][min(int(re.search(r'_(\d{3})wj', n).group(1)), 1)]
    if 'kl_eye' in n:
        return EYE_JOINTS[side]
    if 'momo' in n:
        return LEG[side][0]
    if 'hiza' in n or 'sune' in n:
        return LEG[side][1]
    if 'asi' in tokens or 'toe' in tokens:
        return LEG[side][2]
    if 'waki' in n:
        return ARM[side][0]
    if 'kata' in n or 'skata' in n:
        return ARM[side][1]
    if any(t in n for t in ('ude', 'sode', 'hiji')) and 'sude' not in n:
        return ARM[side][2]
    if 'te' in tokens or 'ste' in n or 'sude' in n:
        return ARM[side][3]
    if any(t in n for t in BACK_ATTACHMENTS):
        return SPINE_HIGH
    if 'kubi' in n:
        return NECK
    if any(t in n for t in HEAD_TOKENS):
        return HEAD
    if 'mune' in n:
        return SPINE_HIGH
    return SPINE_LOW


def keep_node(node, name):
    if name in DROPPED:
        return False
    return node not in HAND_NODES or node in KEPT_HANDS


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def positional_arm_weights(ax, side):
    upper, lower, hand = ARM[side][1:]
    elbow = smooth((ax - (ARM_ELBOW_X - ARM_ELBOW_HALF)) / (2 * ARM_ELBOW_HALF))
    wrist = smooth((ax - (ARM_WRIST_X - ARM_WRIST_HALF)) / (2 * ARM_WRIST_HALF))
    return {upper: 1 - elbow, lower: elbow * (1 - wrist), hand: elbow * wrist}


def reweight_arm(weights, raw_x, share):
    side = 'l' if raw_x >= 0 else 'r'
    out = {j: w for j, w in weights.items() if j not in ARM_JOINTS_STRICT}
    for j, w in positional_arm_weights(abs(raw_x), side).items():
        out[j] = out.get(j, 0) + w * share
    return {j: w for j, w in out.items() if w > 0}


def add_jaw(weights, y):
    t = min(1.0, max(0.0, (JAW_TOP_Y - y) / (JAW_TOP_Y - JAW_BOTTOM_Y))) * JAW_WEIGHT
    if t <= 0 or HEAD not in weights:
        return weights
    out = {j: w * (1 - t) for j, w in weights.items()}
    out[CHIN] = out.get(CHIN, 0) + t
    return out


def warp_arm_x(x, share):
    ax = abs(x)
    warped = np.interp(ax, ARM_WARP_FROM, ARM_WARP_TO)
    return np.sign(x) * (ax * SCALE * (1 - share) + warped * share)


def finish_part(part):
    raw = part['P_raw']
    weights = part['W']
    if part['name'] == JAW_PART:
        weights = [add_jaw(w, raw[i][1]) for i, w in enumerate(weights)]
    arm_share = [
        min(1.0, sum(w for j, w in ws.items() if j in ARM_JOINTS_STRICT)) for ws in weights
    ]
    raw_x = raw[:, 0].copy()
    weights = [
        reweight_arm(w, raw_x[i], arm_share[i]) if arm_share[i] > 0 else w
        for i, w in enumerate(weights)
    ]
    for i, share in enumerate(arm_share):
        if share > 0:
            part['P'][i][0] = warp_arm_x(raw_x[i], share)
    part['W'] = weights


def placements():
    points = []
    for side in ('l', 'r'):
        for joint, point in zip(TAIL_JOINTS[side], TAIL_BIND[side]):
            points.append((joint, PLACED_PARENTS[joint], point))
        points.append((EYE_JOINTS[side], PLACED_PARENTS[EYE_JOINTS[side]], EYE_BIND[side]))
    return points
