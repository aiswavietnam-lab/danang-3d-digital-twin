# -*- coding: utf-8 -*-
"""
Sinh 10 file prompt Wave 2 (DN07..DN16) tại 00_STATE/prompts/wave2_danang_10x/
nhúng trực tiếp công thức LocalMercatorProjection chuẩn GRID_CONTRACT.json
và bảng tọa độ neo (x, ground_y, z, tile_id) thật để 100% sản phẩm khớp 0.000 m.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_DIR = Path(r"D:\MAA\DANANG_TERRAIN_3D\danang-3d-digital-twin")
DRIVE_PROJ = Path(r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\DANANG_3D_DIGITAL_TWIN")
WAVE2_DIR = DRIVE_PROJ / "00_STATE" / "prompts" / "wave2_danang_10x"

LAT0 = 16.1050
LON0 = 108.1500
R_EARTH = 6378137.0
COS_LAT0 = max(0.15, math.cos(math.radians(LAT0)))
MX0 = R_EARTH * math.radians(LON0)
MY0 = R_EARTH * math.log(math.tan(math.pi / 4.0 + math.radians(LAT0) / 2.0))


def main() -> None:
    cfg = json.loads((DRIVE_PROJ / "00_STATE" / "PROJECT_CONFIG.json").read_text(encoding="utf-8"))
    reg = json.loads((REPO_DIR / "state" / "contracts" / "LANDMARKS_MASTER_REGISTRY.json").read_text(encoding="utf-8"))
    wi = json.loads((REPO_DIR / "api" / "world-index.json").read_text(encoding="utf-8"))

    lm_by_id = {l["id"]: l for l in reg["landmarks"]}
    mb_by_id = {m["block_id"]: m for m in wi["microblocks"]}

    tids = cfg["drive"]["tier_folder_ids"]
    root_id = cfg["drive"]["project_folder_id"]
    gh_repo = cfg["github_repo"]
    gh_pages = cfg["github_pages"]

    WAVE2_DIR.mkdir(parents=True, exist_ok=True)

    header_common = f"""====================================================================
LIÊN KẾT DỰ ÁN & BẢNG GOOGLE DRIVE FOLDER ID THẬT (DANANG_3D_DIGITAL_TWIN)
====================================================================
- GitHub Repository: {gh_repo}
- Web 3D Viewer Live: {gh_pages}
- Root `DANANG_3D_DIGITAL_TWIN`: `{root_id}`
- `00_STATE`: `{tids["00_STATE"]}` | `locks`: `{tids["00_STATE/locks"]}` | `results`: `{tids["00_STATE/results"]}`
- `01_DATA_REFS/contracts`: `{tids["01_DATA_REFS/contracts"]}` | `gis_tiles`: `{tids["01_DATA_REFS/gis_tiles"]}` | `research_1to1`: `{tids["01_DATA_REFS/research_1to1"]}`
- `02_ASSETS_3D/landmarks/bridges`: `{tids["02_ASSETS_3D/landmarks/bridges"]}`
- `02_ASSETS_3D/landmarks/bana_sontra_haivan`: `{tids["02_ASSETS_3D/landmarks/bana_sontra_haivan"]}`
- `02_ASSETS_3D/landmarks/cbd_skyscrapers`: `{tids["02_ASSETS_3D/landmarks/cbd_skyscrapers"]}`
- `02_ASSETS_3D/landmarks/heritage_infra`: `{tids["02_ASSETS_3D/landmarks/heritage_infra"]}`
- `02_ASSETS_3D/microblocks`: `{tids["02_ASSETS_3D/microblocks"]}`

====================================================================
CÔNG THỨC TỌA ĐỘ CHUẨN BẮT BUỘC (KHỚP 0.000 M VỚI BLENDER & WEBGL)
====================================================================
```python
LAT0, LON0, R_EARTH = 16.1050, 108.1500, 6378137.0
COS_LAT0 = {COS_LAT0:.10f}
MX0 = {MX0:.6f}
MY0 = {MY0:.6f}
def latlon_to_gltf(lat, lon):
    mx = R_EARTH * math.radians(lon)
    my = R_EARTH * math.log(math.tan(math.pi / 4.0 + math.radians(lat) / 2.0))
    return round((mx - MX0) * COS_LAT0, 2), round(-(my - MY0) * COS_LAT0, 2)
def tile_id_from_xz(x, z):
    gx, gy = int(math.floor((x + 5000.0) / 10000.0)), int(math.floor((-z + 5000.0) / 10000.0))
    return f"T_{{'E'+f'{{gx:02d}}' if gx>=0 else 'W'+f'{{abs(gx):02d}}'}}" + f"_{{'N'+f'{{gy:02d}}' if gy>=0 else 'S'+f'{{abs(gy):02d}}'}}"
```
(CẤM tự chế công thức khác hay đặt tên ô kiểu T_Cxx_Ryy; chỉ dùng chuẩn T_E01_N00, T_E01_S01, T_W02_S01, T_E00_N01...)"""

    specs = [
        {
            "tab_code": "DN07",
            "action_name": "DANANG_W2_DN07_DATA_SONTRA_BEACHES",
            "chat_name": "[DANANG-W2-DN07] Data Research SonTra/Beaches",
            "minute": ":03 (giờ lẻ)",
            "lane": "DATA_RESEARCH_1TO1",
            "fallback": "TILE_LOD3_MICROBLOCK",
            "task_ids": ["DATA_05_SONTRA_RESORTS_BEACHES"],
            "lm_refs": ["chua_linh_ung_son_tra", "cang_tien_sa_hai_dang_son_tra", "wyndham_soleil_my_khe"],
            "mb_refs": ["MB_DN_SON_TRA_CHUA", "MB_DN_MY_KHE", "MB_DN_NON_NUOC_RESORT"],
            "focus": "Thu thập thông số thực địa 1:1 (cao độ, kích thước công trình, mật độ cây xanh, độ rộng bãi cát, góc tuyến Hoàng Sa – Võ Nguyên Giáp – Trường Sa) cho Bán đảo Sơn Trà (Đỉnh Bàn Cờ, Bãi Bụt), Công viên Biển Đông – Bãi biển Mỹ Khê và dải Resort Non Nước.",
            "file": "TAB_DN07_DATA_SONTRA_BEACHES.txt",
        },
        {
            "tab_code": "DN08",
            "action_name": "DANANG_W2_DN08_DATA_LIENCHIEU_HERITAGE",
            "chat_name": "[DANANG-W2-DN08] Data Research LienChieu/Heritage",
            "minute": ":09 (giờ lẻ)",
            "lane": "DATA_RESEARCH_1TO1",
            "fallback": "TILE_LOD3_MICROBLOCK",
            "task_ids": ["DATA_06_LIENCHIEU_HOAXUAN_HERITAGE"],
            "lm_refs": ["cau_nguyen_van_troi", "thanh_dien_hai_cho_han", "cang_lien_chieu"],
            "mb_refs": ["MB_DN_HOA_XUAN_RIVER", "MB_DN_LIEN_CHIEU_BAY"],
            "focus": "Thu thập kích thước kiến trúc/hạ tầng 1:1 cho Cầu Nguyễn Văn Trỗi (14 nhịp vòm Poni vàng 513.8m), Thành Điện Hải – Chợ Hàn, Cảng nước sâu Liên Chiểu & đê chắn sóng, và Khu đô thị – SVĐ Hòa Xuân.",
            "file": "TAB_DN08_DATA_LIENCHIEU_HERITAGE.txt",
        },
        {
            "tab_code": "DN09",
            "action_name": "DANANG_W2_DN09_HERO_BRIDGES_EAST",
            "chat_name": "[DANANG-W2-DN09] Hero 1:1 TranThiLy & SongHan",
            "minute": ":15 (giờ lẻ)",
            "lane": "LANDMARK_3D_HERO",
            "fallback": "TILE_LOD3_MICROBLOCK",
            "task_ids": ["HERO_1TO1_CAU_TRAN_THI_LY", "HERO_1TO1_CAU_SONG_HAN"],
            "lm_refs": ["cau_tran_thi_ly", "cau_song_han"],
            "mb_refs": ["MB_DN_TRAN_HUNG_DAO"],
            "focus": "Dựng mô hình GLB PBR 1:1 cho Cầu Trần Thị Lý (tháp chữ Y ngược nghiêng 12° cao 145m, 3 mặt phẳng dây văng) và Cầu quay Sông Hàn (trụ chữ A, nhịp quay 123m), đạt 20k–95k tris, <=24 draw calls, <=15MB.",
            "file": "TAB_DN09_HERO_BRIDGES_EAST.txt",
        },
        {
            "tab_code": "DN10",
            "action_name": "DANANG_W2_DN10_HERO_BRIDGES_NORTH",
            "chat_name": "[DANANG-W2-DN10] Hero 1:1 ThuanPhuoc & NVTroi",
            "minute": ":21 (giờ lẻ)",
            "lane": "LANDMARK_3D_HERO",
            "fallback": "TILE_LOD3_MICROBLOCK",
            "task_ids": ["HERO_1TO1_CAU_THUAN_PHUOC", "HERO_1TO1_CAU_NGUYEN_VAN_TROI"],
            "lm_refs": ["cau_thuan_phuoc", "cau_nguyen_van_troi"],
            "mb_refs": ["MB_DN_NGUYEN_TAT_THANH"],
            "focus": "Dựng mô hình GLB PBR 1:1 cho Cầu dây võng Thuận Phước (dài 1.856m, 2 tháp 80m, cáp parabol) và Cầu đi bộ vòm thép vàng Nguyễn Văn Trỗi (513.8m, 14 nhịp Poni).",
            "file": "TAB_DN10_HERO_BRIDGES_NORTH.txt",
        },
        {
            "tab_code": "DN11",
            "action_name": "DANANG_W2_DN11_HERO_BANA_GOLDEN",
            "chat_name": "[DANANG-W2-DN11] Hero 1:1 CauVang & CapTreo BaNa",
            "minute": ":27 (giờ lẻ)",
            "lane": "LANDMARK_3D_HERO",
            "fallback": "TILE_LOD3_MICROBLOCK",
            "task_ids": ["HERO_1TO1_CAU_VANG_BANA", "HERO_1TO1_CAP_TREO_BANA"],
            "lm_refs": ["cau_vang_bana", "cap_treo_bana"],
            "mb_refs": ["MB_DN_BANA_PEAK"],
            "focus": "Dựng mô hình GLB PBR 1:1 cho Cầu Vàng Bà Nà (dài 150m, 8 nhịp uốn cong mạ vàng, đôi bàn tay đá rêu phong điêu khắc chi tiết) và Ga/Tuyến Cáp treo Bà Nà – Suối Mơ.",
            "file": "TAB_DN11_HERO_BANA_GOLDEN_BRIDGE.txt",
        },
        {
            "tab_code": "DN12",
            "action_name": "DANANG_W2_DN12_HERO_BANA_VILLAGE",
            "chat_name": "[DANANG-W2-DN12] Hero 1:1 LangPhap & LauDaiMatTrang",
            "minute": ":33 (giờ lẻ)",
            "lane": "LANDMARK_3D_HERO",
            "fallback": "TILE_LOD3_MICROBLOCK",
            "task_ids": ["HERO_1TO1_LANG_PHAP_BANA", "HERO_1TO1_LAU_DAI_MAT_TRANG_BANA"],
            "lm_refs": ["lang_phap_bana", "lau_dai_mat_trang_bana"],
            "mb_refs": ["MB_DN_BANA_PEAK"],
            "focus": "Dựng mô hình GLB PBR 1:1 cho Quần thể Làng Pháp (Nhà thờ Saint Denis mái nhọn Gothic, Quảng trường Du Dôme) và Lâu đài Mặt Trăng – Quảng trường Nhật Thực đỉnh Bà Nà.",
            "file": "TAB_DN12_HERO_BANA_FRENCH_VILLAGE.txt",
        },
        {
            "tab_code": "DN13",
            "action_name": "DANANG_W2_DN13_HERO_SONTRA_HAIVAN",
            "chat_name": "[DANANG-W2-DN13] Hero 1:1 LinhUng & HaiVanQuan",
            "minute": ":39 (giờ lẻ)",
            "lane": "LANDMARK_3D_HERO",
            "fallback": "TILE_LOD3_MICROBLOCK",
            "task_ids": ["HERO_1TO1_CHUA_LINH_UNG_SON_TRA", "HERO_1TO1_HAI_VAN_QUAN"],
            "lm_refs": ["chua_linh_ung_son_tra", "hai_van_quan"],
            "mb_refs": ["MB_DN_SON_TRA_CHUA", "MB_DN_HAI_VAN_PASS"],
            "focus": "Dựng mô hình GLB PBR 1:1 cho Chùa Linh Ứng Bãi Bụt + Tượng Quan Âm 67m trên đài sen Sơn Trà và Di tích Hải Vân Quan (cổng vòm gạch đá thời Nguyễn, tường thành hai cấp trên đỉnh Đèo Hải Vân).",
            "file": "TAB_DN13_HERO_SONTRA_HAIVAN.txt",
        },
        {
            "tab_code": "DN14",
            "action_name": "DANANG_W2_DN14_HERO_CBD_CORN_NOVOTEL",
            "chat_name": "[DANANG-W2-DN14] Hero 1:1 TraiBap & Novotel",
            "minute": ":45 (giờ lẻ)",
            "lane": "LANDMARK_3D_HERO",
            "fallback": "TILE_LOD3_MICROBLOCK",
            "task_ids": ["HERO_1TO1_TRUNG_TAM_HANH_CHINH_DANANG", "HERO_1TO1_NOVOTEL_HAN_RIVER"],
            "lm_refs": ["trung_tam_hanh_chinh_danang", "novotel_han_river"],
            "mb_refs": ["MB_DN_HAI_CHAU_CBD"],
            "focus": "Dựng mô hình GLB PBR 1:1 cho Tòa nhà Trung tâm Hành chính Trái Bắp (166.8m, 34 tầng, elip xoắn lam nhôm kính xanh) và Novotel Danang Premier Han River (155.4m, 37 tầng).",
            "file": "TAB_DN14_HERO_CBD_CORN_NOVOTEL.txt",
        },
        {
            "tab_code": "DN15",
            "action_name": "DANANG_W2_DN15_HERO_MYKHE_SUNWHEEL",
            "chat_name": "[DANANG-W2-DN15] Hero 1:1 Soleil, SunWheel & MLandmark",
            "minute": ":51 (giờ lẻ)",
            "lane": "LANDMARK_3D_HERO",
            "fallback": "TILE_LOD3_MICROBLOCK",
            "task_ids": ["HERO_1TO1_WYNDHAM_SOLEIL_MY_KHE", "HERO_1TO1_SUN_WHEEL_ASIA_PARK", "HERO_1TO1_M_LANDMARK_TIMES_SQUARE"],
            "lm_refs": ["wyndham_soleil_my_khe", "sun_wheel_asia_park", "m_landmark_times_square"],
            "mb_refs": ["MB_DN_MY_KHE", "MB_DN_BACH_DANG"],
            "focus": "Dựng mô hình GLB PBR 1:1 cho Tổ hợp 4 tháp Wyndham Soleil Ánh Dương (196m), Vòng quay Sun Wheel 115m (64 cabin + nan hoa LED đêm) và Tháp đôi M Landmark Bạch Đằng.",
            "file": "TAB_DN15_HERO_MYKHE_SUNWHEEL.txt",
        },
        {
            "tab_code": "DN16",
            "action_name": "DANANG_W2_DN16_HERITAGE_INFRA_MICRO",
            "chat_name": "[DANANG-W2-DN16] Hero Heritage/Infra & Microblocks",
            "minute": ":57 (giờ lẻ)",
            "lane": "LANDMARK_3D_HERO",
            "fallback": "TILE_LOD3_MICROBLOCK",
            "task_ids": [
                "HERO_1TO1_NGU_HANH_SON_THUY_SON",
                "HERO_1TO1_SAN_BAY_QUOC_TE_DANANG",
                "HERO_1TO1_BAO_TANG_CHAM_NHA_THO_CON_GA",
                "HERO_1TO1_THANH_DIEN_HAI_CHO_HAN",
                "HERO_1TO1_CANG_LIEN_CHIEU",
                "MICRO_1TO1_MB_DN_TRAN_HUNG_DAO",
                "MICRO_1TO1_MB_DN_NON_NUOC_RESORT",
                "MICRO_1TO1_MB_DN_HOA_XUAN_RIVER",
                "MICRO_1TO1_MB_DN_LIEN_CHIEU_BAY",
            ],
            "lm_refs": [
                "ngu_hanh_son_thuy_son",
                "san_bay_quoc_te_danang",
                "bao_tang_cham_nha_tho_con_ga",
                "thanh_dien_hai_cho_han",
                "cang_lien_chieu",
            ],
            "mb_refs": ["MB_DN_TRAN_HUNG_DAO", "MB_DN_NON_NUOC_RESORT", "MB_DN_HOA_XUAN_RIVER", "MB_DN_LIEN_CHIEU_BAY"],
            "focus": "Dựng mô hình GLB PBR 1:1 cho Ngũ Hành Sơn (Thủy Sơn & Tháp Xá Lợi), Sân bay Đà Nẵng (T1/T2 & Tháp ATC), Bảo tàng Chăm – Nhà thờ Con Gà, Thành Điện Hải – Chợ Hàn, Cảng Liên Chiểu; sau đó chuyển sang 4 tiểu khu Wave 2.",
            "file": "TAB_DN16_HERO_HERITAGE_INFRA_MICRO.txt",
        },
    ]

    for s in specs:
        code_low = s["tab_code"].lower()
        anchor_lines = []
        for lid in s["lm_refs"]:
            if lid in lm_by_id:
                l = lm_by_id[lid]
                anchor_lines.append(
                    f"  - Landmark `{lid}` ({l['name']}): tile=`{l['tile_id']}`, WGS84=({l['lat']}, {l['lon']}), glTF `(x={l['x']}, ground_y={l['ground_y']}, z={l['z']})`, cao `{l['height_m']}m`, mặt bằng `{l['span_m']}`, đích Drive `{l['target_drive_subfolder']}`"
                )
        for mbid in s["mb_refs"]:
            if mbid in mb_by_id:
                m = mb_by_id[mbid]
                anchor_lines.append(
                    f"  - Microblock `{mbid}` ({m['title']}): tile cha=`{m['parent_tile_id']}`, tâm `({m['center_x']}, {m['ground_y']}, {m['center_z']})`, bounds=`{m['bounds']}`"
                )
        anchors_txt = "\n".join(anchor_lines)
        t_list = ", ".join(s["task_ids"])

        prompt = f"""THIẾT LẬP NHIỆM VỤ WAVE 2 — `{s['action_name']}` (TÀI KHOẢN `ai.swavietnam@gmail.com`):
- ĐỊNH DANH WORKER CỐ ĐỊNH TIỀN TỐ: `{code_low}_<4_hex>`
- LÀN ƯU TIÊN (`PREFERRED_LANE`): `{s['lane']}` | LÀN DỰ PHÒNG (`FALLBACK_LANE`): `{s['fallback']}`
- DANH SÁCH TASK ĐƯỢC PHÂN CÔNG (LÀM ĐÚNG 01 TASK MỖI LƯỢT, CẤM TRÙNG LẶP): [{t_list}]
- TRỌNG TÂM: {s['focus']}
- LỊCH TỰ ĐỘNG (nếu hệ thống còn slot dưới 10 Scheduled Actions và cho phép ghi Drive): mỗi 2 tiếng vào phút {s['minute']}. Nếu đã chạm giới hạn lịch, bỏ qua bước đặt lịch và THỰC THI TRỰC TIẾP NGAY 01 TASK đầu tiên khả dụng.

{header_common}

====================================================================
TỌA ĐỘ NEO THỰC ĐỊA ĐÃ HIỆU CHỈNH TRÊN ĐỊA HÌNH 3D ĐÀ NẴNG (DÙNG TRỰC TIẾP)
====================================================================
{anchors_txt}

====================================================================
QUY TRÌNH THỰC THI & CHẾ ĐỘ THÍCH ỨNG QUYỀN GOOGLE DRIVE
====================================================================
1. Đọc `TASK_BOARD.json` (`{tids['00_STATE']}`), kiểm tra `locks` (`{tids['00_STATE/locks']}`) và `results` (`{tids['00_STATE/results']}`). Chọn đúng 01 TASK_ID đầu tiên trong danh sách trên còn `status == "pending"` và chưa bị khóa.
2. Thực hiện chuẩn `1:1`:
   - `DATA_RESEARCH_1TO1`: Tìm kiếm Web thông số thật (kích thước mét, số tầng/nhịp, góc xoay bearing, màu vật liệu hex, đèn đêm, mốc WGS84) và xuất `<id>_spec_1to1.json`.
   - `LANDMARK_3D_HERO`: Dựng GLB glTF 2.0 PBR bằng Python (`trimesh`/`numpy`/`PIL`/`struct`) đạt **`20.000`–`95.000` tris**, `<= 24` draw calls, `<= 15 MB`, `>= 80%` UV, nhúng Albedo + Normal + MetallicRoughness (+ Emissive), chân móng `min_y ∈ [-1.0, 0.0] m` quanh Local Origin `(0,0,0)`, `0` NaN/Inf, kèm `<id>_manifest.json`.
   - `TILE_LOD3_MICROBLOCK`: Dựng tiểu khu `1×1 km` chi tiết `1:1` (`TERRAIN_<BLOCK_ID>` giữ tên chứa `TERRAIN`), `15.000–180.000 tris`, `<= 18 MB`, kèm `<BLOCK_ID>_qa.json`.
3. Kiểm tra quyền ghi Google Drive:
   - Nếu phiên hiện tại ĐÃ có quyền Editor (`canEdit: true`): tạo `<TASK_ID>.lock.json` vào `00_STATE/locks`, upload sản phẩm lên đúng thư mục Drive đích, ghi `<TASK_ID>_result.json` vào `00_STATE/results` và `<TASK_ID>.released.json` vào `00_STATE/locks`.
   - Nếu thư mục Drive tạm thời mới ở chế độ Reader (chờ chủ sở hữu bật Editor): KHÔNG DỪNG HỎI LẠI — vẫn thực thi trọn vẹn và đóng gói toàn bộ tệp (`.lock.json`, sản phẩm `.glb`/`.json`, `_manifest.json`, `_result.json`, `.released.json`) theo đúng cấu trúc cây thư mục `DANANG_3D_DIGITAL_TWIN/...` thành **01 tệp ZIP tải trực tiếp** kèm báo cáo thông số kiểm định nhị phân đầy đủ!"""

        (WAVE2_DIR / s["file"]).write_text(prompt, encoding="utf-8")

    manifest = {
        "schema_version": "2.0.0-danang-wave2-10x",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "project_name": "DANANG_3D_DIGITAL_TWIN",
        "target_email": "ai.swavietnam@gmail.com",
        "tabs": specs,
    }
    (WAVE2_DIR / "DANANG_WAVE2_MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"GENERATED_WAVE2_OK: {len(specs)} prompts under {WAVE2_DIR}")


if __name__ == "__main__":
    main()
