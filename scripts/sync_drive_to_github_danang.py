# -*- coding: utf-8 -*-
"""
Đồng bộ kết quả 1:1 mới từ không gian cộng tác Google Drive (DANANG_3D_DIGITAL_TWIN)
sang repo GitHub local, thực hiện DEM-Conformal Rebasing cho 10 tiểu khu lên địa hình thật,
tính độ sâu bệ móng cho công trình trên sườn dốc, kiểm định GLB, nén Draco,
cập nhật api/world-index.json + TASK_BOARD.json, và đẩy lên GitHub Pages (tùy chọn --push).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Set, Tuple

import numpy as np

REPO_DIR = Path(r"D:\MAA\DANANG_TERRAIN_3D\danang-3d-digital-twin")
DEFAULT_DRIVE_PROJECT = Path(r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\DANANG_3D_DIGITAL_TWIN")
DRACO_WORKER = REPO_DIR / "scripts" / "draco_compress_worker.mjs"
TOOLS_NM = r"D:\MAA\HCMC_3D_DIGITAL_TWIN\tools_env\node_modules"

TERRAIN_FOLLOW_KEYS = (
    "ROAD",
    "RAILWAY",
    "WATER",
    "PROMENADE",
    "SEAWALL",
    "CLIFF",
    "ROCK",
    "CORAL",
    "PLAZA",
)


def parse_glb_raw(path: Path) -> Tuple[Dict[str, Any], bytearray]:
    raw = path.read_bytes()
    if len(raw) < 28 or raw[:4] != b"glTF":
        raise ValueError(f"{path.name} sai header glTF")
    jlen, jtype = struct.unpack_from("<II", raw, 12)
    if jtype != 0x4E4F534A:
        raise ValueError(f"{path.name} thiếu JSON chunk")
    gltf = json.loads(raw[20 : 20 + jlen].decode("utf-8"))
    b_off = 20 + jlen
    blen, btype = struct.unpack_from("<II", raw, b_off)
    if btype != 0x004E4942:
        raise ValueError(f"{path.name} thiếu BIN chunk")
    bin_buf = bytearray(raw[b_off + 8 : b_off + 8 + blen])
    return gltf, bin_buf


def write_glb_raw(path: Path, gltf: Dict[str, Any], bin_buf: bytearray) -> None:
    while len(bin_buf) % 4 != 0:
        bin_buf.append(0)
    if not gltf.get("buffers"):
        gltf["buffers"] = [{"byteLength": len(bin_buf)}]
    else:
        gltf["buffers"][0]["byteLength"] = len(bin_buf)
        gltf["buffers"][0].pop("uri", None)

    jbytes = bytearray(json.dumps(gltf, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    while len(jbytes) % 4 != 0:
        jbytes.append(0x20)

    total_len = 12 + 8 + len(jbytes) + 8 + len(bin_buf)
    header = struct.pack("<4sII", b"glTF", 2, total_len)
    jh = struct.pack("<II", len(jbytes), 0x4E4F534A)
    bh = struct.pack("<II", len(bin_buf), 0x004E4942)
    tmp_path = path.with_suffix(".glb.tmp")
    tmp_path.write_bytes(header + jh + bytes(jbytes) + bh + bytes(bin_buf))
    tmp_path.replace(path)


def read_pos_acc_vec3(gltf: Dict[str, Any], bin_buf: bytearray, acc_idx: int) -> np.ndarray:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    base_off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    cnt = int(acc["count"])
    stride = int(bv.get("byteStride") or 12)
    if acc.get("componentType") != 5126:
        raise ValueError(f"POSITION componentType={acc.get('componentType')} chưa hỗ trợ")
    if stride == 12:
        return np.frombuffer(bin_buf, dtype=np.float32, count=cnt * 3, offset=base_off).reshape(cnt, 3).copy()
    pts = np.empty((cnt, 3), dtype=np.float32)
    for i in range(cnt):
        pts[i] = struct.unpack_from("<fff", bin_buf, base_off + i * stride)
    return pts


def write_pos_acc_vec3(gltf: Dict[str, Any], bin_buf: bytearray, acc_idx: int, pts: np.ndarray) -> None:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    base_off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    cnt = int(acc["count"])
    stride = int(bv.get("byteStride") or 12)
    pts32 = np.asarray(pts, dtype=np.float32)
    if stride == 12:
        raw_bytes = pts32.tobytes()
        bin_buf[base_off : base_off + cnt * 12] = raw_bytes
    else:
        for i in range(cnt):
            struct.pack_into("<fff", bin_buf, base_off + i * stride, float(pts32[i, 0]), float(pts32[i, 1]), float(pts32[i, 2]))
    acc["min"] = [float(pts32[:, 0].min()), float(pts32[:, 1].min()), float(pts32[:, 2].min())]
    acc["max"] = [float(pts32[:, 0].max()), float(pts32[:, 1].max()), float(pts32[:, 2].max())]


def read_indices_1d(gltf: Dict[str, Any], bin_buf: bytearray, acc_idx: int) -> np.ndarray:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    base_off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    cnt = int(acc["count"])
    ctype = int(acc["componentType"])
    dt = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32}.get(ctype)
    if dt is None:
        raise ValueError(f"Indices componentType={ctype} không hợp lệ")
    stride = int(bv.get("byteStride") or np.dtype(dt).itemsize)
    if stride == np.dtype(dt).itemsize:
        return np.frombuffer(bin_buf, dtype=dt, count=cnt, offset=base_off).astype(np.int64)
    fmt = {5121: "<B", 5123: "<H", 5125: "<I"}[ctype]
    out = np.empty(cnt, dtype=np.int64)
    for i in range(cnt):
        out[i] = struct.unpack_from(fmt, bin_buf, base_off + i * stride)[0]
    return out


def verify_glb_basic(path: Path, max_mb: float = 24.0) -> Dict[str, Any]:
    sz = path.stat().st_size
    if sz > max_mb * 1e6:
        raise ValueError(f"{path.name} vượt quá {max_mb} MB ({sz/1e6:.2f} MB)")
    raw = path.read_bytes()
    if len(raw) < 28 or raw[:4] != b"glTF":
        raise ValueError(f"{path.name} sai header glTF")
    jlen, jtype = struct.unpack_from("<II", raw, 12)
    if jtype != 0x4E4F534A:
        raise ValueError(f"{path.name} thiếu JSON chunk")
    gltf = json.loads(raw[20 : 20 + jlen].decode("utf-8"))
    return {"bytes": sz, "meshes": len(gltf.get("meshes", [])), "images": len(gltf.get("images", []))}


def build_real_dem_sampler(repo_dir: Path) -> Callable[[np.ndarray, np.ndarray], np.ndarray]:
    """Đọc lưới TERRAIN_T_* 161x161 từ toàn bộ 24 ô GLB gốc để nội suy cao độ DEM thực tế."""
    wi = json.loads((repo_dir / "api" / "world-index.json").read_text(encoding="utf-8"))
    tiles_dem: List[Tuple[float, float, float, np.ndarray]] = []
    step = 62.5
    for t in wi.get("tiles", []):
        tp = repo_dir / "assets" / "tiles" / f"{t['tile_id']}.glb"
        if not tp.exists():
            continue
        gltf, bin_buf = parse_glb_raw(tp)
        for m in gltf.get("meshes", []):
            if "TERRAIN" in (m.get("name") or "").upper():
                pi = m["primitives"][0]["attributes"]["POSITION"]
                pts = read_pos_acc_vec3(gltf, bin_buf, pi)
                xmin = float(pts[:, 0].min())
                zmin = float(pts[:, 2].min())
                ix = np.clip(np.rint((pts[:, 0] - xmin) / step).astype(np.int32), 0, 160)
                iz = np.clip(np.rint((pts[:, 2] - zmin) / step).astype(np.int32), 0, 160)
                grid = np.zeros((161, 161), dtype=np.float32)
                grid[iz, ix] = pts[:, 1]
                tiles_dem.append((xmin, zmin, step, grid))
                break

    def sample_vec(xs: np.ndarray, zs: np.ndarray) -> np.ndarray:
        xs_arr = np.asarray(xs, dtype=np.float64)
        zs_arr = np.asarray(zs, dtype=np.float64)
        scalar = xs_arr.ndim == 0
        xs1 = np.atleast_1d(xs_arr)
        zs1 = np.atleast_1d(zs_arr)
        out = np.zeros_like(xs1, dtype=np.float64)
        assigned = np.zeros(xs1.shape, dtype=bool)
        for xmin, zmin, st, grid in tiles_dem:
            mask = (
                (~assigned)
                & (xs1 >= xmin - 1e-3)
                & (xs1 <= xmin + 10000.0 + 1e-3)
                & (zs1 >= zmin - 1e-3)
                & (zs1 <= zmin + 10000.0 + 1e-3)
            )
            if not np.any(mask):
                continue
            fx = np.clip((xs1[mask] - xmin) / st, 0.0, 159.9999)
            fz = np.clip((zs1[mask] - zmin) / st, 0.0, 159.9999)
            i0 = fx.astype(np.int32)
            j0 = fz.astype(np.int32)
            tx = fx - i0
            tz = fz - j0
            y00 = grid[j0, i0]
            y10 = grid[j0, i0 + 1]
            y01 = grid[j0 + 1, i0]
            y11 = grid[j0 + 1, i0 + 1]
            out[mask] = (y00 * (1.0 - tx) + y10 * tx) * (1.0 - tz) + (y01 * (1.0 - tx) + y11 * tx) * tz
            assigned[mask] = True
        return float(out[0]) if scalar else out

    return sample_vec


def build_mb_dem_sampler(
    gltf: Dict[str, Any], bin_buf: bytearray, terr_meshes: List[Dict[str, Any]]
) -> Callable[[np.ndarray, np.ndarray], np.ndarray]:
    """Xây lưới nội suy DEM 64x64 từ TERRAIN_MB_* gốc trong file tiểu khu."""
    all_pts = []
    for m in terr_meshes:
        for pr in m.get("primitives", []):
            pi = pr.get("attributes", {}).get("POSITION")
            if pi is not None:
                all_pts.append(read_pos_acc_vec3(gltf, bin_buf, pi))
    pts = np.vstack(all_pts)
    xmin, zmin = float(pts[:, 0].min()), float(pts[:, 2].min())
    xmax, zmax = float(pts[:, 0].max()), float(pts[:, 2].max())
    gres = 64
    dx = max(1e-3, (xmax - xmin) / (gres - 1))
    dz = max(1e-3, (zmax - zmin) / (gres - 1))

    sums = np.zeros((gres, gres), dtype=np.float64)
    cnts = np.zeros((gres, gres), dtype=np.int32)
    ix = np.clip(np.rint((pts[:, 0] - xmin) / dx).astype(np.int32), 0, gres - 1)
    iz = np.clip(np.rint((pts[:, 2] - zmin) / dz).astype(np.int32), 0, gres - 1)
    np.add.at(sums, (iz, ix), pts[:, 1])
    np.add.at(cnts, (iz, ix), 1)

    grid = np.zeros((gres, gres), dtype=np.float64)
    has = cnts > 0
    grid[has] = sums[has] / cnts[has]

    # Lấp ô trống bằng giãn nở trung bình 4-hướng tới khi phủ kín lưới 64x64
    for _ in range(gres * 2):
        if np.all(has):
            break
        acc_s = np.zeros_like(grid)
        acc_c = np.zeros_like(cnts)
        for sz, sx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            src_z0 = max(0, -sz)
            src_z1 = gres - max(0, sz)
            dst_z0 = max(0, sz)
            dst_z1 = gres - max(0, -sz)
            src_x0 = max(0, -sx)
            src_x1 = gres - max(0, sx)
            dst_x0 = max(0, sx)
            dst_x1 = gres - max(0, -sx)
            m_valid = has[src_z0:src_z1, src_x0:src_x1]
            acc_s[dst_z0:dst_z1, dst_x0:dst_x1] += np.where(m_valid, grid[src_z0:src_z1, src_x0:src_x1], 0.0)
            acc_c[dst_z0:dst_z1, dst_x0:dst_x1] += m_valid.astype(np.int32)
        fill = (~has) & (acc_c > 0)
        if not np.any(fill):
            break
        grid[fill] = acc_s[fill] / acc_c[fill]
        has[fill] = True

    def sample_vec(xs: np.ndarray, zs: np.ndarray) -> np.ndarray:
        xs1 = np.atleast_1d(np.asarray(xs, dtype=np.float64))
        zs1 = np.atleast_1d(np.asarray(zs, dtype=np.float64))
        fx = np.clip((xs1 - xmin) / dx, 0.0, gres - 1.0001)
        fz = np.clip((zs1 - zmin) / dz, 0.0, gres - 1.0001)
        i0 = fx.astype(np.int32)
        j0 = fz.astype(np.int32)
        tx = fx - i0
        tz = fz - j0
        y00 = grid[j0, i0]
        y10 = grid[j0, i0 + 1]
        y01 = grid[j0 + 1, i0]
        y11 = grid[j0 + 1, i0 + 1]
        return (y00 * (1.0 - tx) + y10 * tx) * (1.0 - tz) + (y01 * (1.0 - tx) + y11 * tx) * tz

    return sample_vec


def shift_mesh_vertical_components(
    pts: np.ndarray,
    prim_indices_list: List[np.ndarray],
    mb_dem_fn: Callable[[np.ndarray, np.ndarray], np.ndarray],
    real_dem_fn: Callable[[np.ndarray, np.ndarray], np.ndarray],
) -> np.ndarray:
    """Gom đỉnh theo liên kết tam giác + khóa (x,z) 25cm để dịch nguyên khối công trình/cây."""
    n = pts.shape[0]
    parent = list(range(n))

    def find(u: int) -> int:
        while parent[u] != u:
            parent[u] = parent[parent[u]]
            u = parent[u]
        return u

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for idx in prim_indices_list:
        for k in range(0, len(idx) - 2, 3):
            a, b, c = int(idx[k]), int(idx[k + 1]), int(idx[k + 2])
            union(a, b)
            union(a, c)

    # Hợp nhất các đỉnh thẳng đứng trùng tọa độ mặt bằng (độ chia 25cm)
    qx = np.rint(pts[:, 0] * 4.0).astype(np.int64)
    qz = np.rint(pts[:, 2] * 4.0).astype(np.int64)
    first_at_cell: Dict[Tuple[int, int], int] = {}
    for i in range(n):
        key = (int(qx[i]), int(qz[i]))
        prev = first_at_cell.get(key)
        if prev is None:
            first_at_cell[key] = i
        else:
            union(prev, i)

    roots = np.array([find(i) for i in range(n)], dtype=np.int64)
    uniq_roots, inv = np.unique(roots, return_inverse=True)
    m_comp = len(uniq_roots)
    sum_x = np.bincount(inv, weights=pts[:, 0], minlength=m_comp)
    sum_z = np.bincount(inv, weights=pts[:, 2], minlength=m_comp)
    cnt_c = np.bincount(inv, minlength=m_comp)
    cx = sum_x / np.maximum(1, cnt_c)
    cz = sum_z / np.maximum(1, cnt_c)
    dy_comp = real_dem_fn(cx, cz) - mb_dem_fn(cx, cz)

    out = pts.copy()
    out[:, 1] += dy_comp[inv].astype(np.float32)
    return out


def rebase_microblock_glb_to_real_dem(
    glb_path: Path, real_dem_fn: Callable[[np.ndarray, np.ndarray], np.ndarray]
) -> Dict[str, Any]:
    """Gỡ TERRAIN_MB & nước mực biển của tiểu khu và chiếu lại phần còn lại lên DEM thật."""
    gltf, bin_buf = parse_glb_raw(glb_path)
    meshes = gltf.get("meshes", [])
    terr_meshes = [m for m in meshes if "TERRAIN" in (m.get("name") or "").upper()]
    if not terr_meshes:
        return {"kept": len(meshes), "removed": 0, "reason": "NO_TERRAIN_MB"}

    mb_dem_fn = build_mb_dem_sampler(gltf, bin_buf, terr_meshes)

    remove_mesh_indices = set()
    kept_names: List[str] = []
    removed_names: List[str] = []

    for m_idx, m in enumerate(meshes):
        nm = (m.get("name") or "").upper()
        if "TERRAIN" in nm:
            remove_mesh_indices.add(m_idx)
            removed_names.append(m.get("name", ""))
            continue
        if "SEA" in nm or "WATER" in nm:
            ymax = -1e9
            for pr in m.get("primitives", []):
                pi = pr.get("attributes", {}).get("POSITION")
                if pi is not None:
                    acc = gltf["accessors"][pi]
                    if "max" in acc:
                        ymax = max(ymax, float(acc["max"][1]))
                    else:
                        ymax = max(ymax, float(read_pos_acc_vec3(gltf, bin_buf, pi)[:, 1].max()))
            if ymax <= 0.35:
                remove_mesh_indices.add(m_idx)
                removed_names.append(m.get("name", ""))
                continue
        kept_names.append(m.get("name", ""))

    # Gỡ các node tham chiếu mesh bị loại khỏi scene & children
    nodes = gltf.get("nodes", [])
    removed_node_indices = set()
    for n_idx, nd in enumerate(nodes):
        if nd.get("mesh") in remove_mesh_indices:
            if nd.get("children"):
                nd.pop("mesh", None)
            else:
                removed_node_indices.add(n_idx)

    if removed_node_indices:
        for sc in gltf.get("scenes", []):
            if "nodes" in sc:
                sc["nodes"] = [i for i in sc["nodes"] if i not in removed_node_indices]
        for nd in nodes:
            if "children" in nd:
                nd["children"] = [i for i in nd["children"] if i not in removed_node_indices]

    # Gom primitive theo POSITION accessor để chỉnh đúng 1 lần mỗi accessor
    acc_usage: Dict[int, Dict[str, Any]] = {}
    for m_idx, m in enumerate(meshes):
        if m_idx in remove_mesh_indices:
            continue
        nm = (m.get("name") or "").upper()
        is_follow = any(k in nm for k in TERRAIN_FOLLOW_KEYS)
        for pr in m.get("primitives", []):
            pi = pr.get("attributes", {}).get("POSITION")
            if pi is None:
                continue
            slot = acc_usage.setdefault(pi, {"follow": is_follow, "nm": nm, "indices_list": []})
            if is_follow:
                slot["follow"] = True
            ii = pr.get("indices")
            if ii is not None:
                slot["indices_list"].append(read_indices_1d(gltf, bin_buf, ii))

    for acc_idx, info in acc_usage.items():
        pts = read_pos_acc_vec3(gltf, bin_buf, acc_idx)
        if info["follow"]:
            xs, zs = pts[:, 0], pts[:, 2]
            mb_y = mb_dem_fn(xs, zs)
            real_y = real_dem_fn(xs, zs)
            new_y = pts[:, 1].astype(np.float64) + (real_y - mb_y)
            nm = info["nm"]
            if "ROAD" in nm or "PLAZA" in nm:
                new_y = np.maximum(new_y, real_y + 0.20)
            elif "WATER" in nm:
                new_y = np.maximum(new_y, real_y + 0.15)
            new_pts = pts.copy()
            new_pts[:, 1] = new_y.astype(np.float32)
        else:
            ind_list = info["indices_list"]
            if not ind_list:
                ind_list = [np.arange(pts.shape[0], dtype=np.int64)]
            new_pts = shift_mesh_vertical_components(pts, ind_list, mb_dem_fn, real_dem_fn)

        write_pos_acc_vec3(gltf, bin_buf, acc_idx, new_pts)

    write_glb_raw(glb_path, gltf, bin_buf)
    return {
        "kept": len(kept_names),
        "removed": len(removed_names),
        "removed_names": removed_names,
        "accessors_rebased": len(acc_usage),
    }


def parse_canonical_asset(stem: str) -> Tuple[str, int]:
    """Chuẩn hóa tên tài sản từ Drive: tách hậu tố trùng ' (1)' và phiên bản '_v2'."""
    s = re.sub(r"\s*\(\d+\)$", "", stem.strip())
    m = re.search(r"_v(\d+)$", s)
    ver = int(m.group(1)) if m else 1
    if m:
        s = s[: m.start()]
    return s, ver


def select_best_drive_glbs(
    src_root: Path, valid_ids: Set[str], max_mb: float = 24.0
) -> Dict[str, List[Dict[str, Any]]]:
    """Gom ứng viên GLB hợp lệ theo canonical_id, sắp xếp giảm dần theo (version, mtime)."""
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    if not src_root.exists():
        return grouped
    for gp in sorted(src_root.rglob("*.glb")):
        cid, ver = parse_canonical_asset(gp.stem)
        if cid not in valid_ids:
            continue
        try:
            info = verify_glb_basic(gp, max_mb=max_mb)
        except Exception as e:
            print(f"[SKIP_BAD_GLB] {gp.name}: {e}")
            continue
        st = gp.stat()
        grouped.setdefault(cid, []).append({
            "canonical_id": cid,
            "version": ver,
            "mtime": float(st.st_mtime),
            "size": int(st.st_size),
            "path": gp,
            "source_name": gp.name,
            "info": info,
        })
    for cid in grouped:
        grouped[cid].sort(key=lambda x: (x["version"], x["mtime"], x["size"]), reverse=True)
    return grouped


def cleanup_duplicate_asset_files(dst_root: Path, valid_ids: Set[str]) -> int:
    """Xóa mọi tệp GLB thừa (*_v2.glb, * (1).glb...) trong thư mục tài sản web."""
    removed = 0
    if not dst_root.exists():
        return 0
    for gp in dst_root.glob("*.glb"):
        if gp.stem not in valid_ids:
            gp.unlink()
            removed += 1
    return removed


def compress_draco_batch(files: List[Any]) -> None:
    if not files or not DRACO_WORKER.exists() or not shutil.which("node"):
        return
    jobs = []
    for item in files:
        if isinstance(item, tuple):
            fp, kind = item
        else:
            fp, kind = item, "landmark"
        jobs.append({"filePath": str(fp), "kind": kind})
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        json.dump(jobs, tf)
        jpath = tf.name
    try:
        env = dict(os.environ)
        env["HCMC_TOOLS_NODE_MODULES"] = TOOLS_NM
        proc = subprocess.run(["node", str(DRACO_WORKER), jpath], check=True, env=env, capture_output=True, text=True, encoding="utf-8")
        if proc.stdout.strip():
            try:
                res_list = json.loads(proc.stdout.strip().splitlines()[-1])
                ok_cnt = sum(1 for r in res_list if r.get("ok") and not r.get("skipped"))
                skip_cnt = sum(1 for r in res_list if r.get("skipped"))
                err_items = [r for r in res_list if not r.get("ok")]
                print(f"[DRACO_BATCH] compressed={ok_cnt}, skipped={skip_cnt}, errors={len(err_items)}")
                for er in err_items:
                    print(f"  [DRACO_ERR] {er.get('filePath')}: {er.get('error')}")
            except Exception:
                pass
    finally:
        if os.path.exists(jpath):
            os.remove(jpath)


def compute_landmark_skirt_m(lm: Dict[str, Any], real_dem_fn: Callable[[np.ndarray, np.ndarray], np.ndarray]) -> float:
    if lm.get("category") == "bridges":
        return 0.0
    cx = float(lm["x"])
    cz = float(lm["z"])
    gy = float(lm.get("ground_y", 0.0))
    spans = lm.get("span_m") or [80.0, 80.0]
    sx = float(spans[0]) * 0.5
    sz = float(spans[1]) * 0.5
    xs = []
    zs = []
    for dx in (-sx, 0.0, sx):
        for dz in (-sz, 0.0, sz):
            xs.append(cx + dx)
            zs.append(cz + dz)
    min_dem = float(np.min(real_dem_fn(np.array(xs), np.array(zs))))
    drop_m = gy - min_dem
    if drop_m >= 2.5:
        return round(drop_m + 6.0, 1)
    return 0.0


def sync_task_board_state(drive_root: Path) -> Dict[str, Any]:
    """Đồng bộ trạng thái TASK_BOARD.json giữa Local và Drive từ 00_STATE/results/."""
    src_results = drive_root / "00_STATE" / "results"
    tb_path = REPO_DIR / "state" / "TASK_BOARD.json"
    tb = json.loads(tb_path.read_text(encoding="utf-8"))
    if src_results.exists():
        done_ids = {p.name[:-len("_result.json")] for p in src_results.glob("*_result.json")}
        for t in tb.get("tasks", []):
            if t["task_id"] in done_ids:
                if t.get("status") == "pending":
                    t["status"] = "ready_for_qa"
                    t["version"] = max(int(t.get("version", 0)), 1)
                elif t.get("status") == "ready_for_qa":
                    t["version"] = max(int(t.get("version", 0)), 1)
        tb["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
        tb_json = json.dumps(tb, ensure_ascii=False, indent=2)
        tb_tmp = tb_path.with_suffix(".json.tmp")
        tb_tmp.write_text(tb_json, encoding="utf-8")
        tb_tmp.replace(tb_path)

        drive_tb = drive_root / "00_STATE" / "TASK_BOARD.json"
        drive_tmp = drive_tb.with_suffix(".json.tmp")
        drive_tmp.write_text(tb_json, encoding="utf-8")
        drive_tmp.replace(drive_tb)
    return tb


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--drive-dir", default=str(DEFAULT_DRIVE_PROJECT))
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--force-microblocks", action="store_true", help="Ép copy lại bản Drive và rebase lại toàn bộ 10 tiểu khu")
    ap.add_argument("--task-board-only", action="store_true", help="Chỉ đồng bộ TASK_BOARD.json giữa Local và Drive")
    args = ap.parse_args()

    drive_root = Path(args.drive_dir)
    if not drive_root.exists():
        raise RuntimeError(f"Không thấy thư mục Drive: {drive_root}")

    if args.task_board_only:
        tb = sync_task_board_state(drive_root)
        counts: Dict[str, int] = {}
        for t in tb.get("tasks", []):
            s = t.get("status", "unknown")
            counts[s] = counts.get(s, 0) + 1
        print(f"SYNC_BOARD_OK: {counts} | updated_at_utc={tb.get('updated_at_utc')}")
        return

    real_dem_fn = build_real_dem_sampler(REPO_DIR)

    wi_path = REPO_DIR / "api" / "world-index.json"
    wi = json.loads(wi_path.read_text(encoding="utf-8"))
    valid_lm_ids = {x["id"] for x in wi.get("landmarks", [])}
    valid_mb_ids = {x["block_id"] for x in wi.get("microblocks", [])}

    source_map_path = REPO_DIR / "state" / "drive_sync_source_map.json"
    if source_map_path.exists():
        source_map = json.loads(source_map_path.read_text(encoding="utf-8"))
    else:
        source_map = {"landmarks": {}, "microblocks": {}}
    source_map.setdefault("landmarks", {})
    source_map.setdefault("microblocks", {})

    # 1. Đồng bộ research_1to1 JSON (chuẩn hóa bỏ ' (1)' và chọn bản mới nhất)
    src_res = drive_root / "01_DATA_REFS" / "research_1to1"
    dst_res = REPO_DIR / "assets" / "gis" / "research_1to1"
    dst_res.mkdir(parents=True, exist_ok=True)
    synced_specs = 0
    if src_res.exists():
        best_specs: Dict[str, Path] = {}
        for jp in sorted(src_res.glob("*.json")):
            clean_stem = re.sub(r"\s*\(\d+\)$", "", jp.stem.strip())
            prev = best_specs.get(clean_stem)
            if prev is None or jp.stat().st_mtime > prev.stat().st_mtime:
                best_specs[clean_stem] = jp
        for clean_stem, jp in sorted(best_specs.items()):
            dst_j = dst_res / f"{clean_stem}.json"
            if not dst_j.exists() or jp.stat().st_mtime > dst_j.stat().st_mtime:
                shutil.copy2(jp, dst_j)
            synced_specs += 1
        for extra_j in dst_res.glob("*.json"):
            if re.search(r"\s*\(\d+\)$", extra_j.stem):
                extra_j.unlink()

    # 2. Đồng bộ Hero Landmarks GLB (chọn bản v2 / mtime cao nhất về đúng tên chuẩn <id>.glb)
    src_lm_root = drive_root / "02_ASSETS_3D" / "landmarks"
    dst_lm_root = REPO_DIR / "assets" / "landmarks"
    dst_lm_root.mkdir(parents=True, exist_ok=True)
    draco_jobs: List[Tuple[Path, str]] = []
    ready_lm_versions: Dict[str, int] = {}
    lm_candidates = select_best_drive_glbs(src_lm_root, valid_lm_ids, max_mb=24.0)
    for cid, cands in sorted(lm_candidates.items()):
        best = cands[0]
        dst = dst_lm_root / f"{cid}.glb"
        prev_rec = source_map["landmarks"].get(cid, {})
        need_update = (
            (not dst.exists())
            or prev_rec.get("source_name") != best["source_name"]
            or abs(float(prev_rec.get("mtime", 0.0)) - best["mtime"]) > 1.0
            or int(prev_rec.get("size", 0)) != best["size"]
        )
        if need_update:
            tmp_dst = dst.with_suffix(".glb.sync.tmp")
            shutil.copy2(best["path"], tmp_dst)
            tmp_dst.replace(dst)
            draco_jobs.append((dst, "landmark"))
            source_map["landmarks"][cid] = {
                "source_name": best["source_name"],
                "version": best["version"],
                "mtime": best["mtime"],
                "size": best["size"],
            }
            print(f"[SYNC_LM] {cid:36s} <- {best['source_name']} (v{best['version']}, {best['size']/1e6:.2f} MB)")
        ready_lm_versions[cid] = int(source_map["landmarks"].get(cid, {}).get("version", best["version"]))
    removed_lm_dups = cleanup_duplicate_asset_files(dst_lm_root, valid_lm_ids)

    # 3. Đồng bộ Microblocks GLB & chạy DEM-Conformal Rebasing trước khi nén Draco
    src_mb_root = drive_root / "02_ASSETS_3D" / "microblocks"
    dst_mb_root = REPO_DIR / "assets" / "microblocks"
    dst_mb_root.mkdir(parents=True, exist_ok=True)
    ready_mb_versions: Dict[str, int] = {}
    rebased_count = 0
    mb_candidates = select_best_drive_glbs(src_mb_root, valid_mb_ids, max_mb=24.0)
    for cid, cands in sorted(mb_candidates.items()):
        dst = dst_mb_root / f"{cid}.glb"
        best_top = cands[0]
        prev_rec = source_map["microblocks"].get(cid, {})
        need_update = (
            args.force_microblocks
            or (not dst.exists())
            or prev_rec.get("source_name") != best_top["source_name"]
            or abs(float(prev_rec.get("mtime", 0.0)) - best_top["mtime"]) > 1.0
            or int(prev_rec.get("size", 0)) != best_top["size"]
        )
        if need_update:
            picked = None
            for cand in cands:
                tmp_dst = dst.with_suffix(".glb.sync.tmp")
                try:
                    shutil.copy2(cand["path"], tmp_dst)
                    rb_info = rebase_microblock_glb_to_real_dem(tmp_dst, real_dem_fn)
                    tmp_dst.replace(dst)
                    rebased_count += 1
                    picked = cand
                    print(
                        f"[REBASE_MB] {cid:30s} <- {cand['source_name']} (v{cand['version']}) | "
                        f"kept={rb_info['kept']} | removed={rb_info['removed']} {rb_info.get('removed_names', [])} | accs={rb_info.get('accessors_rebased', 0)}"
                    )
                    draco_jobs.append((dst, "microblock"))
                    source_map["microblocks"][cid] = {
                        "source_name": cand["source_name"],
                        "version": cand["version"],
                        "mtime": cand["mtime"],
                        "size": cand["size"],
                    }
                    break
                except Exception as e:
                    if tmp_dst.exists():
                        tmp_dst.unlink()
                    print(f"[SKIP_BAD_MB] {cand['source_name']}: {e}")
            if picked is None:
                continue
        ready_mb_versions[cid] = int(source_map["microblocks"].get(cid, {}).get("version", best_top["version"]))
    removed_mb_dups = cleanup_duplicate_asset_files(dst_mb_root, valid_mb_ids)

    if draco_jobs:
        compress_draco_batch(draco_jobs)

    source_map["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
    source_map_tmp = source_map_path.with_suffix(".json.tmp")
    source_map_tmp.write_text(json.dumps(source_map, ensure_ascii=False, indent=2), encoding="utf-8")
    source_map_tmp.replace(source_map_path)

    # 4. Cập nhật world-index.json (gắn cache-buster ?v=<sync_tag>) & TASK_BOARD.json
    sync_tag = datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
    for lm in wi.get("landmarks", []):
        lid = lm["id"]
        if lid in ready_lm_versions or (dst_lm_root / f"{lid}.glb").exists():
            lm["status"] = "ready"
            lm["glb_ready"] = True
            lm["glb_url"] = f"./assets/landmarks/{lid}.glb?v={sync_tag}"
            lm["asset_version"] = ready_lm_versions.get(lid, int(lm.get("asset_version", 1)))
            lm["foundation_skirt_m"] = compute_landmark_skirt_m(lm, real_dem_fn)
    for mb in wi.get("microblocks", []):
        bid = mb["block_id"]
        if bid in ready_mb_versions or (dst_mb_root / f"{bid}.glb").exists():
            mb["status"] = "ready"
            mb["glb_ready"] = True
            mb["glb_url"] = f"./assets/microblocks/{bid}.glb?v={sync_tag}"
            mb["asset_version"] = ready_mb_versions.get(bid, int(mb.get("asset_version", 1)))
    wi["stats"]["landmarks_ready"] = sum(1 for x in wi.get("landmarks", []) if x.get("glb_ready"))
    wi["stats"]["microblocks_ready"] = sum(1 for x in wi.get("microblocks", []) if x.get("glb_ready"))
    wi["generated_at_utc"] = datetime.now(timezone.utc).isoformat()
    wi_path.write_text(json.dumps(wi, ensure_ascii=False, indent=2), encoding="utf-8")

    # Đồng bộ trạng thái task từ Drive results/ lên cả Local và Drive
    sync_task_board_state(drive_root)

    print(
        f"SYNC_OK: specs={synced_specs}, synced_glbs={len(draco_jobs)}, rebased_mbs={rebased_count}, "
        f"removed_dups=({removed_lm_dups},{removed_mb_dups}), "
        f"landmarks_ready={wi['stats']['landmarks_ready']}, microblocks_ready={wi['stats']['microblocks_ready']}"
    )

    if args.push:
        subprocess.run(["git", "-C", str(REPO_DIR), "add", "-A"], check=True)
        st = subprocess.run(["git", "-C", str(REPO_DIR), "status", "--porcelain"], capture_output=True, text=True)
        if st.stdout.strip():
            subprocess.run(["git", "-C", str(REPO_DIR), "commit", "-m", "Sync 1:1 assets & research from Google Drive workers"], check=True)
            subprocess.run(["git", "-C", str(REPO_DIR), "push", "origin", "main"], check=True)
            print("PUSH_OK")
        else:
            print("NO_CHANGES_TO_PUSH")


if __name__ == "__main__":
    main()
