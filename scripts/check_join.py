"""Read-only Blender QA for two coincident but unwelded neck rings."""
import argparse
import json
import sys
from collections import defaultdict

import bpy
import numpy as np


def read(data, prop, width, dtype=np.int32):
    array = np.empty((len(data), width), dtype=dtype)
    data.foreach_get(prop, array.ravel())
    return array


def group_ids(obj, name):
    group = obj.vertex_groups.get(name)
    if group is None:
        raise ValueError(f"{obj.name}: missing vertex group {name}")
    return np.array([v.index for v in obj.data.vertices
                     if any(g.group == group.index and g.weight > 0 for g in v.groups)],
                    dtype=np.int32)


def ring(obj, name):
    if obj.type != 'MESH' or obj.mode != 'OBJECT':
        raise ValueError(f"{obj.name}: check base mesh in object mode")
    mesh = obj.data
    ids = group_ids(obj, name)
    edges = read(mesh.edges, 'vertices', 2)
    selected = np.zeros(len(mesh.vertices), dtype=bool)
    selected[ids] = True
    mask = selected[edges].all(axis=1)
    uses = np.bincount(read(mesh.loops, 'edge_index', 1).ravel(), minlength=len(edges))
    if len(ids) < 3 or mask.sum() != len(ids) or not np.all(uses[mask] == 1):
        raise ValueError(f"{obj.name}: expected a single open boundary, "
                         f"vertices={len(ids)}, edges={mask.sum()}, non-boundary={sum(uses[mask]!=1)}")
    neighbors = defaultdict(list)
    for a, b in edges[mask]:
        neighbors[a].append(b)
        neighbors[b].append(a)
    if any(len(neighbors[i]) != 2 for i in ids):
        raise ValueError(f"{obj.name}: branch, end or isolated vertex in seam")
    order = [ids[0]]
    prev = -1
    for _ in ids:
        u, v = neighbors[order[-1]]
        nxt = v if u == prev else u
        if nxt == order[0]:
            break
        prev = order[-1]
        order.append(nxt)
    if len(order) != len(ids) or len(set(order)) != len(ids):
        raise ValueError(f"{obj.name}: disconnected rings or repeated indices")
    xyz = read(mesh.vertices, 'co', 3, np.float32)[order].astype(float)
    matrix = np.asarray(obj.matrix_world, dtype=float)
    xyz = xyz @ matrix[:3, :3].T + matrix[:3, 3]
    if not np.isfinite(xyz).all() or len(np.unique(xyz, axis=0)) != len(ids):
        raise ValueError(f"{obj.name}: duplicate or invalid positions in ring")
    print(f"{obj.name}: {len(mesh.polygons)} faces, {len(ids)} open edges, "
          f"UV={list(mesh.uv_layers.keys())}, modifiers={list(obj.modifiers.keys())}")
    return xyz


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--head', default='Head')
    parser.add_argument('--body', default='Body')
    parser.add_argument('--group', default='Neck_Join')
    parser.add_argument('--tolerance-mm', type=float, default=0.01)
    parser.add_argument('--mm-per-unit', type=float)
    args = parser.parse_args(argv)
    scene = bpy.context.scene
    scale = args.mm_per_unit
    if scale is None:
        scale = 1000 * scene.unit_settings.scale_length
    if not np.isfinite([scale, args.tolerance_mm]).all() or scale <= 0 or args.tolerance_mm < 0:
        raise ValueError("Invalid scale or tolerance")
    head, body = scene.objects[args.head], scene.objects[args.body]
    if head == body:
        raise ValueError("Need two distinct objects; this is not a welded-seam test")
    bpy.context.view_layer.update()
    a, b = [ring(obj, args.group) * scale for obj in (head, body)]
    if len(a) != len(b):
        raise ValueError(f"Unequal edge counts {len(a)} and {len(b)}")
    # Align by cyclic order, never just the nearest independent point on each side.
    dist = np.linalg.norm(b - a[0], axis=1)
    starts = np.flatnonzero(dist <= args.tolerance_mm)
    if not len(starts):
        raise ValueError(f"Anchor gap {dist.min():.6g} mm exceeds tolerance")
    if len(starts) > 32:
        raise ValueError("Ambiguous seam: check units or reduce tolerance")
    order = np.arange(len(b))
    error = min((np.linalg.norm(a - b[(i + sign*order) % len(b)], axis=1)
                 for i in starts for sign in (-1, 1)), key=np.max)
    report = dict(base_mesh_only=True, edges=len(a), mm_per_unit=scale,
                  max_gap_mm=float(error.max()), p95_gap_mm=float(np.percentile(error, 95)),
                  armatures=len(bpy.data.armatures), actions=len(bpy.data.actions))
    # These names are optional conventions, not a general detector of wrong hair color.
    attr = head.data.attributes.get('Neck_Blend')
    if 'Hair_Retextured' in head.vertex_groups and attr and attr.domain == 'POINT' and attr.data_type == 'FLOAT':
        points = group_ids(head, 'Hair_Retextured')
        vals = read(attr.data, 'value', 1, np.float32)[points]
        report['hair_vertices'] = len(points)
        report['neck_mask_on_hair'] = int(np.count_nonzero(vals > 1e-5))
    print(json.dumps(report, ensure_ascii=True), flush=True)
    if error.max() > args.tolerance_mm:
        raise ValueError("Ordered ring gap exceeds tolerance")
    if report.get('neck_mask_on_hair', 0):
        raise ValueError("Inspect neck mask bleeding onto tagged hair vertices")
    print("PASS: base mesh split seam")


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
