import struct

import numpy as np

CHUNK_HEADER = 0x20


def chunks(d):
    o = CHUNK_HEADER
    found = {}
    while o < len(d):
        tag = d[o : o + 4].decode()
        size = struct.unpack('>I', d[o + 4 : o + 8])[0]
        found[tag] = o
        o += size
    return found


def pad32(b):
    return b + b'\0' * ((-len(b)) % 32)


def make_vtx1(pos, nrm, tex):
    fmt = (
        struct.pack('>IIIB3x', 9, 1, 4, 0)
        + struct.pack('>IIIB3x', 10, 0, 3, 14)
        + struct.pack('>IIIB3x', 13, 1, 3, 11)
        + struct.pack('>IIIB3x', 0xFF, 1, 0, 0)
    )
    posb = b''.join(struct.pack('>3f', *v) for v in pos)
    nrmb = b''.join(
        struct.pack('>3h', *[round(max(-1.0, min(1.0, x)) * 16383) for x in v]) for v in nrm
    )
    texb = b''.join(
        struct.pack('>2h', *[round(max(-15.9, min(15.9, x)) * 2048) for x in v]) for v in tex
    )
    off_fmt = 0x40
    off_pos = (off_fmt + len(fmt) + 31) // 32 * 32
    off_nrm = (off_pos + len(posb) + 31) // 32 * 32
    off_tex = (off_nrm + len(nrmb) + 31) // 32 * 32
    body = bytearray(off_tex + len(texb))
    body[off_fmt : off_fmt + len(fmt)] = fmt
    body[off_pos : off_pos + len(posb)] = posb
    body[off_nrm : off_nrm + len(nrmb)] = nrmb
    body[off_tex : off_tex + len(texb)] = texb
    offs = [off_pos, off_nrm, 0, 0, 0, off_tex, 0, 0, 0, 0, 0, 0, 0]
    body[0 : len(struct.pack('>4sI', b'VTX1', 0)) + 4 + 52] = (
        struct.pack('>4sI', b'VTX1', 0) + struct.pack('>I', off_fmt) + struct.pack('>13I', *offs)
    )
    body = pad32(bytes(body))
    return struct.pack('>4sI', b'VTX1', len(body)) + body[8:]


def make_evp1(envs, W):
    counts = bytes(len(e) for e in envs)
    if len(counts) % 2:
        counts += b'\0'
    idx = b''.join(struct.pack('>H', j) for e in envs for j, _ in e)
    wts = b''.join(struct.pack('>f', w) for e in envs for _, w in e)
    inv = b''.join(struct.pack('>12f', *np.linalg.inv(w)[:3].reshape(-1)) for w in W)
    o0 = 0x1C
    o1 = (o0 + len(counts) + 3) // 4 * 4
    o2 = (o1 + len(idx) + 3) // 4 * 4
    o3 = o2 + len(wts)
    body = bytearray(o3 + len(inv))
    body[0:12] = struct.pack('>4sIHH', b'EVP1', 0, len(envs), 0xFFFF)
    body[12:28] = struct.pack('>4I', o0, o1, o2, o3)
    body[o0 : o0 + len(counts)] = counts
    body[o1 : o1 + len(idx)] = idx
    body[o2 : o2 + len(wts)] = wts
    body[o3 : o3 + len(inv)] = inv
    body = pad32(bytes(body))
    return struct.pack('>4sI', b'EVP1', len(body)) + body[8:]


def make_evp1_empty():
    b = bytearray(0x20)
    b[0:4] = b'EVP1'
    b[4:8] = struct.pack('>I', 0x20)
    b[10:12] = b'\xff\xff'
    return bytes(b)


def make_drw1_rigid(n):
    flags = bytes(n) + (b'\0' if n % 2 else b'')
    data = b''.join(struct.pack('>H', i) for i in range(n))
    off_flags = 0x14
    body = (
        struct.pack('>4sIHHII', b'DRW1', 0, n, 0xFFFF, off_flags, off_flags + len(flags))
        + flags
        + data
    )
    body = pad32(body)
    return struct.pack('>4sI', b'DRW1', len(body)) + body[8:]


def make_drw1_weighted(n):
    total = n * 2
    flags = bytes([1]) * total + (b'\0' if total % 2 else b'')
    data = b''.join(struct.pack('>H', i % n) for i in range(total))
    off_flags = 0x14
    body = (
        struct.pack('>4sIHHII', b'DRW1', 0, total, 0xFFFF, off_flags, off_flags + len(flags))
        + flags
        + data
    )
    body = pad32(body)
    return struct.pack('>4sI', b'DRW1', len(body)) + body[8:]


def make_shp1(nshapes, shape_packets, skinned):
    if skinned:
        attrs = struct.pack('>10I', 0, 1, 9, 3, 10, 3, 13, 3, 0xFF, 0)
        shape_type = 3
    else:
        attrs = struct.pack('>8I', 9, 3, 10, 3, 13, 3, 0xFF, 0)
        shape_type = 0
    shapes = bytearray()
    mtx_table = []
    draw = bytearray()
    mi = bytearray()
    di = bytearray()
    packet = 0
    for k in range(nshapes):
        first = packet
        for mtxs, dl in shape_packets[k]:
            off = len(draw)
            draw += dl
            mi += struct.pack('>HHI', 0 if skinned else mtxs[0], len(mtxs), len(mtx_table))
            mtx_table.extend(mtxs)
            di += struct.pack('>II', len(dl), off)
            packet += 1
        shapes += struct.pack(
            '>BBHHHHHf3f3f',
            shape_type,
            0xFF,
            len(shape_packets[k]),
            0,
            first,
            first,
            0xFFFF,
            500.0,
            -500.0,
            -500.0,
            -500.0,
            500.0,
            500.0,
            500.0,
        )
    sd = 0x2C
    remap = b''.join(struct.pack('>H', i) for i in range(nshapes))
    off_remap = sd + len(shapes)
    off_vd = (off_remap + len(remap) + 3) // 4 * 4
    off_mt = off_vd + len(attrs)
    mtb = b''.join(struct.pack('>H', v) for v in mtx_table)
    off_dd = (off_mt + len(mtb) + 31) // 32 * 32
    off_mi = off_dd + len(draw)
    off_di = off_mi + len(mi)
    body = bytearray(off_di + len(di))
    body[0:12] = struct.pack('>4sIHH', b'SHP1', 0, nshapes, 0xFFFF)
    body[12:44] = struct.pack('>8I', sd, off_remap, 0, off_vd, off_mt, off_dd, off_mi, off_di)
    body[sd : sd + len(shapes)] = shapes
    body[off_remap : off_remap + len(remap)] = remap
    body[off_vd : off_vd + len(attrs)] = attrs
    body[off_mt : off_mt + len(mtb)] = mtb
    body[off_dd : off_dd + len(draw)] = draw
    body[off_mi : off_mi + len(mi)] = mi
    body[off_di : off_di + len(di)] = di
    body = pad32(bytes(body))
    return struct.pack('>4sI', b'SHP1', len(body)) + body[8:], packet


def stripify(tris):
    edge = {}
    for i, t in enumerate(tris):
        for k in range(3):
            edge.setdefault((t[k], t[(k + 1) % 3]), []).append(i)
    used = [False] * len(tris)
    strips = []
    for start in range(len(tris)):
        if used[start]:
            continue
        best = None
        for rot in range(3):
            t = tris[start]
            v = [t[rot], t[(rot + 1) % 3], t[(rot + 2) % 3]]
            u = {start}
            k = 0
            while True:
                a, b = v[k + 1], v[k + 2]
                want = (b, a) if k % 2 == 0 else (a, b)
                nxt = None
                for j in edge.get(want, []):
                    if j in u or used[j]:
                        continue
                    tj = tris[j]
                    for r in range(3):
                        if (tj[r], tj[(r + 1) % 3]) == want:
                            nxt = (j, tj[(r + 2) % 3])
                            break
                    if nxt:
                        break
                if not nxt:
                    break
                u.add(nxt[0])
                v.append(nxt[1])
                k += 1
            if best is None or len(v) > len(best[0]):
                best = (v, u)
        v, u = best
        for j in u:
            used[j] = True
        strips.append(v)
    return strips


def dl_skinned(tris, slot):
    out = bytearray()
    for v in stripify(tris):
        out += struct.pack('>BH', 0x98, len(v))
        for env, pi, ni, ti in v:
            out += struct.pack('>BHHH', slot[env] * 3, pi, ni, ti)
    return pad32(bytes(out))


def dl_degenerate():
    return pad32(struct.pack('>BH', 0x90, 3) + struct.pack('>HHH', 0, 0, 0) * 3)


REFINE_PASSES = 2
ALPHA_CUTOFF = 128


def rgb565(c):
    c = np.clip(np.rint(c), 0, 255).astype(np.int64)
    return ((c[..., 0] >> 3) << 11) | ((c[..., 1] >> 2) << 5) | (c[..., 2] >> 3)


def expand565(v):
    r, g, b = (v >> 11) & 31, (v >> 5) & 63, v & 31
    return np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)], -1).astype(
        float
    )


def fit_endpoints(colors, weight):
    count = np.maximum(weight.sum(-1), 1)
    mean = (colors * weight[..., None]).sum(-2) / count[..., None]
    centered = (colors - mean[:, None, :]) * weight[..., None]
    cov = np.einsum('bpi,bpj->bij', centered, centered)
    axis = np.linalg.eigh(cov)[1][..., -1]
    proj = np.einsum('bpi,bi->bp', colors - mean[:, None, :], axis)
    big = 1e9
    lo = np.where(weight > 0, proj, big).min(-1)
    hi = np.where(weight > 0, proj, -big).max(-1)
    lo = np.where(lo == big, 0, lo)
    hi = np.where(hi == -big, 0, hi)
    return mean + axis * lo[:, None], mean + axis * hi[:, None]


def pick_indices(colors, palette):
    dist = ((colors[:, :, None, :] - palette[:, None, :, :]) ** 2).sum(-1)
    return dist.argmin(-1)


def solve_endpoints(colors, weight, idx, four_color):
    t = idx / 3.0 if four_color else np.where(idx == 2, 0.5, idx.astype(float))
    a, b = (1 - t) * weight, t * weight
    aa, bb, ab = (a * a).sum(-1), (b * b).sum(-1), (a * b).sum(-1)
    det = aa * bb - ab * ab
    ok = det > 1e-6
    ax = np.einsum('bp,bpi->bi', a, colors)
    bx = np.einsum('bp,bpi->bi', b, colors)
    safe = np.where(ok, det, 1)
    p0 = (bb[:, None] * ax - ab[:, None] * bx) / safe[:, None]
    p1 = (aa[:, None] * bx - ab[:, None] * ax) / safe[:, None]
    return p0, p1, ok


def bc1_blocks(img):
    rgba = np.asarray(img.convert('RGBA'))
    h, w = rgba.shape[:2]
    blocks = rgba.reshape(h // 4, 4, w // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4)
    colors = blocks[..., :3].astype(float)
    opaque = blocks[..., 3] >= ALPHA_CUTOFF
    weight = opaque.astype(float)
    transparent = ~opaque.all(-1)
    p0, p1 = fit_endpoints(colors, weight)
    out = np.zeros((len(blocks), 2), dtype=np.int64)
    indices = np.zeros((len(blocks), 16), dtype=np.int64)
    for _ in range(REFINE_PASSES + 1):
        e0, e1 = rgb565(p0), rgb565(p1)
        c0 = np.where(transparent, np.minimum(e0, e1), np.maximum(e0, e1))
        c1 = np.where(transparent, np.maximum(e0, e1), np.minimum(e0, e1))
        d0, d1 = expand565(c0), expand565(c1)
        four = np.stack([d0, d1, (2 * d0 + d1) / 3, (d0 + 2 * d1) / 3], 1)
        three = np.stack([d0, d1, (d0 + d1) / 2, d0], 1)
        palette = np.where(transparent[:, None, None], three, four)
        idx = pick_indices(colors, palette)
        idx = np.where(transparent[:, None] & ~opaque, 3, idx)
        out[:, 0], out[:, 1], indices = c0, c1, idx
        q0, q1, ok = solve_endpoints(
            colors, weight, np.where(opaque, idx, 0), not transparent.any()
        )
        ok &= ~transparent
        p0 = np.where(ok[:, None], q0, p0)
        p1 = np.where(ok[:, None], q1, p1)
    equal = (out[:, 0] == out[:, 1]) & ~transparent
    out[equal, 0] = np.minimum(out[equal, 0] + 1, 0xFFFF)
    indices[equal] = np.where(indices[equal] == 1, 0, indices[equal])
    return out, indices


def encode_cmpr(img):
    w, h = img.size
    ends, idx = bc1_blocks(img)
    packed = np.zeros((len(ends), 8), dtype=np.uint8)
    packed[:, 0], packed[:, 1] = ends[:, 0] >> 8, ends[:, 0] & 255
    packed[:, 2], packed[:, 3] = ends[:, 1] >> 8, ends[:, 1] & 255
    rows = idx.reshape(-1, 4, 4)
    packed[:, 4:8] = (rows[..., 0] << 6) | (rows[..., 1] << 4) | (rows[..., 2] << 2) | rows[..., 3]
    grid = packed.reshape(h // 4, w // 4, 8)
    out = np.zeros((h // 8, w // 8, 4, 8), dtype=np.uint8)
    for sub, (dy, dx) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
        out[:, :, sub, :] = grid[dy::2, dx::2, :]
    return out.tobytes()


def make_tex1(orig, tex_index, img):
    count = struct.unpack('>H', orig[8:10])[0]
    names = orig[struct.unpack('>I', orig[0x10:0x14])[0] :]
    pos = 0x20 + count * 0x20
    dummy_off = pos
    pos += 32
    big = None
    big_off = 0
    if img is not None:
        big = encode_cmpr(img)
        big_off = (pos + 31) // 32 * 32
        pos = big_off + len(big)
    names_off = (pos + 31) // 32 * 32
    out = bytearray(names_off)
    out[0:4] = b'TEX1'
    out[8:10] = struct.pack('>H', count)
    out[10:12] = b'\xff\xff'
    out[12:16] = struct.pack('>I', 0x20)
    out[16:20] = struct.pack('>I', names_off)
    for i in range(count):
        hb = 0x20 + i * 0x20
        w, h, off = 8, 8, dummy_off
        if big is not None and i == tex_index:
            w, h = img.size
            off = big_off
        out[hb] = 0x0E
        out[hb + 2 : hb + 6] = struct.pack('>HH', w, h)
        out[hb + 6] = 1
        out[hb + 7] = 1
        out[hb + 20] = 1
        out[hb + 21] = 1
        out[hb + 24] = 1
        out[hb + 28 : hb + 32] = struct.pack('>I', off - hb)
    if big is not None:
        out[big_off : big_off + len(big)] = big
    out += names
    out = bytearray(pad32(bytes(out)))
    out[4:8] = struct.pack('>I', len(out))
    return bytes(out)


def patch_inf1(chunk, packets, verts):
    d = bytearray(chunk)
    d[0xC:0x10] = struct.pack('>I', packets)
    d[0x10:0x14] = struct.pack('>I', verts)
    return bytes(d)


def assemble(chunk_list):
    body = b''.join(chunk_list)
    return (
        struct.pack('>8sII', b'J3D2bmd3', 0x20 + len(body), len(chunk_list))
        + b'SVR3'
        + b'\xff' * 12
        + body
    )


def get_chunk(d, c, name):
    o = c[name]
    return d[o : o + struct.unpack('>I', d[o + 4 : o + 8])[0]]


def shape_count(d, c):
    return struct.unpack('>H', d[c['SHP1'] + 8 : c['SHP1'] + 10])[0]


def joint_count(d, c):
    return struct.unpack('>H', d[c['JNT1'] + 8 : c['JNT1'] + 10])[0]


def build_empty(d):
    c = chunks(d)
    n = shape_count(d, c)
    nj = joint_count(d, c)
    shp, packets = make_shp1(n, [[([0], dl_degenerate())] for _ in range(n)], False)
    vtx = make_vtx1([(0, 0, 0)], [(0, 1, 0)], [(0, 0)])
    return assemble(
        [
            patch_inf1(get_chunk(d, c, 'INF1'), packets, 1),
            vtx,
            make_evp1_empty(),
            make_drw1_rigid(nj),
            get_chunk(d, c, 'JNT1'),
            shp,
            get_chunk(d, c, 'MAT3'),
            make_tex1(get_chunk(d, c, 'TEX1'), -1, None),
        ]
    )


SHAPE_ENTRY = 0x28
DRAW_INFO_ENTRY = 8


def empty_display_lists(d):
    c = chunks(d)
    shp = c['SHP1']
    shapes = struct.unpack('>H', d[shp + 8 : shp + 10])[0]
    shape_table = struct.unpack('>I', d[shp + 12 : shp + 16])[0]
    draw_info = struct.unpack('>I', d[shp + 40 : shp + 44])[0]
    packets = 0
    for k in range(shapes):
        at = shp + shape_table + k * SHAPE_ENTRY
        packets += struct.unpack('>H', d[at + 2 : at + 4])[0]
    out = bytearray(d)
    for k in range(packets):
        at = shp + draw_info + k * DRAW_INFO_ENTRY
        out[at : at + 4] = struct.pack('>I', 0)
    return bytes(out)
