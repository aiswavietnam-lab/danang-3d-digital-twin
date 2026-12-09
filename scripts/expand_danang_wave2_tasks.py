# -*- coding: utf-8 -*-
"""
Mở rộng TASK_BOARD.json, LANDMARKS_MASTER_REGISTRY.json, LOD3_PBR_HERO_CONTRACT.json
và api/world-index.json thêm 12 nhiệm vụ Wave 2 (tổng 40 nhiệm vụ không chồng lấn)
kèm tính chính xác ground_y từ lưới TERRAIN_* trong các tệp GLB Đà Nẵng.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import sys

REPO_DIR = Path(r"D:\MAA\DANANG_TERRAIN_3D\danang-3d-digital-twin")
DRIVE_PROJ = Path(r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\DANANG_3D_DIGITAL_TWIN")

sys.path.insert(0, str(REPO_DIR / "scripts"))
from build_danang_contracts_and_index import latlon_to_gltf, load_terrain_grids, sample_ground_y


def main() -> None:
    now_utc = datetime.now(timezone.utc).isoformat()
    grids = load_terrain_grids()

    tb_path = REPO_DIR / "state" / "TASK_BOARD.json"
    reg_path = REPO_DIR / "state" / "contracts" / "LANDMARKS_MASTER_REGISTRY.json"
    lod_path = REPO_DIR / "state" / "contracts" / "LOD3_PBR_HERO_CONTRACT.json"
    wi_path = REPO_DIR / "api" / "world-index.json"

    tb = json.loads(tb_path.read_text(encoding="utf-8"))
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    lod = json.loads(lod_path.read_text(encoding="utf-8"))
    wi = json.loads(wi_path.read_text(encoding="utf-8"))

    existing_task_ids = {t["task_id"] for t in tb.get("tasks", [])}
    existing_lm_ids = {l["id"] for l in reg.get("landmarks", [])}
    existing_mb_ids = {m["block_id"] for m in lod.get("lod3_microblocks_8", lod.get("lod3_microblocks", []))}

    # 6 Hero Landmarks bổ sung Wave 2
    new_lm_defs = [
        ("cau_nguyen_van_troi", "Cầu Nguyễn Văn Trỗi (Sông Hàn)", "bridges", 16.0518, 108.2286, 18.0, [513.8, 10.5], 260.0, 2, "DATA_06_LIENCHIEU_HOAXUAN_HERITAGE", "Cầu vòm giàn thép Poni màu vàng rực lịch sử gồm 14 nhịp dài 513.8m, cầu đi bộ ngắm sông Hàn."),
        ("cap_treo_bana", "Ga & Tuyến Cáp Treo Bà Nà – Suối Mơ", "bana_sontra_haivan", 15.9958, 107.9910, 42.0, [280.0, 95.0], 140.0, 2, "DATA_02_BANA_SONTRA_HAIVAN", "Tổ hợp nhà ga L'Indochine / Morin, trụ tháp cáp treo vượt thác Tóc Tiên và các cabin treo trên đỉnh Bà Nà."),
        ("lau_dai_mat_trang_bana", "Lâu Đài Mặt Trăng & Quảng Trường Nhật Thực", "bana_sontra_haivan", 15.9988, 107.9855, 52.0, [190.0, 145.0], 130.0, 2, "DATA_02_BANA_SONTRA_HAIVAN", "Quảng trường Nhật Thực mái nón kính xanh lam cùng tòa Lâu đài Mặt Trăng phong cách Phục Hưng mái vòm nhọn."),
        ("thanh_dien_hai_cho_han", "Thành Điện Hải Cổ & Chợ Hàn Trung Tâm", "heritage_infra", 16.0778, 108.2216, 18.0, [210.0, 180.0], 130.0, 2, "DATA_06_LIENCHIEU_HOAXUAN_HERITAGE", "Quần thể di tích quốc gia đặc biệt Thành Điện Hải tường gạch đá ong vuông có hào nước và Chợ Hàn 2 tầng mái ngói."),
        ("m_landmark_times_square", "Tổ Hợp M Landmark & Times Square Đà Nẵng", "cbd_skyscrapers", 16.0680, 108.2238, 189.0, [110.0, 75.0], 70.0, 2, "DATA_03_CBD_TOWERS_COAST", "Tháp đôi M Landmark 45 tầng mặt kính vát xiên bên bờ Tây sông Hàn (58 Bạch Đằng)."),
        ("cang_lien_chieu", "Cảng Nước Sâu Liên Chiểu (Chân Đèo Hải Vân)", "heritage_infra", 16.1430, 108.1330, 35.0, [680.0, 260.0], 320.0, 2, "DATA_06_LIENCHIEU_HOAXUAN_HERITAGE", "Khu bến cảng nước sâu mũi Nam Hải Vân, đê chắn sóng dài hơn 1.1km, cần trục cẩu container và bãi hậu cần."),
    ]

    added_lms = []
    for lm_id, name, cat, lat, lon, h_m, span, cut_r, prio, dep_res, arch_note in new_lm_defs:
        xg, zg = latlon_to_gltf(lat, lon)
        gy, tid = sample_ground_y(grids, xg, zg)
        gy_anchor = max(0.05, gy) if cat == "bridges" else gy
        lm_obj = {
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
            "depends_on_research": dep_res,
            "arch_spec_summary": arch_note,
            "glb_rel": f"landmarks/{lm_id}.glb",
            "target_drive_subfolder": f"02_ASSETS_3D/landmarks/{cat}",
            "spec_rel": f"01_DATA_REFS/research_1to1/{lm_id}_spec_1to1.json",
            "status": "pending_1to1",
        }
        added_lms.append(lm_obj)
        if lm_id not in existing_lm_ids:
            reg["landmarks"].append(lm_obj)
            wi["landmarks"].append(lm_obj)
            lod["priority_hero_landmarks_16"].append(lm_obj)
            existing_lm_ids.add(lm_id)

    reg["total_landmarks"] = len(reg["landmarks"])
    wi["stats"]["landmarks_total"] = len(wi["landmarks"])

    # 4 Tiểu khu Microblock Wave 2 (1000 x 1000 m)
    new_mb_defs = [
        ("MB_DN_TRAN_HUNG_DAO", "Bờ Đông Sông Hàn – Trần Hưng Đạo – Cầu Tình Yêu", 16.0628, 108.2320, "Tuyến đi bộ bờ Đông sông Hàn, Cầu Tình Yêu, tượng Cá Chép Hóa Rồng và dãy khách sạn mặt sông."),
        ("MB_DN_NON_NUOC_RESORT", "Dải Resort Biển Trường Sa – Bãi Tắm Non Nước", 16.0120, 108.2680, "Chuỗi khu nghỉ dưỡng 5 sao ven biển Non Nước, biệt thự mái ngói hướng biển và hàng dừa."),
        ("MB_DN_HOA_XUAN_RIVER", "Khu Đô Thị Sinh Thái Đảo Hòa Xuân – Sông Cẩm Lệ", 16.0185, 108.2295, "Khu đô thị quy hoạch bàn cờ trên bán đảo Hòa Xuân, Sân vận động Hòa Xuân và cầu Hòa Xuân."),
        ("MB_DN_LIEN_CHIEU_BAY", "Vịnh Liên Chiểu – Cảng Liên Chiểu – Nam Hải Vân", 16.1430, 108.1330, "Mũi đất chân Đèo Hải Vân phía Nam, đê chắn sóng cảng Liên Chiểu và mặt vịnh nước sâu."),
    ]
    added_mbs = []
    for mb_id, title, lat, lon, desc in new_mb_defs:
        xg, zg = latlon_to_gltf(lat, lon)
        gy, tid = sample_ground_y(grids, xg, zg)
        mb_obj = {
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
        }
        added_mbs.append(mb_obj)
        if mb_id not in existing_mb_ids:
            wi["microblocks"].append(mb_obj)
            lod["lod3_microblocks_8"].append(mb_obj)
            existing_mb_ids.add(mb_id)

    wi["stats"]["microblocks_total"] = len(wi["microblocks"])

    # Bổ sung 12 tasks vào TASK_BOARD.json (2 Data + 6 Hero + 4 Micro)
    new_tasks: List[Dict[str, Any]] = [
        {
            "task_id": "DATA_05_SONTRA_RESORTS_BEACHES",
            "phase": "PHASE_1_1TO1_REFINEMENT",
            "lane": "DATA_RESEARCH_1TO1",
            "title": "Thu thập hồ sơ 1:1 Sơn Trà (Đỉnh Bàn Cờ, Cây Đa Ngàn Năm), Biển Mỹ Khê – Non Nước",
            "status": "pending",
            "priority": 1,
            "depends_on": [],
            "target_ids": ["sontra_ban_co_bay_but", "my_khe_bien_dong_park", "non_nuoc_resort_strip"],
            "allowed_write_paths": ["01_DATA_REFS/research_1to1", "01_DATA_REFS/references"],
            "deliverables": [
                "01_DATA_REFS/research_1to1/sontra_ban_co_bay_but_spec_1to1.json",
                "01_DATA_REFS/research_1to1/my_khe_bien_dong_park_spec_1to1.json",
                "01_DATA_REFS/research_1to1/non_nuoc_resort_strip_spec_1to1.json",
            ],
            "brief": "Thu thập kích thước thực tế, cao độ địa hình, mật độ thảm thực vật, công trình ven biển và hệ tọa độ glTF khớp T_E01_N00 / T_E01_S01 / T_E02_N00.",
            "approved_stop": False,
            "orchestrator_note": "",
            "version": 0,
        },
        {
            "task_id": "DATA_06_LIENCHIEU_HOAXUAN_HERITAGE",
            "phase": "PHASE_1_1TO1_REFINEMENT",
            "lane": "DATA_RESEARCH_1TO1",
            "title": "Thu thập hồ sơ 1:1 Cầu Nguyễn Văn Trỗi, Thành Điện Hải – Chợ Hàn, Cảng Liên Chiểu & Hòa Xuân",
            "status": "pending",
            "priority": 1,
            "depends_on": [],
            "target_ids": ["cau_nguyen_van_troi", "thanh_dien_hai_cho_han", "cang_lien_chieu", "hoa_xuan_stadium_urban"],
            "allowed_write_paths": ["01_DATA_REFS/research_1to1", "01_DATA_REFS/references"],
            "deliverables": [
                "01_DATA_REFS/research_1to1/cau_nguyen_van_troi_spec_1to1.json",
                "01_DATA_REFS/research_1to1/thanh_dien_hai_cho_han_spec_1to1.json",
                "01_DATA_REFS/research_1to1/cang_lien_chieu_spec_1to1.json",
                "01_DATA_REFS/research_1to1/hoa_xuan_stadium_urban_spec_1to1.json",
            ],
            "brief": "Thu thập thông số kiến trúc/hạ tầng thực tế 1:1 (chiều dài cầu, chiều rộng hào Thành Điện Hải, cầu cảng Liên Chiểu, mặt bằng SVĐ Hòa Xuân).",
            "approved_stop": False,
            "orchestrator_note": "",
            "version": 0,
        },
    ]

    for lm in added_lms:
        new_tasks.append({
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
            "brief": f"Dựng mô hình 3D glTF PBR chi tiết {lm['name']} ({lm['arch_spec_summary']}) đạt 20k–95k tris, <=24 draw calls, <=15MB.",
            "approved_stop": False,
            "orchestrator_note": "",
            "version": 0,
        })

    for mb in added_mbs:
        new_tasks.append({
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
            "brief": f"Nâng cấp tiểu khu 1×1km {mb['title']} ({mb['description']}) lên chi tiết 1:1 khớp biên địa hình {mb['parent_tile_id']}.",
            "approved_stop": False,
            "orchestrator_note": "",
            "version": 0,
        })

    added_cnt = 0
    for nt in new_tasks:
        if nt["task_id"] not in existing_task_ids:
            tb["tasks"].append(nt)
            existing_task_ids.add(nt["task_id"])
            added_cnt += 1

    tb["total_tasks"] = len(tb["tasks"])
    tb["updated_at_utc"] = now_utc
    wi["stats"]["total_tasks"] = len(tb["tasks"])
    wi["generated_at_utc"] = now_utc

    tb_path.write_text(json.dumps(tb, ensure_ascii=False, indent=2), encoding="utf-8")
    reg_path.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
    lod_path.write_text(json.dumps(lod, ensure_ascii=False, indent=2), encoding="utf-8")
    wi_path.write_text(json.dumps(wi, ensure_ascii=False, indent=2), encoding="utf-8")

    # Đồng bộ lên Google Drive
    shutil.copy2(tb_path, DRIVE_PROJ / "00_STATE" / "TASK_BOARD.json")
    for p in (reg_path, lod_path, wi_path):
        shutil.copy2(p, DRIVE_PROJ / "01_DATA_REFS" / "contracts" / p.name)

    print(f"EXPAND_OK: added_tasks={added_cnt}, total_tasks={tb['total_tasks']}, landmarks={reg['total_landmarks']}, microblocks={wi['stats']['microblocks_total']}")


if __name__ == "__main__":
    main()
