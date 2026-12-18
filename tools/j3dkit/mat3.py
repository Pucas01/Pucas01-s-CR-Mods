import struct

MATERIAL_ENTRY = 0x14C
ORDER_AT, STAGE_AT, KCOLOR_SEL_AT = 0xBC, 0xE4, 0x9C
STAGE_ENTRY = 20
LIT_TEXTURE = bytes([255, 15, 8, 10, 15, 0, 0, 0, 1, 0, 7, 4, 5, 7, 0, 0, 0, 1, 0, 255])
TEXTURE_FLOOR = bytes([255, 15, 8, 14, 0, 0, 0, 0, 1, 0, 7, 7, 7, 0, 0, 0, 0, 1, 0, 255])
KCOLOR_FRACTIONS = {0: '1', 1: '7/8', 2: '3/4', 3: '5/8', 4: '1/2', 5: '3/8', 6: '1/4', 7: '1/8'}


PASS_THROUGH = bytes([255, 15, 15, 15, 0, 0, 0, 0, 1, 0, 7, 7, 7, 0, 0, 0, 0, 1, 0, 255])
ORDER_ENTRY = 4
BLEND_ENTRY = 4
BASE_ORDER = bytes([0, 0, 4, 255])
OPAQUE_MODE = 1
BLEND_AT = 0x148


def find_entry(d, table_start, table_end, entry_size, wanted):
    for at in range(table_start, table_end, entry_size):
        if d[at : at + len(wanted)] == wanted:
            return (at - table_start) // entry_size
    return None


def lit_texture_with_floor(chunk, material, floor_kcolor_select, opaque=False):
    d = bytearray(chunk)
    count = struct.unpack('>H', d[8:10])[0]
    offsets = struct.unpack('>30I', d[12:132])
    remap = struct.unpack(f'>{count}H', d[offsets[1] : offsets[1] + 2 * count])
    base = offsets[0] + remap[material] * MATERIAL_ENTRY
    stage_count = d[offsets[19] + d[base + 4]]
    order = find_entry(d, offsets[16], offsets[17], ORDER_ENTRY, BASE_ORDER)
    if order is None:
        order = struct.unpack('>H', d[base + ORDER_AT : base + ORDER_AT + 2])[0]
    stages = [
        struct.unpack('>H', d[base + STAGE_AT + 2 * k : base + STAGE_AT + 2 + 2 * k])[0]
        for k in range(stage_count)
    ]
    if len(set(stages)) != len(stages):
        raise ValueError('material stages share entries')
    for k, stage in enumerate(stages):
        d[base + ORDER_AT + 2 * k : base + ORDER_AT + 2 + 2 * k] = struct.pack('>H', order)
        program = LIT_TEXTURE if k == 0 else TEXTURE_FLOOR if k == 1 else PASS_THROUGH
        d[offsets[20] + stage * STAGE_ENTRY : offsets[20] + (stage + 1) * STAGE_ENTRY] = program
    d[base + KCOLOR_SEL_AT + 1] = floor_kcolor_select
    if opaque:
        d[base] = OPAQUE_MODE
        none = find_entry(d, offsets[25], offsets[26], BLEND_ENTRY, bytes([0]))
        d[base + BLEND_AT : base + BLEND_AT + 2] = struct.pack('>H', none)
    return bytes(d)


TEXTURE_NUMBER_AT = 0x84
TEXTURE_NUMBER_TABLE = 15


def base_texture(chunk, material):
    count = struct.unpack('>H', chunk[8:10])[0]
    offsets = struct.unpack('>30I', chunk[12:132])
    remap = struct.unpack(f'>{count}H', chunk[offsets[1] : offsets[1] + 2 * count])
    base = offsets[0] + remap[material] * MATERIAL_ENTRY
    slot = struct.unpack('>H', chunk[base + TEXTURE_NUMBER_AT : base + TEXTURE_NUMBER_AT + 2])[0]
    at = offsets[TEXTURE_NUMBER_TABLE] + 2 * slot
    return struct.unpack('>H', chunk[at : at + 2])[0]
