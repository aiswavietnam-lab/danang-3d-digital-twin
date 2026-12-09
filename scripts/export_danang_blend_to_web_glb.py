# -*- coding: utf-8 -*-
"""
Xuất toàn bộ 24 ô địa hình + công trình + đường + mặt nước + mặt biển + cây xanh
từ file DANANG_FULL_TERRAIN_BLENDMAX_V4_1.blend sang bộ GLB Web-Ready (Y-Up),
gói cây nhị phân Float32 (*_trees.bin) và thống kê GIS/DEM chi tiết cho GitHub Pages.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import struct
import sys
import time
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np

LAT0 = 16.1050
LON0 = 108.1500
R_EARTH = 6378137.0
GX_RANGE = (-3, -2, -1, 0, 1, 2)
GY_RANGE = (-2, -1, 0, 1)

COS_LAT0 = max(0.15, math.cos(math.radians(LAT0)))
MX0 = R_EARTH * math.radians(LON0)
MY0 = R_EARTH * math.log(math.tan(math.pi / 4.0 + math.radians(LAT0) / 2.0))

REPO_DIR = Path(r"D:\MAA\DANANG_TERRAIN_3D\danang-3d-digital-twin")
TILES_OUT = REPO_DIR / "assets" / "tiles"
GIS_OUT = REPO_DIR / "assets" / "gis"
OPT_TEX_DIR = Path(r"D:\MAA\DANANG_TERRAIN_3D\OUTPUT\02_NHAT_KY_HE_THONG_AI\work_danang\web_tex_opt")

PRIORITY_GIS_TILES = {
    "T_E00_S01",
    "T_E01_S01",
    "T_E01_N00",
    "T_E00_N00",
    "T_W01_N01",
    "T_E00_N01",
    "T_W02_S01",
    "T_E01_S02",
}


def tile_id_web(gx: int, gy: int) -> str:
    sx = f"E{gx:02d}" if gx >= 0 else f"W{abs(gx):02d}"
    sy = f"N{gy:02d}" if gy >= 0 else f"S{abs(gy):02d}"
    return f"T_{sx}_{sy}"


def tile_tag_blend(gx: int, gy: int) -> str:
    sx = f"m{abs(gx)}" if gx < 0 else str(gx)
    sy = f"m{abs(gy)}" if gy < 0 else str(gy)
    return f"T_{sx}_{sy}"


def local_bl_to_latlon(x_bl: float, y_bl: float) -> Tuple[float, float]:
    mx = MX0 + x_bl / COS_LAT0
    my = MY0 + y_bl / COS_LAT0
    lon = math.degrees(mx / R_EARTH)
    lat = math.degrees(2.0 * math.atan(math.exp(my / R_EARTH)) - math.pi / 2.0)
    return lat, lon


def latlon_to_local_bl(lat: float, lon: float) -> Tuple[float, float]:
    mx = R_EARTH * math.radians(lon)
    my = R_EARTH * math.log(math.tan(math.pi / 4.0 + math.radians(lat) / 2.0))
    return (mx - MX0) * COS_LAT0, (my - MY0) * COS_LAT0


def load_opt_image(img_name: str, fallback_img: Optional[bpy.types.Image]) -> Optional[bpy.types.Image]:
    opt_path = OPT_TEX_DIR / img_name
    if opt_path.exists():
        loaded = bpy.data.images.load(str(opt_path), check_existing=True)
        loaded.name = f"WEB_{img_name}"
        return loaded
    return fallback_img


def prepare_materials_for_gltf() -> Dict[str, Tuple[float, float, float, float]]:
    """Đơn giản hóa shader Blender về Principled BSDF chuẩn glTF 2.0 và trích UV bounds địa hình."""
    terrain_uv_bounds: Dict[str, Tuple[float, float, float, float]] = {}

    for mat in list(bpy.data.materials):
        if not mat.use_nodes or not mat.node_tree:
            continue
        nt = mat.node_tree

        if mat.name.startswith("BM_Mat_Terrain_"):
            mr_nodes = [n for n in nt.nodes if n.type == "MAP_RANGE"]
            tex_nodes = [n for n in nt.nodes if n.type == "TEX_IMAGE"]
            mr_x = min(mr_nodes, key=lambda n: n.name) if mr_nodes else None
            mr_y = max(mr_nodes, key=lambda n: n.name) if len(mr_nodes) >= 2 else mr_x
            if mr_x and mr_y:
                xmin = float(mr_x.inputs[1].default_value)
                xmax = float(mr_x.inputs[2].default_value)
                ymin = float(mr_y.inputs[1].default_value)
                ymax = float(mr_y.inputs[2].default_value)
            else:
                xmin, xmax, ymin, ymax = -5400.0, 5400.0, -5400.0, 5400.0
            terrain_uv_bounds[mat.name] = (xmin, xmax, ymin, ymax)

            orig_img = tex_nodes[0].image if tex_nodes else None
            img_name = orig_img.name if orig_img else ""
            web_img = load_opt_image(img_name, orig_img) if img_name else orig_img

            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            bsdf.inputs["Roughness"].default_value = 0.88
            bsdf.inputs["Metallic"].default_value = 0.0
            if web_img is not None:
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = web_img
                tex.extension = "EXTEND"
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        elif mat.name == "BM_Mat_Roof_CharSolid":
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            bsdf.inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.68
            bsdf.inputs["Metallic"].default_value = 0.0
            vcol = nt.nodes.new("ShaderNodeVertexColor")
            vcol.layer_name = "Col"
            nt.links.new(vcol.outputs["Color"], bsdf.inputs["Base Color"])
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        elif mat.name == "BM_Mat_Parapet_Trim":
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            bsdf.inputs["Base Color"].default_value = (0.76, 0.75, 0.72, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.72
            bsdf.inputs["Metallic"].default_value = 0.0
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        elif mat.name.startswith("BM_Mat_Facade_"):
            tex_nodes = [n for n in nt.nodes if n.type == "TEX_IMAGE"]
            albedo_img = None
            for tn in tex_nodes:
                if tn.image and "albedo" in tn.image.name.lower():
                    albedo_img = tn.image
                    break
            if albedo_img is None and tex_nodes:
                albedo_img = tex_nodes[0].image
            web_img = load_opt_image(albedo_img.name, albedo_img) if albedo_img else None
            is_hr = "_hr_" in mat.name.lower()

            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            bsdf.inputs["Roughness"].default_value = 0.36 if is_hr else 0.72
            bsdf.inputs["Metallic"].default_value = 0.14 if is_hr else 0.0
            if web_img is not None:
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = web_img
                tex.extension = "REPEAT"
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        elif mat.name == "BM_Mat_Water_MapSKP":
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            bsdf.inputs["Base Color"].default_value = (0.04, 0.18, 0.28, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.14
            bsdf.inputs["Metallic"].default_value = 0.10
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        elif mat.name == "BM_Mat_Water_Sea_Unified":
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            bsdf.inputs["Base Color"].default_value = (0.05, 0.22, 0.34, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.14
            bsdf.inputs["Metallic"].default_value = 0.12
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = 0.82
            if hasattr(mat, "blend_method"):
                mat.blend_method = "BLEND"
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    return terrain_uv_bounds


def convert_building_roof_color_to_corner(obj: bpy.types.Object) -> None:
    """Chuyển bm_roof_col (FACE) sang Color Attribute 'Col' (CORNER) để glTF exporter giữ đủ màu mái."""
    me = obj.data
    if not me or not me.polygons:
        return
    src_attr = me.attributes.get("bm_roof_col")
    if src_attr is None:
        return

    n_poly = len(me.polygons)
    poly_rgba = np.ones((n_poly, 4), dtype=np.float32)
    flat = np.empty(n_poly * 4, dtype=np.float32)
    src_attr.data.foreach_get("color", flat)
    poly_rgba[:] = flat.reshape(n_poly, 4)

    # Mọi face không phải slot mái (0) đều giữ (1,1,1,1) để không làm đổi màu texture tường Facade
    mat_indices = np.empty(n_poly, dtype=np.int32)
    me.polygons.foreach_get("material_index", mat_indices)
    roof_slot = 0
    for idx, m in enumerate(me.materials):
        if m and m.name == "BM_Mat_Roof_CharSolid":
            roof_slot = idx
            break
    poly_rgba[mat_indices != roof_slot] = (1.0, 1.0, 1.0, 1.0)

    loop_totals = np.empty(n_poly, dtype=np.int32)
    me.polygons.foreach_get("loop_total", loop_totals)
    corner_rgba = np.repeat(poly_rgba, loop_totals, axis=0)

    old_col = me.color_attributes.get("Col")
    if old_col is not None:
        me.color_attributes.remove(old_col)
    col_attr = me.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
    col_attr.data.foreach_set("color", corner_rgba.ravel())
    me.color_attributes.active_color = col_attr
    me.color_attributes.render_color_index = list(me.color_attributes).index(col_attr)
    me.update()


def build_decimated_terrain_copy(
    orig_obj: bpy.types.Object,
    tile_id: str,
    uv_bounds: Tuple[float, float, float, float],
) -> Tuple[bpy.types.Object, Dict[str, float]]:
    """Tạo bản sao lưới địa hình 161x161 (step=2 từ 321x321), bảo toàn 0.000m mọi đỉnh biên chẵn và gắn UVMap."""
    me = orig_obj.data
    n_v = len(me.vertices)
    co = np.empty(n_v * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n_v, 3)

    x_min = float(co[:, 0].min())
    y_min = float(co[:, 1].min())
    z_min = float(co[:, 2].min())
    z_max = float(co[:, 2].max())
    z_med = float(np.median(co[:, 2]))

    res = 321
    step_m = 31.25
    ix = np.clip(np.rint((co[:, 0] - x_min) / step_m).astype(np.int32), 0, res - 1)
    iy = np.clip(np.rint((co[:, 1] - y_min) / step_m).astype(np.int32), 0, res - 1)

    grid_x = np.zeros((res, res), dtype=np.float32)
    grid_y = np.zeros((res, res), dtype=np.float32)
    grid_z = np.zeros((res, res), dtype=np.float32)
    grid_x[iy, ix] = co[:, 0]
    grid_y[iy, ix] = co[:, 1]
    grid_z[iy, ix] = co[:, 2]

    sub_x = grid_x[0::2, 0::2]
    sub_y = grid_y[0::2, 0::2]
    sub_z = grid_z[0::2, 0::2]
    sres = sub_z.shape[0]  # 161

    verts_arr = np.stack([sub_x, sub_y, sub_z], axis=-1).reshape(-1, 3).astype(np.float32)

    r_idx = np.arange(sres - 1, dtype=np.int32)[:, None]
    c_idx = np.arange(sres - 1, dtype=np.int32)[None, :]
    v00 = r_idx * sres + c_idx
    v10 = v00 + 1
    v01 = v00 + sres
    v11 = v01 + 1
    faces_arr = np.stack([v00, v10, v11, v01], axis=-1).reshape(-1, 4).astype(np.int32)

    mesh_name = f"TERRAIN_{tile_id}"
    new_me = bpy.data.meshes.new(mesh_name)
    n_verts = verts_arr.shape[0]
    n_polys = faces_arr.shape[0]

    new_me.vertices.add(n_verts)
    new_me.vertices.foreach_set("co", verts_arr.ravel())

    new_me.loops.add(n_polys * 4)
    new_me.loops.foreach_set("vertex_index", faces_arr.ravel())

    new_me.polygons.add(n_polys)
    new_me.polygons.foreach_set("loop_start", np.arange(0, n_polys * 4, 4, dtype=np.int32))
    new_me.polygons.foreach_set("loop_total", np.full(n_polys, 4, dtype=np.int32))

    # UVMap chuẩn glTF từ Map Range gốc
    ux_min, ux_max, uy_min, uy_max = uv_bounds
    dx_u = max(1e-6, ux_max - ux_min)
    dy_u = max(1e-6, uy_max - uy_min)
    u_vert = (verts_arr[:, 0] - ux_min) / dx_u
    v_vert = (verts_arr[:, 1] - uy_min) / dy_u
    uv_vert = np.stack([u_vert, v_vert], axis=-1).astype(np.float32)
    loop_verts = faces_arr.ravel()
    uv_loops = uv_vert[loop_verts].ravel()

    uv_layer = new_me.uv_layers.new(name="UVMap")
    uv_layer.data.foreach_set("uv", uv_loops)

    if orig_obj.data.materials:
        for m in orig_obj.data.materials:
            new_me.materials.append(m)

    new_me.update()
    new_obj = bpy.data.objects.new(mesh_name, new_me)
    bpy.context.scene.collection.objects.link(new_obj)

    return new_obj, {
        "min_y_m": round(z_min, 3),
        "max_y_m": round(z_max, 3),
        "median_y_m": round(z_med, 3),
    }


def extract_highrise_clusters_gis(obj: bpy.types.Object) -> List[Dict[str, Any]]:
    """Phân cụm từng tòa cao tầng (>=21m) trong 02A_Buildings_Highrise_* để xuất GIS JSON."""
    me = obj.data
    if not me or len(me.vertices) == 0 or len(me.polygons) == 0:
        return []

    n_v = len(me.vertices)
    adj: List[List[int]] = [[] for _ in range(n_v)]
    for e in me.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)

    co = np.empty(n_v * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n_v, 3)

    visited = [False] * n_v
    clusters: List[Dict[str, Any]] = []
    for start in range(n_v):
        if visited[start]:
            continue
        comp = []
        q = deque([start])
        visited[start] = True
        while q:
            u = q.popleft()
            comp.append(u)
            for nb in adj[u]:
                if not visited[nb]:
                    visited[nb] = True
                    q.append(nb)
        if len(comp) < 8:
            continue
        pts = co[comp]
        xmin, ymin, zmin = pts.min(axis=0).tolist()
        xmax, ymax, zmax = pts.max(axis=0).tolist()
        h = float(zmax - zmin)
        if h < 18.0:
            continue
        cx = float((xmin + xmax) * 0.5)
        cy = float((ymin + ymax) * 0.5)
        lat, lon = local_bl_to_latlon(cx, cy)
        clusters.append({
            "x_gltf": round(cx, 2),
            "y_ground_m": round(float(zmin), 2),
            "z_gltf": round(-cy, 2),
            "height_m": round(h, 2),
            "span_x_m": round(float(xmax - xmin), 2),
            "span_z_m": round(float(ymax - ymin), 2),
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "approx_floors": max(5, int(round(h / 3.5))),
        })
    clusters.sort(key=lambda c: c["height_m"], reverse=True)
    return clusters


def export_selection_glb(objs: List[bpy.types.Object], out_path: Path) -> int:
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_image_format="JPEG",
        export_jpeg_quality=86,
        export_texcoords=True,
        export_normals=True,
        export_attributes=True,
    )
    return out_path.stat().st_size


def export_trees_bin(tree_obj: Optional[bpy.types.Object], out_path: Path) -> int:
    if tree_obj is None or not tree_obj.data or len(tree_obj.data.vertices) == 0:
        return 0
    me = tree_obj.data
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n, 3)

    # Tạo deterministic scale & yaw từ vị trí (giống BlendMax_StreetTrees 0.55..0.90)
    seed = np.abs(np.sin(co[:, 0] * 12.9898 + co[:, 1] * 78.233) * 43758.5453) % 1.0
    seed2 = np.abs(np.sin(co[:, 0] * 39.346 + co[:, 1] * 11.135) * 24634.6345) % 1.0
    scale = (0.65 + seed * 0.45).astype(np.float32)
    yaw = (seed2 * math.tau).astype(np.float32)

    # glTF Y-up: (X_bl, Z_bl, -Y_bl, scale, yaw)
    out_arr = np.stack([co[:, 0], co[:, 2], -co[:, 1], scale, yaw], axis=-1).astype(np.float32)
    out_path.write_bytes(out_arr.tobytes())
    return n


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tiles", nargs="*", default=[], help="Chỉ export danh sách TILE_ID cụ thể")
    parser.add_argument("--split-lowrise", nargs="*", default=[], help="Tách 02B_Lowrise của các TILE_ID thành *_buildings.glb")
    parser.add_argument("--skip-sea", action="store_true")
    parser.add_argument("--skip-meta", action="store_true")
    args, _ = parser.parse_known_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])

    t0 = time.time()
    TILES_OUT.mkdir(parents=True, exist_ok=True)
    GIS_OUT.mkdir(parents=True, exist_ok=True)

    terrain_uv_bounds = prepare_materials_for_gltf()

    filter_tiles = set(args.tiles) if args.tiles else None
    split_tiles = set(args.split_lowrise)
    all_meta: List[Dict[str, Any]] = []

    for gx in GX_RANGE:
        for gy in GY_RANGE:
            tid = tile_id_web(gx, gy)
            if filter_tiles is not None and tid not in filter_tiles:
                continue
            tag = tile_tag_blend(gx, gy)

            terr_orig = bpy.data.objects.get(f"01_Terrain_{tag}")
            if terr_orig is None:
                print(f"[WARN] Thiếu {tag}")
                continue

            hr_obj = bpy.data.objects.get(f"02A_Buildings_Highrise_{tag}")
            lr_obj = bpy.data.objects.get(f"02B_Buildings_Lowrise_{tag}")
            rm_obj = bpy.data.objects.get(f"03A_Roads_Main_{tag}")
            ra_obj = bpy.data.objects.get(f"03B_Roads_Alley_{tag}")
            wat_obj = bpy.data.objects.get(f"04_Water_{tag}")
            tree_obj = bpy.data.objects.get(f"05_Trees_{tag}")

            for bobj in (hr_obj, lr_obj):
                if bobj is not None:
                    convert_building_roof_color_to_corner(bobj)

            uv_b = terrain_uv_bounds.get(f"BM_Mat_Terrain_{tag}", (-5400.0, 5400.0, -5400.0, 5400.0))
            terr_copy, elev_stats = build_decimated_terrain_copy(terr_orig, tid, uv_b)

            base_objs = [terr_copy]
            for opt_o in (hr_obj, rm_obj, ra_obj, wat_obj):
                if opt_o is not None and len(opt_o.data.polygons) > 0:
                    base_objs.append(opt_o)

            extra_glb_url = None
            extra_glb_bytes = 0
            if tid in split_tiles and lr_obj is not None and len(lr_obj.data.polygons) > 0:
                glb_path = TILES_OUT / f"{tid}.glb"
                glb_bytes = export_selection_glb(base_objs, glb_path)
                bld_path = TILES_OUT / f"{tid}_buildings.glb"
                extra_glb_bytes = export_selection_glb([lr_obj], bld_path)
                extra_glb_url = f"./assets/tiles/{tid}_buildings.glb"
            else:
                if lr_obj is not None and len(lr_obj.data.polygons) > 0:
                    base_objs.append(lr_obj)
                glb_path = TILES_OUT / f"{tid}.glb"
                glb_bytes = export_selection_glb(base_objs, glb_path)

            # Dọn mesh tạm của terr_copy ngay để tiết kiệm RAM
            tmp_mesh = terr_copy.data
            bpy.data.objects.remove(terr_copy, do_unlink=True)
            if tmp_mesh and tmp_mesh.users == 0:
                bpy.data.meshes.remove(tmp_mesh)

            tree_cnt = export_trees_bin(tree_obj, TILES_OUT / f"{tid}_trees.bin")

            # Tính bounds & GIS
            cx_bl = gx * 10000.0
            cy_bl = gy * 10000.0
            sw_lat, sw_lon = local_bl_to_latlon(cx_bl - 5000.0, cy_bl - 5000.0)
            ne_lat, ne_lon = local_bl_to_latlon(cx_bl + 5000.0, cy_bl + 5000.0)

            highrise_clusters = extract_highrise_clusters_gis(hr_obj) if (hr_obj and tid in PRIORITY_GIS_TILES) else []
            if tid in PRIORITY_GIS_TILES:
                gis_sum = {
                    "tile_id": tid,
                    "blend_tag": tag,
                    "gx": gx,
                    "gy": gy,
                    "bounds_gltf": {
                        "x_min": cx_bl - 5000.0,
                        "x_max": cx_bl + 5000.0,
                        "z_min": -cy_bl - 5000.0,
                        "z_max": -cy_bl + 5000.0,
                    },
                    "bounds_wgs84": {
                        "lat_min": round(sw_lat, 6),
                        "lat_max": round(ne_lat, 6),
                        "lon_min": round(sw_lon, 6),
                        "lon_max": round(ne_lon, 6),
                    },
                    "elevation_m": elev_stats,
                    "counts": {
                        "highrise_polys": len(hr_obj.data.polygons) if hr_obj else 0,
                        "lowrise_polys": len(lr_obj.data.polygons) if lr_obj else 0,
                        "roads_main_polys": len(rm_obj.data.polygons) if rm_obj else 0,
                        "roads_alley_polys": len(ra_obj.data.polygons) if ra_obj else 0,
                        "trees": tree_cnt,
                    },
                    "highrise_clusters": highrise_clusters,
                }
                (GIS_OUT / f"{tid}_gis_summary.json").write_text(
                    json.dumps(gis_sum, ensure_ascii=False, indent=2), encoding="utf-8"
                )

            entry = {
                "tile_id": tid,
                "blend_tag": tag,
                "gx": gx,
                "gy": gy,
                "ix": gx,
                "iz": -gy,
                "center_x": cx_bl,
                "center_z": -cy_bl,
                "bounds_gltf": {
                    "x_min": cx_bl - 5000.0,
                    "x_max": cx_bl + 5000.0,
                    "z_min": -cy_bl - 5000.0,
                    "z_max": -cy_bl + 5000.0,
                },
                "bounds_wgs84": {
                    "lat_min": round(sw_lat, 6),
                    "lat_max": round(ne_lat, 6),
                    "lon_min": round(sw_lon, 6),
                    "lon_max": round(ne_lon, 6),
                },
                "elevation_m": elev_stats,
                "glb_url": f"./assets/tiles/{tid}.glb",
                "glb_bytes": glb_bytes,
                "extra_glb_url": extra_glb_url,
                "extra_glb_bytes": extra_glb_bytes,
                "trees_url": f"./assets/tiles/{tid}_trees.bin" if tree_cnt > 0 else None,
                "trees_count": tree_cnt,
                "satellite_url": f"./assets/gis/{tid}_satellite.jpg",
                "gis_summary_url": f"./assets/gis/{tid}_gis_summary.json" if tid in PRIORITY_GIS_TILES else None,
                "highrise_polys": len(hr_obj.data.polygons) if hr_obj else 0,
                "lowrise_polys": len(lr_obj.data.polygons) if lr_obj else 0,
                "roads_polys": (len(rm_obj.data.polygons) if rm_obj else 0) + (len(ra_obj.data.polygons) if ra_obj else 0),
            }
            all_meta.append(entry)
            print(f"[EXPORTED] {tid}: glb={glb_bytes/1e6:.2f}MB extra={extra_glb_bytes/1e6:.2f}MB trees={tree_cnt} elev={elev_stats}")

    if not args.skip_sea:
        sea_obj = bpy.data.objects.get("04_Water_Sea_DaNang")
        if sea_obj is not None:
            sea_bytes = export_selection_glb([sea_obj], TILES_OUT / "DANANG_SEA_SURFACE.glb")
            print(f"[EXPORTED] DANANG_SEA_SURFACE.glb: {sea_bytes/1e3:.1f} KB")

    if not args.skip_meta:
        meta_path = GIS_OUT / "danang_tiles_meta.json"
        if filter_tiles and meta_path.exists():
            old_list = json.loads(meta_path.read_text(encoding="utf-8")).get("tiles", [])
            by_id = {t["tile_id"]: t for t in old_list}
            for t in all_meta:
                by_id[t["tile_id"]] = t
            merged = sorted(by_id.values(), key=lambda x: (x["gx"], x["gy"]))
        else:
            merged = all_meta
        meta_path.write_text(
            json.dumps({"tiles": merged, "elapsed_sec": round(time.time() - t0, 2)}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    print(f"DONE_EXPORT in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
