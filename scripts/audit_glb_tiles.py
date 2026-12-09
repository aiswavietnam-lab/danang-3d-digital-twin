# -*- coding: utf-8 -*-
"""
Kiểm định nhị phân toàn bộ 24 ô GLB Đà Nẵng sau khi xuất & nén Draco:
- Xác nhận đủ 24 ô địa hình + DANANG_SEA_SURFACE.glb.
- Xác nhận mọi file < 25 MB (chuẩn repo GitHub mượt mà, an toàn tuyệt đối dưới 100 MB).
- Đọc trực tiếp mesh TERRAIN_* trong GLB để kiểm chứng 38 đường biên ghép nối <= 0.001 m (0.000 m),
  đồng thời kiểm tra 0 NaN/Inf.
"""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

REPO_DIR = Path(r"D:\MAA\DANANG_TERRAIN_3D\danang-3d-digital-twin")
TILES_DIR = REPO_DIR / "assets" / "tiles"
AUDIT_OUT = REPO_DIR / "state" / "GLB_EXPORT_AUDIT.json"

GX_RANGE = (-3, -2, -1, 0, 1, 2)
GY_RANGE = (-2, -1, 0, 1)


def tile_id_web(gx: int, gy: int) -> str:
    sx = f"E{gx:02d}" if gx >= 0 else f"W{abs(gx):02d}"
    sy = f"N{gy:02d}" if gy >= 0 else f"S{abs(gy):02d}"
    return f"T_{sx}_{sy}"


def parse_glb(path: Path) -> Tuple[Dict[str, Any], bytes]:
    raw = path.read_bytes()
    if len(raw) < 28 or raw[:4] != b"glTF":
        raise RuntimeError(f"Header GLB không hợp lệ: {path}")
    jlen, jtype = struct.unpack_from("<II", raw, 12)
    if jtype != 0x4E4F534A:
        raise RuntimeError(f"Thiếu JSON chunk: {path}")
    gltf = json.loads(raw[20 : 20 + jlen].decode("utf-8"))
    blen, btype = struct.unpack_from("<II", raw, 20 + jlen)
    if btype != 0x004E4942:
        raise RuntimeError(f"Thiếu BIN chunk: {path}")
    b_start = 20 + jlen + 8
    return gltf, raw[b_start : b_start + blen]


def read_vec3_f32(gltf: Dict[str, Any], bin_data: bytes, acc_idx: int) -> np.ndarray:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 12)
    cnt = acc["count"]
    if stride == 12:
        arr = np.frombuffer(bin_data, dtype=np.float32, count=cnt * 3, offset=off).reshape(cnt, 3)
        return arr.copy()
    out = np.empty((cnt, 3), dtype=np.float32)
    for i in range(cnt):
        out[i] = struct.unpack_from("<fff", bin_data, off + i * stride)
    return out


def main() -> None:
    glb_files = sorted(TILES_DIR.glob("*.glb"))
    file_reports: List[Dict[str, Any]] = []
    terrain_grids: Dict[str, np.ndarray] = {}
    oversize_files: List[str] = []
    nan_inf_files: List[str] = []

    for gp in glb_files:
        sz_mb = round(gp.stat().st_size / 1e6, 3)
        if sz_mb >= 25.0:
            oversize_files.append(f"{gp.name} ({sz_mb} MB)")

        gltf, bin_data = parse_glb(gp)
        has_draco = "KHR_draco_mesh_compression" in (gltf.get("extensionsUsed") or [])
        meshes = gltf.get("meshes", [])
        terrain_found = False

        for m in meshes:
            mname = str(m.get("name") or "")
            is_terr = "TERRAIN" in mname.upper()
            for pr in m.get("primitives", []):
                ext = pr.get("extensions") or {}
                if "KHR_draco_mesh_compression" in ext:
                    if is_terr:
                        raise RuntimeError(f"Cảnh báo: {gp.name} có TERRAIN bị nén Draco!")
                    continue
                pos_idx = (pr.get("attributes") or {}).get("POSITION")
                if pos_idx is not None and "bufferView" in gltf["accessors"][pos_idx]:
                    pts = read_vec3_f32(gltf, bin_data, pos_idx)
                    if not np.isfinite(pts).all():
                        nan_inf_files.append(gp.name)
                    if is_terr and len(pts) == 161 * 161:
                        terrain_found = True
                        # Tái tạo lưới (161, 161) theo (X_gltf, Z_gltf) chuẩn xác không phụ thuộc thứ tự đỉnh
                        xmin = float(pts[:, 0].min())
                        zmin = float(pts[:, 2].min())
                        ix = np.clip(np.rint((pts[:, 0] - xmin) / 62.5).astype(np.int32), 0, 160)
                        iz = np.clip(np.rint((pts[:, 2] - zmin) / 62.5).astype(np.int32), 0, 160)
                        grid_y = np.zeros((161, 161), dtype=np.float32)
                        grid_y[iz, ix] = pts[:, 1]
                        tid = gp.stem
                        terrain_grids[tid] = grid_y

        file_reports.append({
            "file": gp.name,
            "size_mb": sz_mb,
            "has_draco": has_draco,
            "terrain_raw_161x161": terrain_found,
            "meshes": len(meshes),
            "images": len(gltf.get("images", [])),
        })

    # Kiểm tra 38 đường biên ghép nối trên 24 lưới TERRAIN 161x161
    seam_errors_m: List[Dict[str, Any]] = []
    max_seam_m = 0.0
    for gy in GY_RANGE:
        for i in range(len(GX_RANGE) - 1):
            ta = tile_id_web(GX_RANGE[i], gy)
            tb = tile_id_web(GX_RANGE[i + 1], gy)
            if ta in terrain_grids and tb in terrain_grids:
                diff = float(np.max(np.abs(terrain_grids[ta][:, -1] - terrain_grids[tb][:, 0])))
                max_seam_m = max(max_seam_m, diff)
                seam_errors_m.append({"pair": f"{ta}<->{tb} (E-W)", "max_diff_m": round(diff, 6)})

    for gx in GX_RANGE:
        for j in range(len(GY_RANGE) - 1):
            # gy tăng về hướng Bắc (+Y_bl => -Z_gltf), nên ô Bắc là gy[j+1] nằm ở z_min (hàng 0 là biên Bắc của gy[j], hàng -1 là biên Nam của gy[j+1])
            t_south = tile_id_web(gx, GY_RANGE[j])
            t_north = tile_id_web(gx, GY_RANGE[j + 1])
            if t_south in terrain_grids and t_north in terrain_grids:
                diff = float(np.max(np.abs(terrain_grids[t_north][-1, :] - terrain_grids[t_south][0, :])))
                max_seam_m = max(max_seam_m, diff)
                seam_errors_m.append({"pair": f"{t_north}<->{t_south} (N-S)", "max_diff_m": round(diff, 6)})

    expected_tiles = {tile_id_web(gx, gy) for gx in GX_RANGE for gy in GY_RANGE}
    missing_terrains = sorted(expected_tiles - set(terrain_grids.keys()))
    has_sea = (TILES_DIR / "DANANG_SEA_SURFACE.glb").exists()

    passed = (
        len(missing_terrains) == 0
        and has_sea
        and len(oversize_files) == 0
        and len(nan_inf_files) == 0
        and len(seam_errors_m) == 38
        and max_seam_m <= 0.001
    )

    report = {
        "passed": passed,
        "total_glb_files": len(file_reports),
        "terrain_tiles_verified": len(terrain_grids),
        "missing_terrains": missing_terrains,
        "has_sea_surface": has_sea,
        "oversize_files_ge_25mb": oversize_files,
        "nan_inf_files": nan_inf_files,
        "checked_seam_pairs": len(seam_errors_m),
        "max_seam_error_m": round(max_seam_m, 6),
        "total_size_mb": round(sum(r["size_mb"] for r in file_reports), 2),
        "files": file_reports,
    }
    AUDIT_OUT.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "files"}, ensure_ascii=False, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
