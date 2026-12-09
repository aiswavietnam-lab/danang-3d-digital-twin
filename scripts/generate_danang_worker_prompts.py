# -*- coding: utf-8 -*-
"""
Sinh MASTER_WORKER_PROMPT.md, DANANG_DISPATCH_MANIFEST.json và 6 file prompt Wave 1
cho các Task Gemini Web tiếp tục thu thập dữ liệu 1:1 & tinh chỉnh mô hình Đà Nẵng 3D.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

DRIVE_PROJ = Path(r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\DANANG_3D_DIGITAL_TWIN")
CFG_PATH = DRIVE_PROJ / "00_STATE" / "PROJECT_CONFIG.json"
PROMPTS_DIR = DRIVE_PROJ / "00_STATE" / "prompts"
WAVE1_DIR = PROMPTS_DIR / "wave1_danang"


def main() -> None:
    cfg = json.loads(CFG_PATH.read_text(encoding="utf-8"))
    root_id = cfg["drive"]["project_folder_id"]
    tids = cfg["drive"]["tier_folder_ids"]
    gh_repo = cfg["github_repo"]
    gh_pages = cfg["github_pages"]

    PROMPTS_DIR.mkdir(parents=True, exist_ok=True)
    WAVE1_DIR.mkdir(parents=True, exist_ok=True)

    drive_table = f"""====================================================================
1. LIÊN KẾT GITHUB & BẢNG GOOGLE DRIVE FOLDER ID THẬT (DANANG_3D_DIGITAL_TWIN)
====================================================================
- GitHub Repository (mã nguồn, contracts, GIS, GLB nền): {gh_repo}
- Web 3D Viewer Live (GitHub Pages)                    : {gh_pages}
- Thư mục gốc `DANANG_3D_DIGITAL_TWIN`                 : `{root_id}`
- `00_STATE` (`TASK_BOARD.json`, `PROJECT_CONFIG.json`): `{tids["00_STATE"]}`
- `00_STATE/locks` (Create-Only `.lock.json`/`.released`): `{tids["00_STATE/locks"]}`
- `00_STATE/results` (Ghi `<TASK_ID>_result.json`)   : `{tids["00_STATE/results"]}`
- `01_DATA_REFS/contracts` (`GRID_CONTRACT.json`, `LANDMARKS_MASTER_REGISTRY.json`, `LOD3_PBR_HERO_CONTRACT.json`): `{tids["01_DATA_REFS/contracts"]}`
- `01_DATA_REFS/gis_tiles` (`T_*_gis_summary.json` & `_satellite.jpg`): `{tids["01_DATA_REFS/gis_tiles"]}`
- `01_DATA_REFS/research_1to1` (Ghi `<id>_spec_1to1.json`): `{tids["01_DATA_REFS/research_1to1"]}`
- `02_ASSETS_3D/landmarks/bridges`                     : `{tids["02_ASSETS_3D/landmarks/bridges"]}`
- `02_ASSETS_3D/landmarks/bana_sontra_haivan`          : `{tids["02_ASSETS_3D/landmarks/bana_sontra_haivan"]}`
- `02_ASSETS_3D/landmarks/cbd_skyscrapers`             : `{tids["02_ASSETS_3D/landmarks/cbd_skyscrapers"]}`
- `02_ASSETS_3D/landmarks/heritage_infra`              : `{tids["02_ASSETS_3D/landmarks/heritage_infra"]}`
- `02_ASSETS_3D/microblocks` (8 tiểu khu 1×1 km)       : `{tids["02_ASSETS_3D/microblocks"]}`
- `04_QA_BUILDS/contact_sheets`                        : `{tids["04_QA_BUILDS/contact_sheets"]}`
- `04_QA_BUILDS/reports`                               : `{tids["04_QA_BUILDS/reports"]}`"""

    coord_block = """====================================================================
2. HỆ TỌA ĐỘ CHUẨN & QUY TẮC KHỚP ĐỊA HÌNH 1:1 (GLTF Y-UP)
====================================================================
- Master Anchor: Vịnh Đà Nẵng `16.1050°N, 108.1500°E` (60×40 km, 24 ô 10×10 km, bước ghép 0.000 m).
- Hệ trục glTF 2.0 / Three.js: `+X` Đông, `+Y` Cao độ MSL (m), `+Z` Nam (`-Z` Bắc).
- Công thức quy đổi WGS84 <-> (X, Z) chính xác 100% có sẵn trong `GRID_CONTRACT.json` (`1LMhfFnXhaOrm7vFtD0GpqqsGeyCydqiV`).
- Tọa độ neo & `ground_y` chính xác của 16 công trình biểu tượng & 8 tiểu khu lấy từ `LANDMARKS_MASTER_REGISTRY.json` và `LOD3_PBR_HERO_CONTRACT.json`."""

    lock_protocol = """====================================================================
3. QUY TRÌNH NHẬN ĐÚNG 01 TASK & KHÓA CREATE-ONLY (CẤM RENAME/DELETE)
====================================================================
- Mỗi lượt chạy CHỈ làm **ĐÚNG 01 `<TASK_ID>`**.
- Bước 1: Đọc `TASK_BOARD.json` (`1ffq4xLhXppkay5MSgpP8BZbTEn9pgqvY`), kiểm tra danh sách file trong `00_STATE/locks` (`1uNDVlt06PaWikSRu5oD4RAo3zK0DGeL5`) và `00_STATE/results` (`1lyQVl7yyT7KkRe9biGWUyIZ6ilPCxn5a`).
- Bước 2: Chọn `<TASK_ID>` đầu tiên khớp làn được giao, `status in ("pending", "needs_rework")`, `approved_stop != true`, chưa có `<TASK_ID>_result.json` mới hơn, và chưa bị worker khác khóa trong 45 phút gần nhất (nếu có `.lock.json` mà chưa có `.released.json` < 45 phút thì BỎ QUA chọn task kế tiếp!). Lưu ý: Nếu làn ưu tiên đã hết việc hoặc đang chờ phụ thuộc, tự chuyển sang làn dự phòng hoặc kiểm tra xem task phụ thuộc `DATA_RESEARCH_1TO1` đã có spec trong `01_DATA_REFS/research_1to1` hay chưa.
- Bước 3 (Create-Only): Tạo MỚI tệp `00_STATE/locks/<TASK_ID>.lock.json` (CẤM sửa trực tiếp `TASK_BOARD.json`!):
  `{"task_id": "...", "worker_id": "<TIỀN_TỐ>_<4_hex>", "status": "locked", "started_at_utc": "..."}`"""

    qa_specs = """====================================================================
4. CHUẨN ĐẦU RA 1:1 & TỰ KIỂM ĐỊNH TRƯỚC KHI NỘP
====================================================================
A. Làn `DATA_RESEARCH_1TO1`:
   - Tìm kiếm thông tin chính xác ngoài thực địa (kích thước tổng thể dài/rộng/cao theo mét, số tầng/nhịp cầu, cao độ đỉnh, vật liệu chủ đạo, màu sắc ban ngày & đèn LED ban đêm, cấu trúc các khối kiến trúc chi tiết để dựng 3D) cho từng `target_id` trong nhóm.
   - Đọc thêm `LANDMARKS_MASTER_REGISTRY.json` + ảnh vệ tinh / GIS ô tương ứng trong `01_DATA_REFS/gis_tiles` (`1M6jD89tS0DiQckbKlwNYbCs-9f3our4b`) để khớp đúng góc xoay (bearing độ), vị trí móng và chiều rộng lòng đường/sông!
   - Xuất mỗi công trình 1 tệp JSON sạch `<landmark_id>_spec_1to1.json` vào `01_DATA_REFS/research_1to1` (`1U4e4jGiXXQneG4_sM93EcfxZHlf3evPs`).

B. Làn `LANDMARK_3D_HERO`:
   - Đọc trước `<id>_spec_1to1.json` trong `01_DATA_REFS/research_1to1` (nếu đã có; nếu chưa thì tự tra cứu thông số thực tế trước khi dựng) và thông số anchor trong `LANDMARKS_MASTER_REGISTRY.json`.
   - Dựng bằng Python (trimesh/numpy/struct/PIL trong sandbox) mô hình `.glb` glTF 2.0 PBR chi tiết 1:1: **`20.000` – `95.000` triangles**, `<= 24` Draw Calls, `<= 15 MB`, `>= 80%` `TEXCOORD_0`, nhúng ít nhất `baseColorTexture` + `normalTexture` + `metallicRoughnessTexture` (và `emissiveTexture` cho cầu/tháp có đèn đêm), Local Origin `(0,0,0)` với chân móng `min_y ∈ [-1.0, 0.0] m`, `0` NaN/Inf.
   - Kiểm tra nhị phân GLB + upload `<id>.glb` và `<id>_manifest.json` vào đúng thư mục con trong `02_ASSETS_3D/landmarks/...`.

C. Làn `TILE_LOD3_MICROBLOCK`:
   - Đọc bounds & tọa độ tiểu khu `1×1 km` trong `LOD3_PBR_HERO_CONTRACT.json` và gói GIS + ảnh vệ tinh ô cha trong `01_DATA_REFS/gis_tiles`.
   - Dựng lưới địa hình chi tiết `TERRAIN_<BLOCK_ID>` giữ tên chứa `TERRAIN`, `15.000–180.000 tris`, `<= 18` Draw Calls, `<= 18 MB`, có PBR textures và không lấn lòng đường/mặt nước; upload `<BLOCK_ID>.glb` + `<BLOCK_ID>_qa.json` vào `02_ASSETS_3D/microblocks` (`1a9CguXKubMIrMxk0nWXTKQcUZ23gnk5y`).

D. Kết thúc & Nhả khóa:
   - Upload `<TASK_ID>_result.json` (`{"task_id": "...", "worker_id": "...", "proposed_status": "ready_for_qa", "version": <task.version+1>, "deliverables": [...], "metrics": {...}, "completed_at_utc": "..."}`) vào `00_STATE/results` (`1lyQVl7yyT7KkRe9biGWUyIZ6ilPCxn5a`).
   - Tạo `<TASK_ID>.released.json` (`{"task_id": "...", "worker_id": "...", "status": "released", "released_at_utc": "..."}`) vào `00_STATE/locks` (`1uNDVlt06PaWikSRu5oD4RAo3zK0DGeL5`)."""

    master_md = f"""# MASTER WORKER PROMPT — DANANG_3D_DIGITAL_TWIN (1:1 REFINEMENT)

Dự án Bản Sao Số 3D TP. Đà Nẵng (`60 × 40 km`, `24` ô, `273.255` công trình, `95.188` cây xanh).
Mọi Worker Gemini Web tuân thủ nghiêm ngặt tài liệu này để thu thập dữ liệu thực địa và nâng cấp mô hình tiến tới chi tiết `1:1`.

{drive_table}

{coord_block}

{lock_protocol}

{qa_specs}
"""
    (PROMPTS_DIR / "MASTER_WORKER_PROMPT.md").write_text(master_md, encoding="utf-8")

    tabs = [
        {
            "tab_code": "DN01",
            "action_name": "DANANG_W1_DN01_DATA_BRIDGES_SCENIC",
            "chat_name": "[DANANG-W1-DN01] Data Research Bridges/BaNa",
            "minute": ":05",
            "schedule": "MỖI 2 TIẾNG vào phút :05 các giờ chẵn (00:05, 02:05, 04:05, 06:05, 08:05, 10:05, 12:05, 14:05, 16:05, 18:05, 20:05, 22:05)",
            "preferred_lane": "DATA_RESEARCH_1TO1",
            "fallback_lane": "LANDMARK_3D_HERO",
            "preferred_ids": ["DATA_01_BRIDGES_WATERFRONT", "DATA_02_BANA_SONTRA_HAIVAN"],
            "focus": "Thu thập hồ sơ thực địa 1:1 (kích thước mét, nhịp cầu, cao độ, góc xoay bearing, vật liệu, ảnh tham khảo, đèn đêm) cho Cầu Rồng, Cầu Trần Thị Lý, Cầu Sông Hàn, Cầu Thuận Phước, Cầu Vàng, Làng Pháp Bà Nà, Chùa Linh Ứng Sơn Trà, Hải Vân Quan.",
            "file": "TAB_DN01_DATA_RESEARCH.txt",
        },
        {
            "tab_code": "DN02",
            "action_name": "DANANG_W1_DN02_DATA_CBD_HERITAGE",
            "chat_name": "[DANANG-W1-DN02] Data Research CBD/Heritage",
            "minute": ":15",
            "schedule": "MỖI 2 TIẾNG vào phút :15 các giờ chẵn (00:15, 02:15, 04:15, 06:15, 08:15, 10:15, 12:15, 14:15, 16:15, 18:15, 20:15, 22:15)",
            "preferred_lane": "DATA_RESEARCH_1TO1",
            "fallback_lane": "LANDMARK_3D_HERO",
            "preferred_ids": ["DATA_03_CBD_TOWERS_COAST", "DATA_04_HERITAGE_AVIATION_PORT"],
            "focus": "Thu thập hồ sơ kiến trúc & kích thước 1:1 cho TTHC Trái Bắp, Tổ hợp Wyndham Soleil Mỹ Khê, Novotel Danang, Sun Wheel Asia Park, Ngũ Hành Sơn, Sân bay Quốc tế Đà Nẵng, Bảo tàng Chăm – Nhà thờ Con Gà, Cảng Tiên Sa & Hải đăng Sơn Trà.",
            "file": "TAB_DN02_DATA_RESEARCH.txt",
        },
        {
            "tab_code": "DN03",
            "action_name": "DANANG_W1_DN03_HERO_BRIDGES_BANA",
            "chat_name": "[DANANG-W1-DN03] Hero 1:1 Bridges & BaNa",
            "minute": ":25",
            "schedule": "MỖI 2 TIẾNG vào phút :25 các giờ chẵn (00:25, 02:25, 04:25, 06:25, 08:25, 10:25, 12:25, 14:25, 16:25, 18:25, 20:25, 22:25)",
            "preferred_lane": "LANDMARK_3D_HERO",
            "fallback_lane": "TILE_LOD3_MICROBLOCK",
            "preferred_ids": ["HERO_1TO1_CAU_RONG", "HERO_1TO1_CAU_TRAN_THI_LY", "HERO_1TO1_CAU_SONG_HAN", "HERO_1TO1_CAU_THUAN_PHUOC", "HERO_1TO1_CAU_VANG_BANA", "HERO_1TO1_LANG_PHAP_BANA", "HERO_1TO1_CHUA_LINH_UNG_SON_TRA", "HERO_1TO1_HAI_VAN_QUAN"],
            "focus": "Ưu tiên dựng mô hình GLB PBR 1:1 nhóm Cầu Sông Hàn (Rồng, Trần Thị Lý, Sông Hàn, Thuận Phước) & Vùng núi di sản (Cầu Vàng, Làng Pháp Bà Nà, Chùa Linh Ứng 67m Sơn Trà, Hải Vân Quan).",
            "file": "TAB_DN03_LANDMARK_BRIDGES_BANA.txt",
        },
        {
            "tab_code": "DN04",
            "action_name": "DANANG_W1_DN04_HERO_CBD_HERITAGE",
            "chat_name": "[DANANG-W1-DN04] Hero 1:1 Towers & Heritage",
            "minute": ":35",
            "schedule": "MỖI 2 TIẾNG vào phút :35 các giờ chẵn (00:35, 02:35, 04:35, 06:35, 08:35, 10:35, 12:35, 14:35, 16:35, 18:35, 20:35, 22:35)",
            "preferred_lane": "LANDMARK_3D_HERO",
            "fallback_lane": "TILE_LOD3_MICROBLOCK",
            "preferred_ids": ["HERO_1TO1_TRUNG_TAM_HANH_CHINH_DANANG", "HERO_1TO1_WYNDHAM_SOLEIL_MY_KHE", "HERO_1TO1_NOVOTEL_HAN_RIVER", "HERO_1TO1_SUN_WHEEL_ASIA_PARK", "HERO_1TO1_NGU_HANH_SON_THUY_SON", "HERO_1TO1_SAN_BAY_QUOC_TE_DANANG", "HERO_1TO1_BAO_TANG_CHAM_NHA_THO_CON_GA", "HERO_1TO1_CANG_TIEN_SA_HAI_DANG_SON_TRA"],
            "focus": "Ưu tiên dựng mô hình GLB PBR 1:1 nhóm Cao ốc Sông Hàn/Mỹ Khê (Trái Bắp 166.8m, Wyndham Soleil, Novotel) & Di sản/Hạ tầng (Sun Wheel, Ngũ Hành Sơn, Sân bay, Bảo tàng Chăm – Nhà thờ Con Gà, Cảng Tiên Sa).",
            "file": "TAB_DN04_LANDMARK_SKYLINE_HERITAGE.txt",
        },
        {
            "tab_code": "DN05",
            "action_name": "DANANG_W1_DN05_MICROBLOCK_URBAN",
            "chat_name": "[DANANG-W1-DN05] Microblock 1:1 Urban",
            "minute": ":45",
            "schedule": "MỖI 2 TIẾNG vào phút :45 các giờ chẵn (00:45, 02:45, 04:45, 06:45, 08:45, 10:45, 12:45, 14:45, 16:45, 18:45, 20:45, 22:45)",
            "preferred_lane": "TILE_LOD3_MICROBLOCK",
            "fallback_lane": "LANDMARK_3D_HERO",
            "preferred_ids": ["MICRO_1TO1_MB_DN_BACH_DANG", "MICRO_1TO1_MB_DN_HAI_CHAU_CBD", "MICRO_1TO1_MB_DN_MY_KHE", "MICRO_1TO1_MB_DN_NGUYEN_TAT_THANH"],
            "focus": "Nâng cấp chi tiết 1:1 các tiểu khu đô thị 1×1 km: Trục Bạch Đằng – Trần Phú, Hải Châu CBD, Biển Mỹ Khê – Phạm Văn Đồng, và Vịnh Nguyễn Tất Thành.",
            "file": "TAB_DN05_MICROBLOCK_URBAN.txt",
        },
        {
            "tab_code": "DN06",
            "action_name": "DANANG_W1_DN06_MICROBLOCK_SCENIC",
            "chat_name": "[DANANG-W1-DN06] Microblock 1:1 Scenic",
            "minute": ":55",
            "schedule": "MỖI 2 TIẾNG vào phút :55 các giờ chẵn (00:55, 02:55, 04:55, 06:55, 08:55, 10:55, 12:55, 14:55, 16:55, 18:55, 20:55, 22:55)",
            "preferred_lane": "TILE_LOD3_MICROBLOCK",
            "fallback_lane": "LANDMARK_3D_HERO",
            "preferred_ids": ["MICRO_1TO1_MB_DN_SON_TRA_CHUA", "MICRO_1TO1_MB_DN_BANA_PEAK", "MICRO_1TO1_MB_DN_HAI_VAN_PASS", "MICRO_1TO1_MB_DN_NGU_HANH_SON"],
            "focus": "Nâng cấp chi tiết địa hình & kiến trúc cảnh quan 1:1 cho Sơn Trà – Chùa Linh Ứng, Đỉnh Bà Nà – Làng Pháp, Đèo Hải Vân – Hải Vân Quan, và Ngũ Hành Sơn.",
            "file": "TAB_DN06_MICROBLOCK_SCENIC.txt",
        },
    ]

    for t in tabs:
        code = t["tab_code"].lower()
        pref_list = ", ".join(t["preferred_ids"])
        prompt = f"""THIẾT LẬP LỊCH CHẠY TỰ ĐỘNG (SCHEDULED ACTION — {t['action_name']}):
- Tạo Scheduled Action tên `{t['action_name']}` chạy lặp lại {t['schedule']}.
- ĐỊNH DANH WORKER CỐ ĐỊNH TIỀN TỐ: `{code}_<4_hex_ngau_nhien>`
- LÀN ƯU TIÊN SỐ 1 (`PREFERRED_LANE`): `{t['preferred_lane']}`
- DANH SÁCH TASK ƯU TIÊN ĐẦU TIÊN: [{pref_list}]
- LÀN DỰ PHÒNG (`FALLBACK_LANE`): `{t['fallback_lane']}` (chỉ chuyển sang khi làn ưu tiên đã hết việc pending hoặc tất cả task ưu tiên đang bị khóa).
- TRỌNG TÂM NHIỆM VỤ: {t['focus']}

VAI TRÒ: Kỹ sư Nghiên cứu GIS/Kiến trúc 1:1 & Technical Artist 3D (Chế độ TỰ CHỦ 100% — KHÔNG hỏi lại giữa chừng).
DỰ ÁN: DANANG_3D_DIGITAL_TWIN — NÂNG CẤP MÔ HÌNH ĐÀ NẴNG 2.400 KM² TIẾN TỚI CHI TIẾT 1:1 VỚI THỰC TẾ.

{drive_table}

{coord_block}

{lock_protocol}

{qa_specs}

THỰC THI NGAY LƯỢT ĐẦU TIÊN:
1. Thiết lập Scheduled Action `{t['action_name']}` ({t['schedule']}) — nếu tài khoản đã đạt giới hạn tối đa Scheduled Actions thì bỏ qua tạo lịch và thực thi trực tiếp ngay lượt này.
2. Truy cập Google Drive (`1ffq4xLhXppkay5MSgpP8BZbTEn9pgqvY` & `1uNDVlt06PaWikSRu5oD4RAo3zK0DGeL5`), nhận đúng 01 TASK_ID khả dụng theo danh sách ưu tiên, tạo `.lock.json`, hoàn thành sản phẩm đạt chuẩn 1:1 và nộp `_result.json` + `.released.json` đầy đủ."""
        (WAVE1_DIR / t["file"]).write_text(prompt, encoding="utf-8")

    manifest = {
        "schema_version": "1.0.0-danang-wave1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "project_name": "DANANG_3D_DIGITAL_TWIN",
        "github_repo": gh_repo,
        "github_pages": gh_pages,
        "drive_root_id": root_id,
        "target_email": "ai.swavietnam@gmail.com",
        "tabs": tabs,
    }
    (WAVE1_DIR / "DANANG_DISPATCH_MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"GENERATED_PROMPTS_OK: {len(tabs)} tabs under {WAVE1_DIR}")


if __name__ == "__main__":
    main()
