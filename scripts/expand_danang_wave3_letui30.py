# -*- coding: utf-8 -*-
"""
Mở rộng TASK_BOARD.json, LANDMARKS_MASTER_REGISTRY.json, LOD3_PBR_HERO_CONTRACT.json
và api/world-index.json thêm 30 nhiệm vụ mới Wave 3 (tổng 70 nhiệm vụ không chồng lấn)
để giao cho tài khoản letui010190@gmail.com chạy song song, kèm tính ground_y thật từ GLB.
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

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
    existing_mb_ids = {m["block_id"] for m in lod.get("lod3_microblocks_8", [])}

    # 14 Hero Landmarks mới Wave 3
    new_lm_defs = [
        ("nut_giao_nga_ba_hue", "Nút Giao Khác Mức Ngã Ba Huế (3 Tầng)", "bridges", 16.0604, 108.1778, 36.0, [320.0, 280.0], 210.0, 2, "DATA_10_THANH_KHE_LIEN_CHIEU_BAY", "Tháp dây văng hình Linga-Yoni cao 65m ở tâm vòng xuyến, 3 tầng cầu vượt xoắn bê tông giao QL1A – đường sắt."),
        ("cau_tuyen_son", "Cầu Tiên Sơn (Sông Hàn – Hải Châu / Ngũ Hành Sơn)", "bridges", 16.0342, 108.2345, 22.0, [528.0, 24.5], 280.0, 2, "DATA_07_HAI_CHAU_CORE_STREETS", "Cầu dầm hộp liên tục bắc qua sông Hàn kết nối trục Xô Viết Nghệ Tĩnh – Hồ Xuân Hương."),
        ("cau_vom_don_ca_haivan", "Cầu Vòm Đồn Cả & Đường Sắt Đèo Hải Vân", "bridges", 16.1972, 108.1325, 28.0, [145.0, 14.0], 110.0, 2, "DATA_12_HAIVAN_SONTRA_ECOLOGY", "Cầu vòm đá cổ 4 nhịp cao 20m nằm giữa hẻm núi rừng Hải Vân, gắn tuyến đường sắt Bắc – Nam uốn cong."),
        ("intercontinental_son_tra", "Quần Thể InterContinental Danang Sun Peninsula (Bãi Bắc)", "bana_sontra_haivan", 16.1195, 108.3035, 32.0, [420.0, 310.0], 240.0, 2, "DATA_12_HAIVAN_SONTRA_ECOLOGY", "Khu nghỉ dưỡng 4 tầng Thiên Đường – Bầu Trời – Mặt Đất – Biển Cả bám sườn vịnh Bãi Bắc, cáp treo Nam Trâm & kiến trúc cung đình."),
        ("dinh_ban_co_tram_rada", "Đỉnh Bàn Cờ & Trạm Rada 29 Sơn Trà", "bana_sontra_haivan", 16.1205, 108.2738, 18.0, [110.0, 90.0], 95.0, 2, "DATA_12_HAIVAN_SONTRA_ECOLOGY", "Đỉnh cao gần 700m với tượng Đế Thích bên bàn cờ đá và các vòm cầu rada trắng Trạm Rada 29 nhìn xuống toàn vịnh Đà Nẵng."),
        ("furama_ariyana_my_khe", "Cụm Furama Resort & Cung Hội Nghị Ariyana Đà Nẵng", "cbd_skyscrapers", 16.0398, 108.2508, 34.0, [340.0, 260.0], 210.0, 2, "DATA_09_NGU_HANH_SON_COAST_RESORTS", "Quần thể mái ngói Chăm-Pháp, khối hội nghị Ariyana kết nối bể bơi vô cực và hàng dừa dọc đường Võ Nguyên Giáp."),
        ("hilton_azura_song_han", "Tổ Hợp Hilton Danang & Tháp Azura 34 Tầng", "cbd_skyscrapers", 16.0715, 108.2292, 125.0, [120.0, 85.0], 85.0, 2, "DATA_08_SON_TRA_AN_HAI_STREETS", "Cụm tháp Hilton (50 Bạch Đằng) và Azura 34 tầng đứng đối xứng hai đầu Cầu Sông Hàn."),
        ("filmore_the_royal_bach_dang", "Tổ Hợp The Filmore & The Royal Bạch Đằng", "cbd_skyscrapers", 16.0585, 108.2238, 118.0, [95.0, 70.0], 70.0, 2, "DATA_07_HAI_CHAU_CORE_STREETS", "Tháp căn hộ hạng sang mặt tiền sông Hàn với ban công vảy rồng lồi độc đáo và đường cong kính phản chiếu."),
        ("svd_hoa_xuan_cung_the_thao", "Sân Vận Động Hòa Xuân (20.500 Chỗ) & Khu Thể Thao", "heritage_infra", 16.0395, 108.2225, 32.0, [245.0, 195.0], 170.0, 2, "DATA_07_HAI_CHAU_CORE_STREETS", "Khán đài 4 mặt mái vòm trắng uốn cong mặt sân cỏ tiêu chuẩn FIFA tại khu đô thị Hòa Xuân."),
        ("ga_danang_cho_con", "Ga Đường Sắt Đà Nẵng & Khu Thương Mại Chợ Cồn", "heritage_infra", 16.0716, 108.2130, 28.0, [260.0, 160.0], 150.0, 2, "DATA_10_THANH_KHE_LIEN_CHIEU_BAY", "Nhà ga đầu mối Bắc-Nam kiến trúc thuộc địa, đầu máy hơi nước trưng bày sân ga và khu chợ trung tâm Chợ Cồn."),
        ("ham_hai_van_cua_nam", "Cửa Nam Hầm Đường Bộ Hải Vân 1 & 2 (Hòa Hiệp Bắc)", "heritage_infra", 16.1538, 108.1225, 24.0, [280.0, 120.0], 140.0, 2, "DATA_12_HAIVAN_SONTRA_ECOLOGY", "Hai ống cửa hầm xuyên núi Hải Vân kèm nhà điều hành, trạm thu phí và cầu dẫn vượt thung lũng."),
        ("nui_than_tai_suoi_mo", "Khu Du Lịch Núi Thần Tài & Công Viên Nước Khoáng Nóng", "heritage_infra", 15.9668, 108.0205, 35.0, [360.0, 280.0], 210.0, 2, "DATA_11_BANA_HOAVANG_ECOLOGY", "Tháp Huyệt Long, Đền Thần Tài, hồ khoáng bùn tự nhiên giữa thung lũng Hòa Phú – Hòa Vang."),
        ("chua_quan_the_am_hoa_hai", "Chùa Quán Thế Âm & Bảo Tàng Phật Giáo Ngũ Hành Sơn", "heritage_infra", 16.0002, 108.2562, 28.0, [175.0, 130.0], 110.0, 2, "DATA_09_NGU_HANH_SON_COAST_RESORTS", "Quần thể chùa ven sông Cổ Cò dưới chân ngọn Kim Sơn với cổng tam quan đá cẩm thạch và bảo tàng văn hóa Phật giáo."),
        ("cong_vien_bien_dong_au_co", "Công Viên Biển Đông – Tượng Mẹ Âu Cơ & Quảng Trường Biển", "heritage_infra", 16.0665, 108.2468, 16.0, [220.0, 140.0], 130.0, 2, "DATA_08_SON_TRA_AN_HAI_STREETS", "Quảng trường trung tâm bãi biển Mỹ Khê, tượng Mẹ Âu Cơ vươn cánh, hàng cột trắng và dải công viên hướng biển Đông."),
    ]

    added_lms = []
    for lm_id, name, cat, lat, lon, h_m, span, cut_r, prio, dep_res, arch_note in new_lm_defs:
        xg, zg = latlon_to_gltf(lat, lon)
        gy, tid = sample_ground_y(grids, xg, zg)
        gy_anchor = max(0.05, gy) if cat == "bridges" and lm_id != "nut_giao_nga_ba_hue" and lm_id != "cau_vom_don_ca_haivan" else gy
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

    # 10 Tiểu khu Microblock Wave 3
    new_mb_defs = [
        ("MB_DN_AN_THUONG_PHOBIEN", "Khu Phố Tây An Thượng – Bãi Tắm Mỹ An", 16.0525, 108.2465, "Mạng lưới phố du lịch An Thượng 1–4, dãy boutique hotel, quán café biển và đại lộ Võ Nguyên Giáp."),
        ("MB_DN_THUAN_PHUOC_WEST", "Cụm Đô Thị Thuận Phước Tây – Đường Như Nguyệt", 16.0850, 108.2115, "Đầu cầu Thuận Phước phía Hải Châu, công viên bến du thuyền và phố thương mại ven vịnh."),
        ("MB_DN_SON_TRA_BAI_BAC", "Vịnh Bãi Bắc Sơn Trà – InterContinental Peninsula", 16.1195, 108.2990, "Vòng cung vịnh Bãi Bắc núi rừng Sơn Trà dốc đứng tiếp giáp mặt biển trong xanh."),
        ("MB_DN_SON_TRA_MUI_NGHE", "Mũi Nghê – Cực Đông Bán Đảo Sơn Trà", 16.1120, 108.3160, "Ghềnh đá tự nhiên hình sư tử vươn ra Biển Đông tại cực Đông bán đảo Sơn Trà."),
        ("MB_DN_CAM_LE_BRIDGE", "Khu Đô Thị Cầu Cẩm Lệ – Cách Mạng Tháng Tám", 16.0170, 108.2045, "Nút giao cầu Cẩm Lệ bắc qua sông Cẩm Lệ nối Cẩm Lệ – Hòa Vang với khu dân cư hai bờ."),
        ("MB_DN_HOA_KHANH_TECH", "Khu Công Nghệ Cao & Cụm Đô Thị Hòa Khánh", 16.0740, 108.1510, "Khu công nghiệp, nhà xưởng quy mô lớn, đại học Bách Khoa và trục Nguyễn Lương Bằng."),
        ("MB_DN_HOA_TRUNG_LAKE", "Hồ Hòa Trung – Thảo Nguyên Xanh Hòa Liên", 16.0790, 108.0890, "Hồ thủy lợi nhân tạo giữa đồi cỏ xanh mướt và tuyến đường lên Hòa Bắc – Bà Nà."),
        ("MB_DN_DONG_NGHE_VALLEY", "Thung Lũng Hồ Đồng Nghệ – Hòa Khương", 15.9660, 108.0780, "Lòng hồ Đồng Nghệ uốn lượn giữa dãy núi Hòa Vang phía Tây Nam thành phố."),
        ("MB_DN_HAI_VAN_NORTH_CURVE", "Cua Tay Áo Đèo Hải Vân Bắc & Cầu Vòm Đồn Cả", 16.1975, 108.1280, "Đoạn đèo Hải Vân khúc khuỷu hướng vịnh Lăng Cô với cầu đường sắt cổ ẩn dưới tán rừng."),
        ("MB_DN_THANG_LONG_RIVERWALK", "Công Viên Ven Sông Thăng Long – Cầu Hòa Xuân", 16.0445, 108.2275, "Dải công viên cây xanh, biệt thự đảo Cồn Dầu và bờ kè sông Hàn khu vực Hòa Cường Nam."),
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

    # 6 nhiệm vụ DATA_RESEARCH_1TO1 (DATA_07..DATA_12)
    data_specs = [
        ("DATA_07_HAI_CHAU_CORE_STREETS", "Thu thập hồ sơ 1:1 trục Hải Châu cốt lõi (Bạch Đằng, Trần Phú, Lê Duẩn, Cầu Tiên Sơn, Filmore, SVĐ Hòa Xuân)", ["hai_chau_core_streets", "cau_tuyen_son", "filmore_the_royal_bach_dang", "svd_hoa_xuan_cung_the_thao"]),
        ("DATA_08_SON_TRA_AN_HAI_STREETS", "Thu thập hồ sơ 1:1 trục Sơn Trà – An Hải (Võ Nguyên Giáp, Phạm Văn Đồng, Hilton/Azura, Công viên Biển Đông)", ["son_tra_an_hai_streets", "hilton_azura_song_han", "cong_vien_bien_dong_au_co"]),
        ("DATA_09_NGU_HANH_SON_COAST_RESORTS", "Thu thập hồ sơ 1:1 dải resort Ngũ Hành Sơn (Furama – Ariyana, Chùa Quán Thế Âm, dải Trường Sa – Non Nước)", ["ngu_hanh_son_resorts_strip", "furama_ariyana_my_khe", "chua_quan_the_am_hoa_hai"]),
        ("DATA_10_THANH_KHE_LIEN_CHIEU_BAY", "Thu thập hồ sơ 1:1 Thanh Khê – Liên Chiểu (Nút giao Ngã Ba Huế, Ga Đà Nẵng – Chợ Cồn, KCN Hòa Khánh)", ["nut_giao_nga_ba_hue", "ga_danang_cho_con", "nguyen_tat_thanh_hoa_khanh"]),
        ("DATA_11_BANA_HOAVANG_ECOLOGY", "Thu thập hồ sơ 1:1 sinh thái Bà Nà – Hòa Vang (Núi Thần Tài, Hồ Hòa Trung, Thung lũng Đồng Nghệ)", ["nui_than_tai_suoi_mo", "hoa_trung_lake_spec", "dong_nghe_valley_spec"]),
        ("DATA_12_HAIVAN_SONTRA_ECOLOGY", "Thu thập hồ sơ 1:1 sinh thái Đèo Hải Vân & Sơn Trà (Cầu Vòm Đồn Cả, Hầm Hải Vân cửa Nam, InterContinental Bãi Bắc, Đỉnh Bàn Cờ)", ["cau_vom_don_ca_haivan", "ham_hai_van_cua_nam", "intercontinental_son_tra", "dinh_ban_co_tram_rada"]),
    ]

    new_tasks: List[Dict[str, Any]] = []
    for tid, title, t_ids in data_specs:
        new_tasks.append({
            "task_id": tid,
            "phase": "PHASE_1_1TO1_REFINEMENT",
            "lane": "DATA_RESEARCH_1TO1",
            "title": title,
            "status": "pending",
            "priority": 1,
            "depends_on": [],
            "target_ids": t_ids,
            "allowed_write_paths": ["01_DATA_REFS/research_1to1", "01_DATA_REFS/references"],
            "deliverables": [f"01_DATA_REFS/research_1to1/{x}_spec_1to1.json" for x in t_ids],
            "brief": f"Tìm kiếm thông số thực địa, bản đồ mặt bằng, cao độ, góc xoay và hệ tọa độ glTF 1:1 cho {', '.join(t_ids)}.",
            "approved_stop": False,
            "orchestrator_note": "",
            "version": 0,
        })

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

    shutil.copy2(tb_path, DRIVE_PROJ / "00_STATE" / "TASK_BOARD.json")
    for p in (reg_path, lod_path, wi_path):
        shutil.copy2(p, DRIVE_PROJ / "01_DATA_REFS" / "contracts" / p.name)

    print(f"EXPAND_WAVE3_OK: added_tasks={added_cnt}, total_tasks={tb['total_tasks']}, landmarks={reg['total_landmarks']}, microblocks={wi['stats']['microblocks_total']}")


if __name__ == "__main__":
    main()
