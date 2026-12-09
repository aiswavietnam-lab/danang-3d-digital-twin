# -*- coding: utf-8 -*-
"""
Sinh bộ hợp đồng tọa độ 1:1, danh mục 16 địa danh biểu tượng, đặc tả 8 tiểu khu LOD3,
bảng 28 công việc cho Gemini Web (TASK_BOARD.json) và api/world-index.json cho Đà Nẵng.
"""

from __future__ import annotations

import json
import math
import struct
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

REPO_DIR = Path(r"D:\MAA\DANANG_TERRAIN_3D\danang-3d-digital-twin")
TILES_DIR = REPO_DIR / "assets" / "tiles"
GIS_META_PATH = REPO_DIR / "assets" / "gis" / "danang_tiles_meta.json"

LAT0 = 16.1050
LON0 = 108.1500
R_EARTH = 6378137.0
COS_LAT0 = max(0.15, math.cos(math.radians(LAT0)))
MX0 = R_EARTH * math.radians(LON0)
MY0 = R_EARTH * math.log(math.tan(math.pi / 4.0 + math.radians(LAT0) / 2.0))


def latlon_to_gltf(lat: float, lon: float) -> Tuple[float, float]:
    mx = R_EARTH * math.radians(lon)
    my = R_EARTH * math.log(math.tan(math.pi / 4.0 + math.radians(lat) / 2.0))
    x_bl = (mx - MX0) * COS_LAT0
    y_bl = (my - MY0) * COS_LAT0
    return round(x_bl, 2), round(-y_bl, 2)


def load_terrain_grids() -> Dict[str, Tuple[np.ndarray, float, float]]:
    grids: Dict[str, Tuple[np.ndarray, float, float]] = {}
    for gp in sorted(TILES_DIR.glob("T_*.glb")):
        if "_buildings" in gp.stem:
            continue
        raw = gp.read_bytes()
        jlen, _ = struct.unpack_from("<II", raw, 12)
        gltf = json.loads(raw[20 : 20 + jlen].decode("utf-8"))
        b_start = 20 + jlen + 8
        blen, _ = struct.unpack_from("<II", raw, 20 + jlen)
        bin_data = raw[b_start : b_start + blen]
        for m in gltf.get("meshes", []):
            if "TERRAIN" not in str(m.get("name") or "").upper():
                continue
            pos_idx = m["primitives"][0]["attributes"]["POSITION"]
            acc = gltf["accessors"][pos_idx]
            bv = gltf["bufferViews"][acc["bufferView"]]
            off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
            pts = np.frombuffer(bin_data, dtype=np.float32, count=acc["count"] * 3, offset=off).reshape(-1, 3)
            xmin = float(pts[:, 0].min())
            zmin = float(pts[:, 2].min())
            ix = np.clip(np.rint((pts[:, 0] - xmin) / 62.5).astype(np.int32), 0, 160)
            iz = np.clip(np.rint((pts[:, 2] - zmin) / 62.5).astype(np.int32), 0, 160)
            grid_y = np.zeros((161, 161), dtype=np.float32)
            grid_y[iz, ix] = pts[:, 1]
            grids[gp.stem] = (grid_y, xmin, zmin)
            break
    return grids


def sample_ground_y(grids: Dict[str, Tuple[np.ndarray, float, float]], x: float, z: float) -> Tuple[float, Optional[str]]:
    for tid, (gy, xmin, zmin) in grids.items():
        if xmin <= x <= xmin + 10000.0 and zmin <= z <= zmin + 10000.0:
            u = min(159.999, max(0.0, (x - xmin) / 62.5))
            v = min(159.999, max(0.0, (z - zmin) / 62.5))
            x0, z0 = int(u), int(v)
            fx, fz = u - x0, v - z0
            y = (
                gy[z0, x0] * (1 - fx) * (1 - fz)
                + gy[z0, x0 + 1] * fx * (1 - fz)
                + gy[z0 + 1, x0] * (1 - fx) * fz
                + gy[z0 + 1, x0 + 1] * fx * fz
            )
            return round(float(y), 2), tid
    return 0.0, None


def main() -> None:
    now_utc = datetime.now(timezone.utc).isoformat()
    tiles_meta = json.loads(GIS_META_PATH.read_text(encoding="utf-8"))["tiles"]
    grids = load_terrain_grids()

    # 1. GRID_CONTRACT.json
    grid_contract = {
        "contract_version": "1.0.0",
        "project_name": "DANANG_3D_DIGITAL_TWIN",
        "updated_at_utc": now_utc,
        "coordinate_reference_system": {
            "origin_name": "Tâm Vịnh Đà Nẵng Master Anchor (16.1050°N, 108.1500°E)",
            "origin_wgs84": {"lat": LAT0, "lon": LON0},
            "projection": "Local Web-Mercator Ground-Scale (R_EARTH=6378137.0, cos_lat0=cos(16.105°)=0.96075449)",
            "axes_right_handed_gltf": {
                "+X": "Hướng Đông (E_local_m = (mx - mx0) * cos_lat0)",
                "+Y": "Cao độ mét so với mực nước biển (Terrarium DEM Z13, sea=-0.30m, water_plane=+0.05m)",
                "+Z": "Hướng Nam (Z_gltf = -(my - my0) * cos_lat0, -Z là hướng Bắc)",
            },
            "pure_python_transform_formula": {
                "R_EARTH": R_EARTH,
                "MX0": MX0,
                "MY0": MY0,
                "COS_LAT0": COS_LAT0,
                "latlon_to_gltf": "mx=R*rad(lon); my=R*ln(tan(pi/4+rad(lat)/2)); x=(mx-MX0)*COS_LAT0; z=-(my-MY0)*COS_LAT0",
            },
        },
        "grid_spec": {
            "cols": 6,
            "rows": 4,
            "total_tiles": len(tiles_meta),
            "tile_size_m": 10000.0,
            "total_extent_km": [60.0, 40.0],
            "terrain_mesh_res_web": 161,
            "terrain_step_web_m": 62.5,
            "terrain_mesh_res_blend": 321,
            "terrain_step_blend_m": 31.25,
            "seam_tolerance_m": 0.0,
        },
        "tiles": tiles_meta,
    }
    (REPO_DIR / "state" / "contracts" / "GRID_CONTRACT.json").write_text(
        json.dumps(grid_contract, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 2. LANDMARKS_MASTER_REGISTRY.json (16 công trình / địa danh trọng điểm 1:1)
    landmark_defs = [
        ("cau_rong", "Cầu Rồng (Sông Hàn)", "bridges", 16.0610, 108.2275, 38.0, [666.0, 37.5], 340.0, 1, "DATA_01_BRIDGES_WATERFRONT", "Cầu vòm thép hình rồng vàng 666m, 5 nhịp, 6 làn xe, đầu rồng phun lửa/nước hướng Đông."),
        ("cau_tran_thi_ly", "Cầu Trần Thị Lý", "bridges", 16.0503, 108.2286, 145.0, [731.0, 35.5], 370.0, 1, "DATA_01_BRIDGES_WATERFRONT", "Tháp bê tông nghiêng 12 độ cao 145m hình cánh buồm, hệ dây văng 3 mặt phẳng, dầm hộp dự ứng lực."),
        ("cau_song_han", "Cầu Sông Hàn (Cầu Quay)", "bridges", 16.0721, 108.2266, 42.0, [487.7, 12.9], 260.0, 1, "DATA_01_BRIDGES_WATERFRONT", "Cầu dây văng quay giữa sông Hàn, trụ tháp chữ A vươn cao 2 bên nhịp quay trung tâm."),
        ("cau_thuan_phuoc", "Cầu Thuận Phước (Vịnh Đà Nẵng)", "bridges", 16.0947, 108.2208, 80.0, [1856.0, 18.0], 450.0, 2, "DATA_01_BRIDGES_WATERFRONT", "Cầu treo dây võng dài 1.856m bắc qua cửa biển Sông Hàn, 2 trụ tháp đôi 80m, tĩnh không 27m."),
        ("cau_vang_bana", "Cầu Vàng (Bà Nà Hills)", "bana_sontra_haivan", 15.9951, 107.9964, 32.0, [150.0, 12.8], 95.0, 1, "DATA_02_BANA_SONTRA_HAIVAN", "Cầu đi bộ uốn cong dài 150m màu vàng đồng trên sườn núi Bà Nà, nâng đỡ bởi đôi bàn tay đá rêu phong khổng lồ."),
        ("lang_phap_bana", "Quần thể Làng Pháp & Đỉnh Bà Nà", "bana_sontra_haivan", 15.9979, 107.9882, 58.0, [260.0, 210.0], 180.0, 1, "DATA_02_BANA_SONTRA_HAIVAN", "Quảng trường Du Dôme, Nhà thờ Saint Denis mái nhọn kiểu Gothic, cụm lâu đài cổ Châu Âu và Lâu đài Mặt Trăng."),
        ("chua_linh_ung_son_tra", "Chùa Linh Ứng Bãi Bụt & Tượng Quan Âm 67m", "bana_sontra_haivan", 16.1003, 108.2775, 67.0, [140.0, 110.0], 110.0, 1, "DATA_02_BANA_SONTRA_HAIVAN", "Tượng Phật Quan Thế Âm cao 67m đứng trên đài sen trắng hướng biển Đông + chính điện mái đao cong Sơn Trà."),
        ("hai_van_quan", "Di tích Hải Vân Quan (Đỉnh Đèo Hải Vân)", "bana_sontra_haivan", 16.1886, 108.1310, 14.0, [95.0, 75.0], 80.0, 1, "DATA_02_BANA_SONTRA_HAIVAN", "Cụm cửa ải đá cổ thời Nguyễn nằm trên yên ngựa Đèo Hải Vân cao ~476m, cổng vòm gạch đá rêu phong, tường thành hai cấp."),
        ("trung_tam_hanh_chinh_danang", "Trung tâm Hành chính TP. Đà Nẵng (Trái Bắp)", "cbd_skyscrapers", 16.0772, 108.2225, 166.8, [72.0, 72.0], 55.0, 1, "DATA_03_CBD_TOWERS_COAST", "Tháp hình búp ngô elip xoắn 34 tầng + 2 hầm cao 166.8m, khối đế 4 tầng và vỏ kính lam nhôm đặc trưng."),
        ("wyndham_soleil_my_khe", "Tổ hợp Wyndham Soleil Ánh Dương (Mỹ Khê)", "cbd_skyscrapers", 16.0686, 108.2458, 196.0, [135.0, 88.0], 85.0, 1, "DATA_03_CBD_TOWERS_COAST", "Cụm 4 tòa tháp mặt biển 50–57 tầng (cao nhất ~196m) lấy cảm hứng rạn san hô sóng lượn ban công trắng."),
        ("novotel_han_river", "Novotel Danang Premier Han River", "cbd_skyscrapers", 16.0793, 108.2233, 155.4, [62.0, 48.0], 48.0, 2, "DATA_03_CBD_TOWERS_COAST", "Tháp khách sạn 37 tầng cao 155.4m bên bờ Tây sông Hàn, vách kính xanh bạc và tầng đế giật cấp."),
        ("sun_wheel_asia_park", "Vòng quay Mặt Trời Sun Wheel (115m)", "heritage_infra", 16.0402, 108.2279, 115.0, [110.0, 60.0], 75.0, 2, "DATA_03_CBD_TOWERS_COAST", "Vòng quay khổng lồ cao 115m đường kính ~100m với 64 cabin và hệ đèn LED rực rỡ ban đêm, cạnh Tháp Đồng Hồ."),
        ("ngu_hanh_son_thuy_son", "Danh thắng Ngũ Hành Sơn (Thủy Sơn & Tháp Xá Lợi)", "heritage_infra", 16.0028, 108.2633, 45.0, [180.0, 150.0], 120.0, 2, "DATA_04_HERITAGE_AVIATION_PORT", "Ngọn Thủy Sơn đá vôi + Bảo tháp Xá Lợi 7 tầng 28m, Chùa Linh Ứng Non Nước, Vọng Hải Đài."),
        ("san_bay_quoc_te_danang", "Cảng HKQT Đà Nẵng (Nhà ga T1/T2 & Tháp ATC)", "heritage_infra", 16.0545, 108.2028, 42.0, [320.0, 180.0], 210.0, 2, "DATA_04_HERITAGE_AVIATION_PORT", "Nhà ga T1, Nhà ga Quốc tế T2 mái cánh chim lượn và Đài kiểm soát không lưu đặc trưng giữa sân đỗ."),
        ("bao_tang_cham_nha_tho_con_ga", "Bảo tàng Chăm & Nhà thờ Con Gà", "heritage_infra", 16.0636, 108.2229, 70.0, [140.0, 120.0], 80.0, 2, "DATA_04_HERITAGE_AVIATION_PORT", "Cụm kiến trúc Pháp – Chăm dọc trục 2/9 – Trần Phú: Nhà thờ Chính tòa tháp chuông hồng 70m và Bảo tàng Chăm vàng cổ điển."),
        ("cang_tien_sa_hai_dang_son_tra", "Cảng Tiên Sa, Hải đăng & Đỉnh Bàn Cờ", "heritage_infra", 16.1215, 108.2500, 28.0, [260.0, 140.0], 140.0, 2, "DATA_04_HERITAGE_AVIATION_PORT", "Cầu cảng nước sâu Tiên Sa hướng vịnh Đà Nẵng kèm cần trục giàn, kết nối cung đường lên Đỉnh Bàn Cờ & Hải đăng Sơn Trà."),
    ]

    landmarks: List[Dict[str, Any]] = []
    for lm_id, name, cat, lat, lon, h_m, span, cut_r, prio, dep_research, arch_note in landmark_defs:
        xg, zg = latlon_to_gltf(lat, lon)
        gy, tid = sample_ground_y(grids, xg, zg)
        # Cầu bắc qua sông dùng tối thiểu cao độ 0.05 (mặt nước) nếu DEM dưới sông là -0.30
        if cat == "bridges" and lm_id != "cau_vang_bana":
            gy_anchor = max(0.05, gy)
        else:
            gy_anchor = gy
        landmarks.append({
            "id": lm_id,
            "name": name,
            "category": cat,
            "tile_id": tid,
            "lat": lat,
            "lon": lon,
            "x": xg,
            "ground_y": gy_anchor,
            "z": zg,
            "height_m": h_m,
            "span_m": span,
            "cutout_radius_m": cut_r,
            "priority": prio,
            "depends_on_research": dep_research,
            "arch_spec_summary": arch_note,
            "glb_rel": f"landmarks/{lm_id}.glb",
            "target_drive_subfolder": f"02_ASSETS_3D/landmarks/{cat}",
            "spec_rel": f"01_DATA_REFS/research_1to1/{lm_id}_spec_1to1.json",
            "status": "pending_1to1",
        })

    (REPO_DIR / "state" / "contracts" / "LANDMARKS_MASTER_REGISTRY.json").write_text(
        json.dumps({"schema_version": "1.0.0", "total_landmarks": len(landmarks), "landmarks": landmarks}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 3. Microblocks LOD3 (8 tiểu khu 1000 x 1000m)
    mb_defs = [
        ("MB_DN_BACH_DANG", "Trục Bạch Đằng – Trần Phú – Cầu Rồng (Hải Châu)", 16.0660, 108.2230, "Cốt lõi phố trung tâm bờ Tây Sông Hàn, Chợ Hàn, Bảo tàng Chăm, đầu Cầu Rồng."),
        ("MB_DN_HAI_CHAU_CBD", "Cụm TTHC Trái Bắp – Novotel – Đầu Cầu Sông Hàn", 16.0770, 108.2228, "Quần thể công trình cao tầng, trụ sở UBND và quảng trường bờ Tây sông Hàn."),
        ("MB_DN_MY_KHE", "Bờ biển Mỹ Khê – Phạm Văn Đồng – Võ Nguyên Giáp", 16.0675, 108.2455, "Mặt tiền khách sạn biển, quảng trường Công viên Biển Đông, dải cát trắng Mỹ Khê."),
        ("MB_DN_SON_TRA_CHUA", "Bán đảo Sơn Trà – Bãi Bụt – Chùa Linh Ứng", 16.1003, 108.2775, "Sườn núi ven biển Sơn Trà, cung đường Hoàng Sa uốn lượn và quần thể Chùa Linh Ứng."),
        ("MB_DN_BANA_PEAK", "Đỉnh Bà Nà – Làng Pháp – Cầu Vàng (1.400+ m)", 15.9962, 107.9920, "Tuyến cáp treo lên đỉnh Núi Chúa, cụm Làng Pháp, hầm rượu Debay và Vườn Thiên Thai."),
        ("MB_DN_HAI_VAN_PASS", "Đỉnh Đèo Hải Vân – Hải Vân Quan & Cầu Vòm Đồn Cả", 16.1880, 108.1310, "Cung đèo khúc khuỷu Bắc-Nam, cửa ải Hải Vân Quan và tuyến đường sắt xuyên đèo."),
        ("MB_DN_NGU_HANH_SON", "Quần thể Ngũ Hành Sơn – Làng Đá Non Nước", 16.0028, 108.2633, "Cụm núi đá cẩm thạch Thủy Sơn, Mộc Sơn, Hỏa Sơn, chùa chiền và phố đá mỹ nghệ."),
        ("MB_DN_NGUYEN_TAT_THANH", "Vịnh Đà Nẵng – Trục Nguyễn Tất Thành – Cầu Thuận Phước", 16.0860, 108.2020, "Khu đô thị vịnh biển Xuân Hà – Thuận Phước và cửa sông Hàn ra vịnh."),
    ]
    microblocks: List[Dict[str, Any]] = []
    for mb_id, title, lat, lon, desc in mb_defs:
        xg, zg = latlon_to_gltf(lat, lon)
        gy, tid = sample_ground_y(grids, xg, zg)
        microblocks.append({
            "block_id": mb_id,
            "title": title,
            "parent_tile_id": tid,
            "lat": lat,
            "lon": lon,
            "center_x": xg,
            "center_z": zg,
            "ground_y": gy,
            "bounds": {
                "x_min": round(xg - 500.0, 2),
                "x_max": round(xg + 500.0, 2),
                "z_min": round(zg - 500.0, 2),
                "z_max": round(zg + 500.0, 2),
            },
            "description": desc,
            "glb_url": f"./assets/microblocks/{mb_id}.glb",
            "status": "pending",
        })

    # 4. LOD3_PBR_HERO_CONTRACT.json
    lod3_contract = {
        "schema_version": "1.0.0",
        "project": "DANANG_3D_DIGITAL_TWIN",
        "lanes": {
            "DATA_RESEARCH_1TO1": {
                "output_format": "JSON đặc tả kiến trúc thực tế 1:1 cho từng địa danh/khu vực",
                "required_fields": ["landmark_id", "official_name", "dimensions_real_m", "stories_or_spans", "materials_palette", "night_lighting_spec", "world_anchor_gltf", "wgs84", "reference_sources", "mesh_blueprint_parts"],
                "drive_output_dir": "01_DATA_REFS/research_1to1",
            },
            "LANDMARK_3D_HERO": {
                "triangle_budget": [20000, 95000],
                "max_draw_calls": 24,
                "max_glb_mb": 15.0,
                "min_uv_coverage_pct": 80.0,
                "required_pbr_maps": ["baseColorTexture", "normalTexture", "metallicRoughnessTexture", "emissiveTexture (optional/recommended for night bridges & towers)"],
                "origin_rule": "Local Origin (0,0,0), Y-up glTF 2.0, chân móng min_y trong [-1.0, 0.0]m, khớp đúng span_m ngoài thực địa.",
                "zero_nan_inf": True,
            },
            "TILE_LOD3_MICROBLOCK": {
                "size_m": [1000.0, 1000.0],
                "terrain_rule": "Giữ tên mesh chứa TERRAIN, khớp biên 0.000m với tile cha trong danang-3d-digital-twin.",
                "triangle_budget": [15000, 180000],
                "max_draw_calls": 18,
                "max_glb_mb": 18.0,
                "required_pbr_maps": ["baseColorTexture", "normalTexture"],
                "drive_output_dir": "02_ASSETS_3D/microblocks",
            },
        },
        "priority_hero_landmarks_16": landmarks,
        "lod3_microblocks_8": microblocks,
    }
    (REPO_DIR / "state" / "contracts" / "LOD3_PBR_HERO_CONTRACT.json").write_text(
        json.dumps(lod3_contract, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 5. TASK_BOARD.json (28 tasks không chồng lấn)
    tasks: List[Dict[str, Any]] = []

    research_groups = [
        ("DATA_01_BRIDGES_WATERFRONT", "Thu thập hồ sơ 1:1 hệ thống 4 Cầu Sông Hàn (Rồng, Trần Thị Lý, Sông Hàn, Thuận Phước)", ["cau_rong", "cau_tran_thi_ly", "cau_song_han", "cau_thuan_phuoc"]),
        ("DATA_02_BANA_SONTRA_HAIVAN", "Thu thập dữ liệu thực địa 1:1 Bà Nà Hills (Cầu Vàng, Làng Pháp), Chùa Linh Ứng & Hải Vân Quan", ["cau_vang_bana", "lang_phap_bana", "chua_linh_ung_son_tra", "hai_van_quan"]),
        ("DATA_03_CBD_TOWERS_COAST", "Thu thập kích thước & mặt đứng 1:1 TTHC Trái Bắp, Wyndham Soleil, Novotel & Sun Wheel", ["trung_tam_hanh_chinh_danang", "wyndham_soleil_my_khe", "novotel_han_river", "sun_wheel_asia_park"]),
        ("DATA_04_HERITAGE_AVIATION_PORT", "Thu thập thông số 1:1 Ngũ Hành Sơn, Sân bay Đà Nẵng, Bảo tàng Chăm – Nhà thờ Con Gà & Cảng Tiên Sa", ["ngu_hanh_son_thuy_son", "san_bay_quoc_te_danang", "bao_tang_cham_nha_tho_con_ga", "cang_tien_sa_hai_dang_son_tra"]),
    ]
    for tid, title, ids in research_groups:
        tasks.append({
            "task_id": tid,
            "phase": "PHASE_1_1TO1_REFINEMENT",
            "lane": "DATA_RESEARCH_1TO1",
            "title": title,
            "status": "pending",
            "priority": 1,
            "depends_on": [],
            "target_ids": ids,
            "allowed_write_paths": ["01_DATA_REFS/research_1to1", "01_DATA_REFS/references"],
            "deliverables": [f"01_DATA_REFS/research_1to1/{x}_spec_1to1.json" for x in ids],
            "brief": f"Tìm kiếm Web/tài liệu thực tế để tổng hợp thông số 1:1 (kích thước mét, số tầng/nhịp, vật liệu, phối màu, đèn đêm, ảnh tham khảo) cho {', '.join(ids)} và ghi thành file JSON chuẩn trong 01_DATA_REFS/research_1to1.",
            "approved_stop": False,
            "orchestrator_note": "",
            "version": 0,
        })

    for lm in landmarks:
        tasks.append({
            "task_id": f"HERO_1TO1_{lm['id'].upper()}",
            "phase": "PHASE_1_1TO1_REFINEMENT",
            "lane": "LANDMARK_3D_HERO",
            "title": f"Dựng mô hình PBR 1:1: {lm['name']}",
            "status": "pending",
            "priority": lm["priority"],
            "depends_on": [lm["depends_on_research"]],
            "target_id": lm["id"],
            "tile_id": lm["tile_id"],
            "world_anchor": {"x": lm["x"], "ground_y": lm["ground_y"], "z": lm["z"]},
            "allowed_write_paths": [lm["target_drive_subfolder"], "04_QA_BUILDS/contact_sheets"],
            "deliverables": [f"{lm['target_drive_subfolder']}/{lm['id']}.glb", f"{lm['target_drive_subfolder']}/{lm['id']}_manifest.json"],
            "brief": f"Dựa trên spec 1:1 và ảnh vệ tinh ô {lm['tile_id']}, dựng mô hình 3D glTF PBR chi tiết {lm['name']} ({lm['arch_spec_summary']}) đạt 20k–95k tris, <=24 draw calls, <=15MB, nhúng Albedo/Normal/Roughness/Emissive.",
            "approved_stop": False,
            "orchestrator_note": "",
            "version": 0,
        })

    for mb in microblocks:
        tasks.append({
            "task_id": f"MICRO_1TO1_{mb['block_id']}",
            "phase": "PHASE_1_1TO1_REFINEMENT",
            "lane": "TILE_LOD3_MICROBLOCK",
            "title": f"Tinh chỉnh 1:1 tiểu khu {mb['title']}",
            "status": "pending",
            "priority": 2,
            "depends_on": [],
            "block_id": mb["block_id"],
            "parent_tile_id": mb["parent_tile_id"],
            "bounds": mb["bounds"],
            "allowed_write_paths": ["02_ASSETS_3D/microblocks", "04_QA_BUILDS/contact_sheets"],
            "deliverables": [f"02_ASSETS_3D/microblocks/{mb['block_id']}.glb", f"02_ASSETS_3D/microblocks/{mb['block_id']}_qa.json"],
            "brief": f"Đọc dữ liệu GIS ô cha {mb['parent_tile_id']} và ảnh vệ tinh thực địa để nâng cấp tiểu khu 1×1km {mb['title']} ({mb['description']}) lên chi tiết nhà phố/công trình/cảnh quan 1:1 khớp biên địa hình.",
            "approved_stop": False,
            "orchestrator_note": "",
            "version": 0,
        })

    task_board = {
        "schema_version": "1.0.0",
        "project_name": "DANANG_3D_DIGITAL_TWIN",
        "updated_at_utc": now_utc,
        "total_tasks": len(tasks),
        "tasks": tasks,
    }
    (REPO_DIR / "state" / "TASK_BOARD.json").write_text(
        json.dumps(task_board, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 6. Camera presets cho 8 điểm nổi bật Đà Nẵng
    cam_defs = [
        ("overview", "Toàn cảnh Đà Nẵng", 16.068, 108.210, 26000, 0.58, -0.45),
        ("cau_rong", "Cầu Rồng & Sông Hàn", 16.063, 108.227, 2200, 0.48, -0.55),
        ("my_khe", "Biển Mỹ Khê – Soleil", 16.066, 108.246, 2400, 0.45, -1.15),
        ("son_tra", "Bán đảo Sơn Trà – Chùa Linh Ứng", 16.105, 108.268, 6500, 0.50, -0.75),
        ("ba_na", "Bà Nà Hills – Cầu Vàng", 15.996, 107.992, 5200, 0.46, 0.65),
        ("hai_van", "Đèo Hải Vân", 16.188, 108.131, 6200, 0.48, -0.35),
        ("ngu_hanh_son", "Ngũ Hành Sơn", 16.003, 108.263, 3800, 0.50, -0.60),
        ("san_bay", "Sân bay & Vịnh Đà Nẵng", 16.062, 108.202, 4600, 0.52, 0.25),
    ]
    camera_presets = []
    for pid, label, lat, lon, dist, pitch, yaw in cam_defs:
        xg, zg = latlon_to_gltf(lat, lon)
        gy, _ = sample_ground_y(grids, xg, zg)
        camera_presets.append({
            "id": pid,
            "label": label,
            "x": xg,
            "y": max(5.0, gy),
            "z": zg,
            "dist": dist,
            "pitch": pitch,
            "yaw": yaw,
            "lat": lat,
            "lon": lon,
        })

    # 7. api/world-index.json
    total_trees = sum(t.get("trees_count", 0) for t in tiles_meta)
    sea_bytes = (TILES_DIR / "DANANG_SEA_SURFACE.glb").stat().st_size if (TILES_DIR / "DANANG_SEA_SURFACE.glb").exists() else 0
    world_index = {
        "project": "DANANG_3D_DIGITAL_TWIN",
        "title": "TP. Đà Nẵng 3D · Bản Sao Số Địa Hình & Đô Thị 2.400 km²",
        "viewer_engine_version": "1.0.0-danang-blendmax",
        "generated_at_utc": now_utc,
        "origin": grid_contract["coordinate_reference_system"],
        "grid_bounds": {
            "gx_min": -3,
            "gx_max": 2,
            "gy_min": -2,
            "gy_max": 1,
            "world_x_min": -35000.0,
            "world_x_max": 25000.0,
            "world_z_min": -15000.0,
            "world_z_max": 25000.0,
        },
        "sea_surface_url": "./assets/tiles/DANANG_SEA_SURFACE.glb",
        "sea_surface_bytes": sea_bytes,
        "tiles": tiles_meta,
        "landmarks": landmarks,
        "microblocks": microblocks,
        "camera_presets": camera_presets,
        "stats": {
            "total_tiles": len(tiles_meta),
            "total_area_km2": 2400.0,
            "total_buildings": 273255,
            "total_highrise": 165,
            "total_lowrise": 273090,
            "total_trees": total_trees,
            "landmarks_total": len(landmarks),
            "landmarks_ready": 0,
            "microblocks_total": len(microblocks),
            "microblocks_ready": 0,
            "total_tasks": len(tasks),
        },
    }
    (REPO_DIR / "api" / "world-index.json").write_text(
        json.dumps(world_index, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"BUILT_CONTRACTS_OK: tiles={len(tiles_meta)}, landmarks={len(landmarks)}, microblocks={len(microblocks)}, tasks={len(tasks)}, trees={total_trees}")


if __name__ == "__main__":
    main()
