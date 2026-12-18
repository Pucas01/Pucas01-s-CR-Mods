import hashlib
import os
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))

import rig
from j3dkit import bmd, mat3, rarc, skeleton, skin
from j3dkit.bmd import chunks, get_chunk
from j3dkit.gltf import load_skinned_gltf
from j3dkit.luau import write_module

AMBIENT_FLOOR_KCSEL = 3
BODY_MATERIAL = 0

SHADOW_ARC = 'Midna.arc'
SHADOW_BODY = 'bmdv/s_md.bmd'
SHADOW_HIDDEN = (
    'bmde/s_md_hands.bmd',
    'bmde/s_md_mask.bmd',
    'bmdv/s_md_hair_hand.bmd',
    'bmdr/s_md_gokou.bmd',
)
REAL_ARC = 'Wmdl.arc'
REAL_BODY = 'bmdv/md.bmd'
REAL_HIDDEN = ('bmdr/md_hands.bmd', 'bmdr/md_mask.bmd', 'bmdv/md_hair_hand.bmd')

CUTSCENE_PREFIX = 'Demo'
CUTSCENE_BODY = 'demo00_midna_cut00_bd_tmp.bmd'
CUTSCENE_HIDDEN = {
    'demo00_midna_cut00_fc_blend.bmd',
    'demo00_midna_cut00_fc_tongue.bmd',
    'demo00_midna_cut00_hd_tmp.bmd',
    'demo00_midna_cut00_hl_tmp.bmd',
    'demo00_midna_cut00_hr_tmp.bmd',
    'demo00_midna_cut00_bd_hands.bmd',
    'demo00_midna_cut00_bd_mask.bmd',
    'demo00_midna_cut00_bd_hairhand.bmd',
    'demo22_midna_cut00_bd_hairhand.bmd',
    'demo23_midna_cut00_bd_hairhand.bmd',
}


def physics_data(world):
    return {
        'head': skeleton.flat_matrix(world[rig.HEAD]),
        'chains': [
            {
                'joints': list(rig.TAIL_JOINTS[s]),
                'bind': [skeleton.flat_matrix(world[j]) for j in rig.TAIL_JOINTS[s]],
            }
            for s in ('l', 'r')
        ],
        'eyes': [
            {'joint': rig.EYE_JOINTS[s], 'bind': skeleton.flat_matrix(world[rig.EYE_JOINTS[s]])}
            for s in ('l', 'r')
        ],
    }


def build_body(template, model_root, lit=False):
    c = chunks(template)
    joints = skeleton.place_joints(skeleton.load_skeleton(template), rig.placements(), rig.SCALE)
    world = skeleton.world_matrices(joints)
    parts, atlas = load_skinned_gltf(
        model_root,
        rig.midna_joint,
        rig.SCALE,
        rig.ATLAS_SLOTS,
        rig.ATLAS_SIZE,
        rig.keep_node,
        rig.finish_part,
    )
    joints_chunk = skeleton.patch_placed_joints(
        get_chunk(template, c, 'JNT1'), joints, rig.PLACED_PARENTS
    )
    material = texture_slot = None
    if lit:
        original = get_chunk(template, c, 'MAT3')
        material = mat3.lit_texture_with_floor(original, BODY_MATERIAL, AMBIENT_FLOOR_KCSEL)
        texture_slot = mat3.base_texture(original, BODY_MATERIAL)
    shape = skeleton.shape_of_material(template, BODY_MATERIAL)
    data = skin.build_skinned_bmd(
        template, parts, atlas, world, joints_chunk, shape, material, texture_slot
    )
    return data, physics_data(world)


def write_outputs(root, arc, outputs):
    for name, data in outputs.items():
        path = os.path.join(root, 'assets', 'overrides', 'res', 'object', arc, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        Path(path).write_bytes(data)
        print(arc, name, len(data))


def hidden_models(files, names):
    return {name: bmd.build_empty(files['archive/' + name]) for name in names}


def hide_model(data):
    return bmd.empty_display_lists(data)


def build_cutscenes(object_dir, model_root, out_root):
    bodies = {}
    for arc in sorted(Path(object_dir).glob(CUTSCENE_PREFIX + '*.arc')):
        files = rarc.rarc(arc.read_bytes())
        outputs = {}
        for path, data in files.items():
            name = path.rsplit('/', 1)[-1].lower()
            relative = path.split('/', 1)[1]
            if name == CUTSCENE_BODY:
                key = hashlib.md5(data).hexdigest()
                if key not in bodies:
                    bodies[key] = build_body(data, model_root, lit=True)[0]
                outputs[relative] = bodies[key]
            elif name in CUTSCENE_HIDDEN:
                outputs[relative] = hide_model(data)
        if outputs:
            write_outputs(out_root, arc.name, outputs)


def main():
    object_dir, model_root, out_root = sys.argv[1:4]
    shadow = rarc.rarc((Path(object_dir) / SHADOW_ARC).read_bytes())
    real = rarc.rarc((Path(object_dir) / REAL_ARC).read_bytes())
    body, _ = build_body(shadow['archive/' + SHADOW_BODY], model_root)
    outputs = {SHADOW_BODY: body}
    outputs.update(hidden_models(shadow, SHADOW_HIDDEN))
    write_outputs(out_root, SHADOW_ARC, outputs)
    body, data = build_body(real['archive/' + REAL_BODY], model_root, lit=True)
    outputs = {REAL_BODY: body}
    outputs.update(hidden_models(real, REAL_HIDDEN))
    write_outputs(out_root, REAL_ARC, outputs)
    build_cutscenes(object_dir, model_root, out_root)
    write_module(os.path.join(out_root, 'rig_data.luau'), data)


if __name__ == '__main__':
    main()
