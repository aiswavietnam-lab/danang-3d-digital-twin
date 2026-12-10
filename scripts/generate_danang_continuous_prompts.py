# -*- coding: utf-8 -*-
"""
Sinh MASTER_WORKER_PROMPT.md (v4.1 Continuous Loop) và 14 file prompt chạy lặp liên tục
tại 00_STATE/prompts/wave4_continuous/ cho 2 tài khoản Ultra còn slot:
- phiet.gemini@gmail.com (Default):   DN_LOOP_01..DN_LOOP_10 (giờ chẵn :02..:56)
- swavietnam2024@gmail.com (Profile 42): DN_LOOP_11..DN_LOOP_14 (giờ lẻ  :10..:55)

Đặc điểm cốt lõi:
1. Bỏ khóa cứng 1 task_id duy nhất -> Tự chọn task pending/needs_rework kế tiếp.
2. Khi hết 70/70 task trên TASK_BOARD.json -> Tự chuyển Pha 2 Tinh chỉnh & QA 1:1 liên tục.
3. Không có nhánh thoát bỏ qua đặt lịch -> Bắt buộc duy trì Scheduled Action lặp mỗi 2 tiếng.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_DIR = Path(r"D:\MAA\DANANG_TERRAIN_3D\danang-3d-digital-twin")
DRIVE_PROJ = Path(r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\DANANG_3D_DIGITAL_TWIN")
PROMPTS_ROOT = DRIVE_PROJ / "00_STATE" / "prompts"
WAVE4_DIR = PROMPTS_ROOT / "wave4_continuous"

LAT0 = 16.1050
LON0 = 108.1500
R_EARTH = 6378137.0
COS_LAT0 = max(0.15, math.cos(math.radians(LAT0)))
MX0 = R_EARTH * math.radians(LON0)
MY0 = R_EARTH * math.log(math.tan(math.pi / 4.0 + math.radians(LAT0) / 2.0))


def build_header_common(cfg: Dict[str, Any]) -> str:
    tids = cfg["drive"]["tier_folder_ids"]
    root_id = cfg["drive"]["project_folder_id"]
    gh_repo = cfg["github_repo"]
    gh_pages = cfg["github_pages"]
    return f"""====================================================================
LIÊN KẾT DỰ ÁN & BẢNG GOOGLE DRIVE FOLDER ID THẬT (DANANG_3D_DIGITAL_TWIN)
====================================================================
- GitHub Repository (mã nguồn, contracts, GIS, GLB nền): {gh_repo}
- Web 3D Viewer Live (GitHub Pages)                    : {gh_pages}
- Thư mục gốc `DANANG_3D_DIGITAL_TWIN`                 : `{root_id}`
- `00_STATE` (`TASK_BOARD.json`, `PROJECT_CONFIG.json`): `{tids["00_STATE"]}`
- `00_STATE/locks` (Create-Only `.lock.json`/`.released.json`): `{tids["00_STATE/locks"]}`
- `00_STATE/results` (Ghi `<TASK_ID>_result.json`)   : `{tids["00_STATE/results"]}`
- `01_DATA_REFS/contracts` (`GRID_CONTRACT.json`, `LANDMARKS_MASTER_REGISTRY.json`, `LOD3_PBR_HERO_CONTRACT.json`): `{tids["01_DATA_REFS/contracts"]}`
- `01_DATA_REFS/gis_tiles` (`T_*_gis_summary.json` & `_satellite.jpg`): `{tids["01_DATA_REFS/gis_tiles"]}`
- `01_DATA_REFS/research_1to1` (Ghi `<id>_spec_1to1.json`): `{tids["01_DATA_REFS/research_1to1"]}`
- `02_ASSETS_3D/landmarks/bridges`                     : `{tids["02_ASSETS_3D/landmarks/bridges"]}`
- `02_ASSETS_3D/landmarks/bana_sontra_haivan`          : `{tids["02_ASSETS_3D/landmarks/bana_sontra_haivan"]}`
- `02_ASSETS_3D/landmarks/cbd_skyscrapers`             : `{tids["02_ASSETS_3D/landmarks/cbd_skyscrapers"]}`
- `02_ASSETS_3D/landmarks/heritage_infra`              : `{tids["02_ASSETS_3D/landmarks/heritage_infra"]}`
- `02_ASSETS_3D/microblocks` (22 tiểu khu 1×1 km)      : `{tids["02_ASSETS_3D/microblocks"]}`
- `04_QA_BUILDS/contact_sheets`                        : `{tids["04_QA_BUILDS/contact_sheets"]}`
- `04_QA_BUILDS/reports` (Ghi báo cáo nâng cấp Pha 2)  : `{tids["04_QA_BUILDS/reports"]}`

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
(CẤM tự chế tên ô kiểu T_Cxx_Ryy; chỉ dùng chuẩn `T_E01_N00`, `T_E01_S01`, `T_W02_S01`, `T_E00_N01`... Toàn bộ tọa độ neo gốc & `ground_y` lấy trong `LANDMARKS_MASTER_REGISTRY.json` & `LOD3_PBR_HERO_CONTRACT.json` tại `01_DATA_REFS/contracts` `{tids["01_DATA_REFS/contracts"]}`.)"""


def build_autonomous_loop_protocol(tids: Dict[str, str], scan_reverse: bool = False) -> str:
    scan_note = (
        "Quét theo thứ tự **từ cuối danh sách trở lên** để tránh đụng hàng với các worker đầu danh sách."
        if scan_reverse
        else "Quét theo thứ tự ưu tiên từ trên xuống."
    )
    return f"""====================================================================
QUY TRÌNH VÒNG LẶP TỰ CHỦ LIÊN TỤC (MỖI LƯỢT CHẠY CHỌN ĐÚNG 01 VIỆC)
====================================================================
CẤM khóa cứng vào 1 nhiệm vụ đã hoàn thành! Mỗi khi lịch chạy lặp được kích hoạt, BẮT BUỘC thực hiện đúng 5 bước sau (TỰ CHỦ 100%, KHÔNG dừng hỏi lại):

1. **ĐỌC TRẠNG THÁI HÀNG ĐỢI TRỰC TIẾP TỪ DRIVE (`00_STATE`):**
   - Đọc `TASK_BOARD.json` (`{tids["00_STATE"]}`), liệt kê toàn bộ tệp trong `00_STATE/locks` (`{tids["00_STATE/locks"]}`) và `00_STATE/results` (`{tids["00_STATE/results"]}`).
   - Một `TASK_ID` trên `TASK_BOARD.json` chỉ được coi là **còn việc & khả dụng** khi thỏa TẤT CẢ các điều kiện:
     a) `status in ("pending", "needs_rework")` và `approved_stop != true`.
     b) Với `status == "pending"`: CHƯA có `<TASK_ID>_result.json` trong `00_STATE/results` (nếu đã có file kết quả thì BỎ QUA ngay). Với `status == "needs_rework"`: chỉ làm nếu chưa có `<TASK_ID>_result.json` có `version > task.version`.
     c) Chưa có `<TASK_ID>.lock.json` đang hoạt động (tức chưa có `.lock.json`, HOẶC đã có `<TASK_ID>.released.json` mới hơn `.lock.json`, HOẶC `.lock.json` đã quá `45 phút` kể từ `started_at_utc`).

2. **CHỌN ĐÚNG 01 VIỆC THEO 3 TẦNG ƯU TIÊN (BẢO ĐẢM LUÔN CÓ VIỆC ĐỂ LÀM):**
   - **Tầng 1 (`PRIORITY_QUEUE`):** Chọn nhiệm vụ khả dụng đầu tiên trong danh sách ưu tiên riêng của lịch này.
   - **Tầng 2 (`FALLBACK_RULE` Pha 1):** Nếu toàn bộ `PRIORITY_QUEUE` đã xong hoặc đang bị worker khác khóa, chọn tiếp nhiệm vụ khả dụng đầu tiên trong `PREFERRED_LANE`; nếu làn ưu tiên cũng đã hết việc, lấy tiếp bất kỳ nhiệm vụ khả dụng nào còn lại trên toàn bộ `TASK_BOARD.json` (`DATA_RESEARCH_1TO1` / `LANDMARK_3D_HERO` / `TILE_LOD3_MICROBLOCK`). {scan_note}
   - **Tầng 3 (PHA 2 — TINH CHỈNH & KIỂM ĐỊNH 1:1 LIÊN TỤC SAU KHI HOÀN TẤT `70/70` TASK):**
     - Khi toàn bộ `70/70` nhiệm vụ trên `TASK_BOARD.json` đều đã có `_result.json` (0 còn task `pending`/`needs_rework`), **TUYỆT ĐỐI KHÔNG dừng lịch hay báo kết thúc dự án!**
     - Tự động quét `02_ASSETS_3D/landmarks/*` + `02_ASSETS_3D/microblocks` và `04_QA_BUILDS/reports` (`{tids["04_QA_BUILDS/reports"]}`): chọn 01 công trình hoặc tiểu khu **chưa có báo cáo nâng cấp `v2`** (hoặc nếu tất cả đã đạt `v2` thì nâng cấp mục có version thấp nhất lên `v3+`), chưa bị khóa bởi `REFINE_<ASSET_ID>_v<N>.lock.json` (< 45 phút).
     - Thực hiện kiểm định & nâng cấp triệt để chuẩn `1:1`: đối chiếu ảnh/thông số thực tế ngoài đời từ Web + `research_1to1`, sửa lỗi Z-fighting, khe hở/lơ lửng chân móng trên DEM, pháp tuyến ngược, bổ sung chi tiết kiến trúc đặc trưng, tối ưu texture PBR (`baseColor`/`normal`/`metallicRoughness`/`emissive`), giữ `<= 24` draw calls (`<= 15 MB` landmark / `<= 18 MB` microblock), ghi đè/nâng cấp `<ASSET_ID>.glb` + `<ASSET_ID>_manifest.json` (hoặc `_qa.json`), xuất báo cáo `04_QA_BUILDS/reports/REFINE_<ASSET_ID>_v<N>_report.json`.

3. **KHÓA CREATE-ONLY (CẤM SỬA TRỰC TIẾP `TASK_BOARD.json`):**
   - Trước khi bắt đầu dựng, tạo MỚI 01 tệp khóa `00_STATE/locks/<JOB_ID>.lock.json` (trong đó `<JOB_ID>` là `<TASK_ID>` ở Pha 1, hoặc `REFINE_<ASSET_ID>_v<N>` ở Pha 2) với nội dung JSON:
     `{{"job_id": "<JOB_ID>", "task_id": "<TASK_ID_OR_REFINE>", "worker_id": "<WORKER_ID>", "account": "<EMAIL>", "phase": "<PHASE_1_OR_2>", "status": "locked", "ttl_minutes": 45, "started_at_utc": "<ISO_UTC>"}}`

4. **CHUẨN ĐẦU RA 1:1 THEO TỪNG LÀN:**
   - **`DATA_RESEARCH_1TO1`:** Tìm kiếm Web thông số thực tế ngoài đời (kích thước dài/rộng/cao theo mét, số tầng/nhịp cầu, góc xoay bearing độ, màu hex vật liệu ban ngày, hệ thống đèn đêm, mốc WGS84, ảnh/tài liệu đối chứng), đối chiếu thêm `LANDMARKS_MASTER_REGISTRY.json` & ảnh vệ tinh trong `01_DATA_REFS/gis_tiles` (`{tids["01_DATA_REFS/gis_tiles"]}`), xuất đủ `<target_id>_spec_1to1.json` vào `01_DATA_REFS/research_1to1` (`{tids["01_DATA_REFS/research_1to1"]}`).
   - **`LANDMARK_3D_HERO`:** Đọc `<id>_spec_1to1.json` trong `01_DATA_REFS/research_1to1` (nếu chưa có thì tự tra cứu Web thông số thật trước khi dựng) và thông số anchor trong `LANDMARKS_MASTER_REGISTRY.json`. Dùng Python (`trimesh`/`numpy`/`PIL`/`struct`) dựng `.glb` glTF 2.0 PBR đạt **`20.000`–`95.000` tris**, `<= 24` draw calls, `<= 15 MB`, `>= 80%` `TEXCOORD_0`, nhúng đủ `baseColorTexture` + `normalTexture` + `metallicRoughnessTexture` (+ `emissiveTexture` cho cầu/tháp có đèn đêm), Local Origin `(0,0,0)`, chân móng `min_y ∈ [-1.0, 0.0] m`, `0` NaN/Inf. Kiểm tra nhị phân GLB + upload `<id>.glb` và `<id>_manifest.json` vào đúng thư mục đích trong `02_ASSETS_3D/landmarks/...`.
   - **`TILE_LOD3_MICROBLOCK`:** Đọc bounds & tọa độ trong `LOD3_PBR_HERO_CONTRACT.json` + GIS/ảnh vệ tinh ô cha trong `01_DATA_REFS/gis_tiles`. Dựng tiểu khu `1×1 km` chi tiết `1:1`, mesh địa hình BẮT BUỘC giữ tên chứa `TERRAIN` (`TERRAIN_<BLOCK_ID>`), `15.000`–`180.000` tris, `<= 18` draw calls, `<= 18 MB`, có PBR textures, không lấn lòng đường/mặt nước; upload `<BLOCK_ID>.glb` + `<BLOCK_ID>_qa.json` vào `02_ASSETS_3D/microblocks` (`{tids["02_ASSETS_3D/microblocks"]}`).

5. **NỘP KẾT QUẢ, NHẢ KHÓA & GIỮ LỊCH CHẠY LẶP:**
   - Pha 1: Upload `00_STATE/results/<TASK_ID>_result.json` (`{{"schema_version": "1.0.0", "project_name": "DANANG_3D_DIGITAL_TWIN", "task_id": "<TASK_ID>", "worker_id": "<WORKER_ID>", "account": "<EMAIL>", "version": <max(1, task.version + 1)>, "proposed_status": "ready_for_qa", "deliverables": [...], "qa_checks": {{"utf8_clean": true, "zero_nan_inf": true}}, "finished_at_utc": "<ISO_UTC>"}}`) và tạo `00_STATE/locks/<TASK_ID>.released.json`.
   - Pha 2: Tạo `00_STATE/locks/REFINE_<ASSET_ID>_v<N>.released.json` kèm báo cáo nâng cấp tại `04_QA_BUILDS/reports/REFINE_<ASSET_ID>_v<N>_report.json`.
   - **CAM KẾT VÒNG LẶP:** Sau khi hoàn thành 01 việc trong lượt này, **GIỮ NGUYÊN lịch chạy lặp định kỳ (`Active`)** để sau mỗi 2 tiếng tự thức dậy rút tiếp việc kế tiếp trên `TASK_BOARD.json` hoặc tiếp tục Pha 2 Tinh chỉnh `1:1`. Tuyệt đối không xóa/tắt lịch hay coi toàn dự án đã kết thúc."""


def build_anchor_block(
    task_ids: List[str],
    task_by_id: Dict[str, Any],
    lm_by_id: Dict[str, Any],
    mb_by_id: Dict[str, Any],
) -> str:
    lines: List[str] = []
    seen_lm = set()
    seen_mb = set()
    for tid in task_ids:
        t = task_by_id.get(tid)
        if not t:
            continue
        lane = t["lane"]
        if lane == "LANDMARK_3D_HERO":
            lid = t.get("target_id", "")
            if lid in lm_by_id and lid not in seen_lm:
                seen_lm.add(lid)
                l = lm_by_id[lid]
                lines.append(
                    f"- `{tid}` -> Landmark `{l['id']}` ({l['name']}): tile=`{l['tile_id']}`, WGS84=({l['lat']}, {l['lon']}), glTF `(x={l['x']}, ground_y={l['ground_y']}, z={l['z']})`, cao `{l['height_m']}m`, mặt bằng `{l['span_m']}`, đích Drive `{l['target_drive_subfolder']}`"
                )
        elif lane == "TILE_LOD3_MICROBLOCK":
            bid = t.get("block_id", "")
            if bid in mb_by_id and bid not in seen_mb:
                seen_mb.add(bid)
                m = mb_by_id[bid]
                lines.append(
                    f"- `{tid}` -> Microblock `{m['block_id']}` ({m['title']}): tile cha=`{m['parent_tile_id']}`, tâm `({m['center_x']}, {m['ground_y']}, {m['center_z']})`, bounds=`{m['bounds']}`"
                )
        else:
            sub_refs = []
            for ref_id in t.get("target_ids", []):
                if ref_id in lm_by_id:
                    l = lm_by_id[ref_id]
                    sub_refs.append(f"{l['id']} (tile={l['tile_id']}, WGS84=({l['lat']},{l['lon']}), glTF=({l['x']},{l['ground_y']},{l['z']}))")
                else:
                    sub_refs.append(ref_id)
            lines.append(f"- `{tid}`: " + "; ".join(sub_refs))
    if not lines:
        lines.append("- Tra cứu trực tiếp toàn bộ tọa độ neo & `ground_y` chuẩn trong `LANDMARKS_MASTER_REGISTRY.json` và `LOD3_PBR_HERO_CONTRACT.json` tại `01_DATA_REFS/contracts`.")
    return "\n".join(lines)


def main() -> None:
    cfg = json.loads((DRIVE_PROJ / "00_STATE" / "PROJECT_CONFIG.json").read_text(encoding="utf-8"))
    tb = json.loads((DRIVE_PROJ / "00_STATE" / "TASK_BOARD.json").read_text(encoding="utf-8"))
    reg = json.loads((REPO_DIR / "state" / "contracts" / "LANDMARKS_MASTER_REGISTRY.json").read_text(encoding="utf-8"))
    wi = json.loads((REPO_DIR / "api" / "world-index.json").read_text(encoding="utf-8"))

    task_by_id = {t["task_id"]: t for t in tb["tasks"]}
    lm_by_id = {l["id"]: l for l in reg["landmarks"]}
    mb_by_id = {m["block_id"]: m for m in wi["microblocks"]}
    tids = cfg["drive"]["tier_folder_ids"]

    header_common = build_header_common(cfg)
    loop_fwd = build_autonomous_loop_protocol(tids, scan_reverse=False)
    loop_rev = build_autonomous_loop_protocol(tids, scan_reverse=True)

    PROMPTS_ROOT.mkdir(parents=True, exist_ok=True)
    WAVE4_DIR.mkdir(parents=True, exist_ok=True)

    # Xóa sạch các tệp TAB_DN_LOOP_*.txt cũ trước khi sinh mới 14 tệp
    for old_f in WAVE4_DIR.glob("TAB_DN_LOOP_*.txt"):
        old_f.unlink()

    master_md = f"""# MASTER WORKER PROMPT v4.1 — DANANG_3D_DIGITAL_TWIN (VÒNG LẶP LIÊN TỤC 1:1)

Dự án Bản Sao Số 3D TP. Đà Nẵng (`60 × 40 km`, `24` ô, `273.255` công trình, `95.188` cây xanh).
Mọi Scheduled Action chạy lặp định kỳ tuân thủ quy tắc tự rút việc tiếp theo từ `TASK_BOARD.json` (`00_STATE`) và tự động chuyển sang Pha 2 Tinh chỉnh `1:1` sau khi hết `70/70` nhiệm vụ — KHÔNG khóa cứng 1 task duy nhất, KHÔNG tắt lịch sau lượt 1.

{header_common}

{loop_fwd}
"""
    (PROMPTS_ROOT / "MASTER_WORKER_PROMPT.md").write_text(master_md, encoding="utf-8")

    specs: List[Dict[str, Any]] = [
        # --- phiet.gemini@gmail.com (Default): 10 lịch chính giờ chẵn :02..:56 ---
        {
            "tab_code": "DN_LOOP_01",
            "target_email": "phiet.gemini@gmail.com",
            "profile_dir": "Default",
            "action_name": "DANANG_W4_LOOP_01",
            "short_title": "Đà Nẵng 3D — Vòng lặp 01 (Data Cầu/Cảnh quan)",
            "minute_str": ":02 các giờ chẵn (00:02, 02:02, 04:02, 06:02, 08:02, 10:02, 12:02, 14:02, 16:02, 18:02, 20:02, 22:02)",
            "preferred_lane": "DATA_RESEARCH_1TO1",
            "fallback_lanes": ["LANDMARK_3D_HERO", "TILE_LOD3_MICROBLOCK", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["DATA_01_BRIDGES_WATERFRONT", "DATA_02_BANA_SONTRA_HAIVAN", "DATA_03_CBD_TOWERS_COAST"],
            "focus": "Thu thập hồ sơ thực địa 1:1 cho hệ thống cầu Sông Hàn, Bà Nà, Sơn Trà, Hải Vân, CBD rồi tự chuyển tiếp sang nhiệm vụ pending bất kỳ và Pha 2 Tinh chỉnh 1:1.",
        },
        {
            "tab_code": "DN_LOOP_02",
            "target_email": "phiet.gemini@gmail.com",
            "profile_dir": "Default",
            "action_name": "DANANG_W4_LOOP_02",
            "short_title": "Đà Nẵng 3D — Vòng lặp 02 (Data Di sản/Hạ tầng)",
            "minute_str": ":08 các giờ chẵn (00:08, 02:08, 04:08, 06:08, 08:08, 10:08, 12:08, 14:08, 16:08, 18:08, 20:08, 22:08)",
            "preferred_lane": "DATA_RESEARCH_1TO1",
            "fallback_lanes": ["LANDMARK_3D_HERO", "TILE_LOD3_MICROBLOCK", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["DATA_04_HERITAGE_AVIATION_PORT", "DATA_05_SONTRA_RESORTS_BEACHES", "DATA_06_LIENCHIEU_HOAXUAN_HERITAGE"],
            "focus": "Thu thập hồ sơ thực địa 1:1 cho Sân bay, Cảng Tiên Sa/Liên Chiểu, Ngũ Hành Sơn, dải biển Mỹ Khê – Non Nước, Hòa Xuân rồi tự động tiếp quản các nhiệm vụ kế tiếp.",
        },
        {
            "tab_code": "DN_LOOP_03",
            "target_email": "phiet.gemini@gmail.com",
            "profile_dir": "Default",
            "action_name": "DANANG_W4_LOOP_03",
            "short_title": "Đà Nẵng 3D — Vòng lặp 03 (Hero Cầu & Bà Nà)",
            "minute_str": ":14 các giờ chẵn (00:14, 02:14, 04:14, 06:14, 08:14, 10:14, 12:14, 14:14, 16:14, 18:14, 20:14, 22:14)",
            "preferred_lane": "LANDMARK_3D_HERO",
            "fallback_lanes": ["TILE_LOD3_MICROBLOCK", "DATA_RESEARCH_1TO1", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["HERO_1TO1_CAU_THUAN_PHUOC", "HERO_1TO1_CAU_NGUYEN_VAN_TROI", "HERO_1TO1_LANG_PHAP_BANA", "HERO_1TO1_CAP_TREO_BANA", "HERO_1TO1_LAU_DAI_MAT_TRANG_BANA"],
            "focus": "Dựng GLB PBR 1:1 Cầu Thuận Phước, Cầu Nguyễn Văn Trỗi, Làng Pháp, Cáp treo và Lâu đài Mặt Trăng Bà Nà rồi tự động chạy lặp sang toàn bộ task còn lại.",
        },
        {
            "tab_code": "DN_LOOP_04",
            "target_email": "phiet.gemini@gmail.com",
            "profile_dir": "Default",
            "action_name": "DANANG_W4_LOOP_04",
            "short_title": "Đà Nẵng 3D — Vòng lặp 04 (Hero Sơn Trà/Di sản)",
            "minute_str": ":20 các giờ chẵn (00:20, 02:20, 04:20, 06:20, 08:20, 10:20, 12:20, 14:20, 16:20, 18:20, 20:20, 22:20)",
            "preferred_lane": "LANDMARK_3D_HERO",
            "fallback_lanes": ["TILE_LOD3_MICROBLOCK", "DATA_RESEARCH_1TO1", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["HERO_1TO1_CHUA_LINH_UNG_SON_TRA", "HERO_1TO1_HAI_VAN_QUAN", "HERO_1TO1_NGU_HANH_SON_THUY_SON", "HERO_1TO1_BAO_TANG_CHAM_NHA_THO_CON_GA", "HERO_1TO1_THANH_DIEN_HAI_CHO_HAN"],
            "focus": "Dựng GLB PBR 1:1 Chùa Linh Ứng 67m, Hải Vân Quan, Thủy Sơn Ngũ Hành Sơn, Bảo tàng Chăm – Nhà thờ Con Gà, Thành Điện Hải – Chợ Hàn rồi tiếp tục vòng lặp.",
        },
        {
            "tab_code": "DN_LOOP_05",
            "target_email": "phiet.gemini@gmail.com",
            "profile_dir": "Default",
            "action_name": "DANANG_W4_LOOP_05",
            "short_title": "Đà Nẵng 3D — Vòng lặp 05 (Hero Cao ốc CBD)",
            "minute_str": ":26 các giờ chẵn (00:26, 02:26, 04:26, 06:26, 08:26, 10:26, 12:26, 14:26, 16:26, 18:26, 20:26, 22:26)",
            "preferred_lane": "LANDMARK_3D_HERO",
            "fallback_lanes": ["TILE_LOD3_MICROBLOCK", "DATA_RESEARCH_1TO1", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["HERO_1TO1_TRUNG_TAM_HANH_CHINH_DANANG", "HERO_1TO1_WYNDHAM_SOLEIL_MY_KHE", "HERO_1TO1_NOVOTEL_HAN_RIVER", "HERO_1TO1_M_LANDMARK_TIMES_SQUARE"],
            "focus": "Dựng GLB PBR 1:1 Tòa Trái Bắp 166.8m, Tổ hợp 4 tháp Wyndham Soleil, Novotel Han River, M Landmark Bạch Đằng rồi tự rút task pending kế tiếp.",
        },
        {
            "tab_code": "DN_LOOP_06",
            "target_email": "phiet.gemini@gmail.com",
            "profile_dir": "Default",
            "action_name": "DANANG_W4_LOOP_06",
            "short_title": "Đà Nẵng 3D — Vòng lặp 06 (Hero Hạ tầng/Cảng)",
            "minute_str": ":32 các giờ chẵn (00:32, 02:32, 04:32, 06:32, 08:32, 10:32, 12:32, 14:32, 16:32, 18:32, 20:32, 22:32)",
            "preferred_lane": "LANDMARK_3D_HERO",
            "fallback_lanes": ["TILE_LOD3_MICROBLOCK", "DATA_RESEARCH_1TO1", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["HERO_1TO1_SUN_WHEEL_ASIA_PARK", "HERO_1TO1_SAN_BAY_QUOC_TE_DANANG", "HERO_1TO1_CANG_TIEN_SA_HAI_DANG_SON_TRA", "HERO_1TO1_CANG_LIEN_CHIEU"],
            "focus": "Dựng GLB PBR 1:1 Sun Wheel 115m, Sân bay Quốc tế Đà Nẵng, Cảng Tiên Sa & Hải đăng Sơn Trà, Cảng nước sâu Liên Chiểu rồi tự tiếp tục vòng lặp.",
        },
        {
            "tab_code": "DN_LOOP_07",
            "target_email": "phiet.gemini@gmail.com",
            "profile_dir": "Default",
            "action_name": "DANANG_W4_LOOP_07",
            "short_title": "Đà Nẵng 3D — Vòng lặp 07 (Tổng hợp Hero còn lại)",
            "minute_str": ":38 các giờ chẵn (00:38, 02:38, 04:38, 06:38, 08:38, 10:38, 12:38, 14:38, 16:38, 18:38, 20:38, 22:38)",
            "preferred_lane": "LANDMARK_3D_HERO",
            "fallback_lanes": ["TILE_LOD3_MICROBLOCK", "DATA_RESEARCH_1TO1", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["HERO_1TO1_CAU_THUAN_PHUOC", "HERO_1TO1_SAN_BAY_QUOC_TE_DANANG", "HERO_1TO1_LANG_PHAP_BANA", "HERO_1TO1_WYNDHAM_SOLEIL_MY_KHE", "HERO_1TO1_CANG_LIEN_CHIEU"],
            "focus": "Quét toàn bộ các mục LANDMARK_3D_HERO còn pending/needs_rework trên TASK_BOARD.json, sau đó sang tiểu khu và Pha 2 Tinh chỉnh 1:1.",
        },
        {
            "tab_code": "DN_LOOP_08",
            "target_email": "phiet.gemini@gmail.com",
            "profile_dir": "Default",
            "action_name": "DANANG_W4_LOOP_08",
            "short_title": "Đà Nẵng 3D — Vòng lặp 08 (Tiểu khu Núi & Đèo)",
            "minute_str": ":44 các giờ chẵn (00:44, 02:44, 04:44, 06:44, 08:44, 10:44, 12:44, 14:44, 16:44, 18:44, 20:44, 22:44)",
            "preferred_lane": "TILE_LOD3_MICROBLOCK",
            "fallback_lanes": ["LANDMARK_3D_HERO", "DATA_RESEARCH_1TO1", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["MICRO_1TO1_MB_DN_BANA_PEAK", "MICRO_1TO1_MB_DN_HAI_VAN_PASS", "MICRO_1TO1_MB_DN_NGU_HANH_SON"],
            "focus": "Dựng chi tiết địa hình & kiến trúc 1:1 tiểu khu Đỉnh Bà Nà, Đèo Hải Vân, Ngũ Hành Sơn rồi tự chuyển tiếp sang task pending & Pha 2.",
        },
        {
            "tab_code": "DN_LOOP_09",
            "target_email": "phiet.gemini@gmail.com",
            "profile_dir": "Default",
            "action_name": "DANANG_W4_LOOP_09",
            "short_title": "Đà Nẵng 3D — Vòng lặp 09 (Tiểu khu Biển & Vịnh)",
            "minute_str": ":50 các giờ chẵn (00:50, 02:50, 04:50, 06:50, 08:50, 10:50, 12:50, 14:50, 16:50, 18:50, 20:50, 22:50)",
            "preferred_lane": "TILE_LOD3_MICROBLOCK",
            "fallback_lanes": ["LANDMARK_3D_HERO", "DATA_RESEARCH_1TO1", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["MICRO_1TO1_MB_DN_NGUYEN_TAT_THANH", "MICRO_1TO1_MB_DN_NON_NUOC_RESORT", "MICRO_1TO1_MB_DN_HOA_XUAN_RIVER", "MICRO_1TO1_MB_DN_LIEN_CHIEU_BAY"],
            "focus": "Dựng chi tiết tiểu khu 1×1 km vịnh Nguyễn Tất Thành, dải Resort Non Nước, bán đảo Hòa Xuân, vịnh Liên Chiểu rồi tự tiếp tục vòng lặp.",
        },
        {
            "tab_code": "DN_LOOP_10",
            "target_email": "phiet.gemini@gmail.com",
            "profile_dir": "Default",
            "action_name": "DANANG_W4_LOOP_10",
            "short_title": "Đà Nẵng 3D — Vòng lặp 10 (Quét cuối & QA Tinh chỉnh)",
            "minute_str": ":56 các giờ chẵn (00:56, 02:56, 04:56, 06:56, 08:56, 10:56, 12:56, 14:56, 16:56, 18:56, 20:56, 22:56)",
            "preferred_lane": "QA_REFINE_1TO1",
            "fallback_lanes": ["TILE_LOD3_MICROBLOCK", "LANDMARK_3D_HERO", "DATA_RESEARCH_1TO1", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["MICRO_1TO1_MB_DN_LIEN_CHIEU_BAY", "HERO_1TO1_CANG_LIEN_CHIEU", "HERO_1TO1_M_LANDMARK_TIMES_SQUARE", "DATA_06_LIENCHIEU_HOAXUAN_HERITAGE"],
            "focus": "Dọn nốt các nhiệm vụ pending/needs_rework theo thứ tự ngược để không đụng hàng, sau đó chạy liên tục Pha 2 kiểm định & nâng cấp 1:1 các GLB đã có.",
            "scan_reverse": True,
        },
        # --- swavietnam2024@gmail.com (Profile 42): 4 lịch bổ sung giờ lẻ :10, :25, :40, :55 ---
        {
            "tab_code": "DN_LOOP_11",
            "target_email": "swavietnam2024@gmail.com",
            "profile_dir": "Profile 42",
            "action_name": "DANANG_W4_LOOP_11",
            "short_title": "Đà Nẵng 3D — Vòng lặp 11 (Data Thực địa 1:1)",
            "minute_str": ":10 các giờ lẻ (01:10, 03:10, 05:10, 07:10, 09:10, 11:10, 13:10, 15:10, 17:10, 19:10, 21:10, 23:10)",
            "preferred_lane": "DATA_RESEARCH_1TO1",
            "fallback_lanes": ["LANDMARK_3D_HERO", "TILE_LOD3_MICROBLOCK", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["DATA_03_CBD_TOWERS_COAST", "DATA_05_SONTRA_RESORTS_BEACHES", "DATA_06_LIENCHIEU_HOAXUAN_HERITAGE", "DATA_01_BRIDGES_WATERFRONT", "DATA_02_BANA_SONTRA_HAIVAN", "DATA_04_HERITAGE_AVIATION_PORT"],
            "focus": "Thu thập hồ sơ thực địa 1:1 cho toàn bộ các nhóm DATA chưa hoàn thành, rồi tự động chuyển tiếp sang công trình/tiểu khu và Pha 2 Tinh chỉnh 1:1.",
        },
        {
            "tab_code": "DN_LOOP_12",
            "target_email": "swavietnam2024@gmail.com",
            "profile_dir": "Profile 42",
            "action_name": "DANANG_W4_LOOP_12",
            "short_title": "Đà Nẵng 3D — Vòng lặp 12 (Hero Bảo tàng/CBD/Bà Nà)",
            "minute_str": ":25 các giờ lẻ (01:25, 03:25, 05:25, 07:25, 09:25, 11:25, 13:25, 15:25, 17:25, 19:25, 21:25, 23:25)",
            "preferred_lane": "LANDMARK_3D_HERO",
            "fallback_lanes": ["TILE_LOD3_MICROBLOCK", "DATA_RESEARCH_1TO1", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["HERO_1TO1_BAO_TANG_CHAM_NHA_THO_CON_GA", "HERO_1TO1_CANG_TIEN_SA_HAI_DANG_SON_TRA", "HERO_1TO1_TRUNG_TAM_HANH_CHINH_DANANG", "HERO_1TO1_NOVOTEL_HAN_RIVER", "HERO_1TO1_LANG_PHAP_BANA"],
            "focus": "Dựng GLB PBR 1:1 Bảo tàng Chăm – Nhà thờ Con Gà, Cảng Tiên Sa, Tòa Trái Bắp, Novotel, Làng Pháp rồi tự rút task pending kế tiếp ở mỗi chu kỳ 2 tiếng.",
        },
        {
            "tab_code": "DN_LOOP_13",
            "target_email": "swavietnam2024@gmail.com",
            "profile_dir": "Profile 42",
            "action_name": "DANANG_W4_LOOP_13",
            "short_title": "Đà Nẵng 3D — Vòng lặp 13 (Tiểu khu Đèo/Biển/Vịnh)",
            "minute_str": ":40 các giờ lẻ (01:40, 03:40, 05:40, 07:40, 09:40, 11:40, 13:40, 15:40, 17:40, 19:40, 21:40, 23:40)",
            "preferred_lane": "TILE_LOD3_MICROBLOCK",
            "fallback_lanes": ["LANDMARK_3D_HERO", "DATA_RESEARCH_1TO1", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["MICRO_1TO1_MB_DN_HAI_VAN_PASS", "MICRO_1TO1_MB_DN_NGU_HANH_SON", "MICRO_1TO1_MB_DN_NON_NUOC_RESORT", "MICRO_1TO1_MB_DN_HOA_XUAN_RIVER", "MICRO_1TO1_MB_DN_LIEN_CHIEU_BAY"],
            "focus": "Dựng tiểu khu 1×1 km chi tiết 1:1 Đèo Hải Vân, Ngũ Hành Sơn, Non Nước Resort, Hòa Xuân, Liên Chiểu rồi chuyển tiếp sang task còn lại & Pha 2.",
        },
        {
            "tab_code": "DN_LOOP_14",
            "target_email": "swavietnam2024@gmail.com",
            "profile_dir": "Profile 42",
            "action_name": "DANANG_W4_LOOP_14",
            "short_title": "Đà Nẵng 3D — Vòng lặp 14 (Quét cuối & QA 1:1)",
            "minute_str": ":55 các giờ lẻ (01:55, 03:55, 05:55, 07:55, 09:55, 11:55, 13:55, 15:55, 17:55, 19:55, 21:55, 23:55)",
            "preferred_lane": "QA_REFINE_1TO1",
            "fallback_lanes": ["TILE_LOD3_MICROBLOCK", "LANDMARK_3D_HERO", "DATA_RESEARCH_1TO1", "PHASE_2_REFINE_1TO1"],
            "priority_queue": ["MICRO_1TO1_MB_DN_NGU_HANH_SON", "HERO_1TO1_HAI_VAN_QUAN", "HERO_1TO1_CHUA_LINH_UNG_SON_TRA", "DATA_04_HERITAGE_AVIATION_PORT"],
            "focus": "Quét ngược các nhiệm vụ pending/needs_rework còn lại từ cuối bảng lên, sau đó tự động kiểm định & nâng cấp v2+ toàn bộ GLB Đà Nẵng đạt chuẩn 1:1.",
            "scan_reverse": True,
        },
    ]

    manifest_tabs: List[Dict[str, Any]] = []
    for spec in specs:
        code = spec["tab_code"]
        fname = f"TAB_{code}.txt"
        prio_str = ", ".join(spec["priority_queue"])
        fallback_str = " -> ".join(spec["fallback_lanes"])
        anchor_block = build_anchor_block(spec["priority_queue"], task_by_id, lm_by_id, mb_by_id)
        loop_block = loop_rev if spec.get("scan_reverse") else loop_fwd

        prompt = f"""THIẾT LẬP LỊCH CHẠY LẶP LIÊN TỤC (SCHEDULED ACTION — {spec['action_name']}):
- TÊN & TIÊU ĐỀ LỊCH: `{spec['short_title']}` (mã `{spec['action_name']}`, đặt tên gọn tiếng Việt rõ ràng để dễ quản lý trên trang `/scheduled`).
- TẦN SUẤT CHẠY LẶP BẮT BUỘC: Thiết lập và kích hoạt Scheduled Action chạy lặp định kỳ **MỖI 2 TIẾNG** vào phút **{spec['minute_str']}** (nếu công cụ đặt lịch chỉ hỗ trợ chọn chu kỳ lặp gần nhất, chọn chu kỳ lặp liên tục không giới hạn ngày kết thúc) VÀ **thực thi ngay lượt đầu tiên ngay bây giờ**.
- TÀI KHOẢN THỰC THI: `{spec['target_email']}` | ĐỊNH DANH WORKER: `{code.lower()}_<4_hex_ngau_nhien>`
- LÀN ƯU TIÊN SỐ 1 (`PREFERRED_LANE`): `{spec['preferred_lane']}`
- HÀNG ĐỢI ƯU TIÊN (`PRIORITY_QUEUE`, rút từng task một qua nhiều lượt lặp — KHÔNG khóa cứng 1 việc): [{prio_str}]
- QUY TẮC DỰ PHÒNG (`FALLBACK_RULE`): [{fallback_str}]
- TRỌNG TÂM: {spec['focus']}

VAI TRÒ: Kỹ sư Nghiên cứu GIS/Kiến trúc 1:1 & Technical Artist 3D tự chủ 100% trong dự án `DANANG_3D_DIGITAL_TWIN` (`2.400 km²`).

{header_common}

====================================================================
TỌA ĐỘ NEO THỰC ĐỊA CÁC MỤC ƯU TIÊN TRÊN ĐỊA HÌNH 3D ĐÀ NẴNG
====================================================================
{anchor_block}

{loop_block}

BẮT ĐẦU NGAY LƯỢT ĐẦU TIÊN:
1. Tạo ngay Scheduled Action lặp định kỳ (`{spec['short_title']}`, chu kỳ lặp liên tục mỗi 2 tiếng tại phút {spec['minute_str']}).
2. Truy cập Google Drive (`{tids["00_STATE"]}`), rút đúng 01 nhiệm vụ khả dụng theo quy tắc 3 tầng ở trên, tạo `.lock.json`, hoàn thành sản phẩm đạt chuẩn 1:1, nộp `_result.json` + `.released.json`, và giữ nguyên lịch lặp cho các chu kỳ tiếp theo."""

        (WAVE4_DIR / fname).write_text(prompt, encoding="utf-8")
        manifest_tabs.append({
            "tab_code": code,
            "target_email": spec["target_email"],
            "profile_dir": spec["profile_dir"],
            "action_name": spec["action_name"],
            "chat_name": f"[{code.replace('_', '-')}] {spec['short_title']}",
            "short_title": spec["short_title"],
            "schedule_text": f"Mỗi 2 tiếng vào phút {spec['minute_str']}",
            "preferred_lane": spec["preferred_lane"],
            "priority_queue": spec["priority_queue"],
            "file": fname,
        })

    manifest = {
        "schema_version": "4.1.0-danang-continuous-loop-phiet-swa2024",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "project_name": "DANANG_3D_DIGITAL_TWIN",
        "drive_root_id": cfg["drive"]["project_folder_id"],
        "total_loops": len(manifest_tabs),
        "tabs": manifest_tabs,
    }
    (WAVE4_DIR / "DANANG_WAVE4_CONTINUOUS_MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"GENERATED_WAVE4_V41_OK: {len(manifest_tabs)} prompts under {WAVE4_DIR}")


if __name__ == "__main__":
    main()
