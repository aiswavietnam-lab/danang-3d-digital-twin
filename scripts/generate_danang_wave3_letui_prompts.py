# -*- coding: utf-8 -*-
"""
Sinh 30 file prompt Wave 3 (LT01..LT30) dành riêng cho tài khoản letui010190@gmail.com
tại 00_STATE/prompts/wave3_letui_30x/, mỗi luồng phụ trách 01 nhiệm vụ độc lập (6 DATA + 14 HERO + 10 MICRO)
và nhúng trực tiếp tọa độ thực địa 0.000 m + công thức LocalMercatorProjection chuẩn.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_DIR = Path(r"D:\MAA\DANANG_TERRAIN_3D\danang-3d-digital-twin")
DRIVE_PROJ = Path(r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\DANANG_3D_DIGITAL_TWIN")
WAVE3_DIR = DRIVE_PROJ / "00_STATE" / "prompts" / "wave3_letui_30x"

LAT0 = 16.1050
LON0 = 108.1500
R_EARTH = 6378137.0
COS_LAT0 = max(0.15, math.cos(math.radians(LAT0)))
MX0 = R_EARTH * math.radians(LON0)
MY0 = R_EARTH * math.log(math.tan(math.pi / 4.0 + math.radians(LAT0) / 2.0))


def main() -> None:
    cfg = json.loads((DRIVE_PROJ / "00_STATE" / "PROJECT_CONFIG.json").read_text(encoding="utf-8"))
    tb = json.loads((REPO_DIR / "state" / "TASK_BOARD.json").read_text(encoding="utf-8"))
    reg = json.loads((REPO_DIR / "state" / "contracts" / "LANDMARKS_MASTER_REGISTRY.json").read_text(encoding="utf-8"))
    wi = json.loads((REPO_DIR / "api" / "world-index.json").read_text(encoding="utf-8"))

    task_by_id = {t["task_id"]: t for t in tb["tasks"]}
    lm_by_id = {l["id"]: l for l in reg["landmarks"]}
    mb_by_id = {m["block_id"]: m for m in wi["microblocks"]}

    tids = cfg["drive"]["tier_folder_ids"]
    root_id = cfg["drive"]["project_folder_id"]
    gh_repo = cfg["github_repo"]
    gh_pages = cfg["github_pages"]

    WAVE3_DIR.mkdir(parents=True, exist_ok=True)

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
(CẤM tự chế tên ô kiểu T_Cxx_Ryy; chỉ dùng chuẩn T_E01_N00, T_E01_S01, T_W02_S01, T_E00_N01...)"""

    # Đúng 30 nhiệm vụ Wave 3 vừa mở rộng (6 DATA + 14 HERO + 10 MICRO)
    wave3_task_ids = [
        "DATA_07_HAI_CHAU_CORE_STREETS",
        "DATA_08_SON_TRA_AN_HAI_STREETS",
        "DATA_09_NGU_HANH_SON_COAST_RESORTS",
        "DATA_10_THANH_KHE_LIEN_CHIEU_BAY",
        "DATA_11_BANA_HOAVANG_ECOLOGY",
        "DATA_12_HAIVAN_SONTRA_ECOLOGY",
        "HERO_1TO1_NUT_GIAO_NGA_BA_HUE",
        "HERO_1TO1_CAU_TUYEN_SON",
        "HERO_1TO1_CAU_VOM_DON_CA_HAIVAN",
        "HERO_1TO1_INTERCONTINENTAL_SON_TRA",
        "HERO_1TO1_DINH_BAN_CO_TRAM_RADA",
        "HERO_1TO1_FURAMA_ARIYANA_MY_KHE",
        "HERO_1TO1_HILTON_AZURA_SONG_HAN",
        "HERO_1TO1_FILMORE_THE_ROYAL_BACH_DANG",
        "HERO_1TO1_SVD_HOA_XUAN_CUNG_THE_THAO",
        "HERO_1TO1_GA_DANANG_CHO_CON",
        "HERO_1TO1_HAM_HAI_VAN_CUA_NAM",
        "HERO_1TO1_NUI_THAN_TAI_SUOI_MO",
        "HERO_1TO1_CHUA_QUAN_THE_AM_HOA_HAI",
        "HERO_1TO1_CONG_VIEN_BIEN_DONG_AU_CO",
        "MICRO_1TO1_MB_DN_AN_THUONG_PHOBIEN",
        "MICRO_1TO1_MB_DN_THUAN_PHUOC_WEST",
        "MICRO_1TO1_MB_DN_SON_TRA_BAI_BAC",
        "MICRO_1TO1_MB_DN_SON_TRA_MUI_NGHE",
        "MICRO_1TO1_MB_DN_CAM_LE_BRIDGE",
        "MICRO_1TO1_MB_DN_HOA_KHANH_TECH",
        "MICRO_1TO1_MB_DN_HOA_TRUNG_LAKE",
        "MICRO_1TO1_MB_DN_DONG_NGHE_VALLEY",
        "MICRO_1TO1_MB_DN_HAI_VAN_NORTH_CURVE",
        "MICRO_1TO1_MB_DN_THANG_LONG_RIVERWALK",
    ]

    schedule_mins = [":02", ":08", ":14", ":20", ":26", ":32", ":38", ":44", ":50", ":56"]
    tabs: List[Dict[str, Any]] = []

    for idx, task_id in enumerate(wave3_task_ids, start=1):
        code = f"LT{idx:02d}"
        t = task_by_id[task_id]
        lane = t["lane"]
        action_name = f"DANANG_W3_{code}_{task_id[:28]}"
        chat_name = f"[DANANG-W3-{code}] {t['title'][:46]}"
        fname = f"TAB_{code}_{task_id}.txt"

        # Thu thập khối tọa độ thực địa tương ứng
        anchor_lines = []
        if lane == "LANDMARK_3D_HERO":
            l = lm_by_id[t["target_id"]]
            anchor_lines.append(
                f"- Landmark `{l['id']}` ({l['name']}): tile=`{l['tile_id']}`, WGS84=({l['lat']}, {l['lon']}), glTF `(x={l['x']}, ground_y={l['ground_y']}, z={l['z']})`, cao `{l['height_m']}m`, mặt bằng `{l['span_m']}`, đích Drive `{l['target_drive_subfolder']}`"
            )
        elif lane == "TILE_LOD3_MICROBLOCK":
            m = mb_by_id[t["block_id"]]
            anchor_lines.append(
                f"- Microblock `{m['block_id']}` ({m['title']}): tile cha=`{m['parent_tile_id']}`, tâm `({m['center_x']}, {m['ground_y']}, {m['center_z']})`, bounds=`{m['bounds']}`"
            )
        else:
            for tid_ref in t.get("target_ids", []):
                if tid_ref in lm_by_id:
                    l = lm_by_id[tid_ref]
                    anchor_lines.append(
                        f"- `{l['id']}` ({l['name']}): tile=`{l['tile_id']}`, WGS84=({l['lat']}, {l['lon']}), glTF `({l['x']}, {l['ground_y']}, {l['z']})`"
                    )
            if not anchor_lines:
                anchor_lines.append(f"- Mục tiêu nghiên cứu: {', '.join(t.get('target_ids', []))} ({t['brief']})")

        anchors_txt = "\n".join(anchor_lines)

        if idx <= 10:
            sched_dir = (
                f"- LỊCH CHẠY TỰ ĐỘNG (NẾU HỖ TRỢ & CÒN SLOT): Thiết lập Scheduled Action `{action_name}` lặp mỗi 2 tiếng vào phút {schedule_mins[idx - 1]} "
                f"VÀ thực thi ngay lượt đầu tiên. Nếu hệ thống báo giới hạn lịch hoặc không hỗ trợ ghi Drive trong Scheduled Action, bỏ qua bước đặt lịch và THỰC THI TRỰC TIẾP NGAY lượt này."
            )
        else:
            sched_dir = (
                f"- CHẾ ĐỘ THỰC THI TRỰC TIẾP 1:1: Tập trung hoàn thành dứt điểm ngay trong phiên này toàn bộ dữ liệu/mô hình `1:1` cho `{task_id}` "
                f"(tự tạo lịch lặp nếu tài khoản còn slot trống, không để bị chặn nếu đã đầy trần 10 lịch)."
            )

        prompt = f"""NHIỆM VỤ WAVE 3 ({code}/30) — `{task_id}` (TÀI KHOẢN `letui010190@gmail.com`):
- ĐỊNH DANH WORKER CỐ ĐỊNH: `{code.lower()}_<4_hex>`
- LÀN NHIỆM VỤ: `{lane}` | MÃ TASK ĐỘC LẬP: `{task_id}`
- MỤC TIÊU: {t['title']}
- ĐẶC TẢ: {t['brief']}
{sched_dir}

{header_common}

====================================================================
TỌA ĐỘ NEO THỰC ĐỊA ĐÃ HIỆU CHỈNH TRÊN ĐỊA HÌNH 3D ĐÀ NẴNG
====================================================================
{anchors_txt}

====================================================================
CHUẨN ĐẦU RA 1:1 & CHẾ ĐỘ THÍCH ỨNG QUYỀN GOOGLE DRIVE
====================================================================
1. Đọc `TASK_BOARD.json` (`{tids['00_STATE']}`), `locks` (`{tids['00_STATE/locks']}`) và `results` (`{tids['00_STATE/results']}`) để xác nhận `{task_id}` chưa có kết quả xong.
2. Thực hiện đạt chuẩn `1:1`:
   - Nếu là `DATA_RESEARCH_1TO1`: Tìm kiếm Web thông số thực tế ngoài đời (kích thước mét, số tầng/nhịp, góc xoay bearing, màu hex vật liệu, đèn đêm, mốc WGS84) và xuất đủ file `<target_id>_spec_1to1.json` cho `{', '.join(t.get('target_ids', []))}`.
   - Nếu là `LANDMARK_3D_HERO`: Dựng GLB glTF 2.0 PBR bằng Python (`trimesh`/`numpy`/`PIL`/`struct`) đạt **`20.000`–`95.000` tris**, `<= 24` draw calls, `<= 15 MB`, `>= 80%` UV, nhúng đủ `baseColorTexture` + `normalTexture` + `metallicRoughnessTexture` (+ `emissiveTexture`), chân móng `min_y ∈ [-1.0, 0.0] m` quanh Local Origin `(0,0,0)`, `0` NaN/Inf, kèm `<id>_manifest.json`.
   - Nếu là `TILE_LOD3_MICROBLOCK`: Dựng tiểu khu `1×1 km` chi tiết `1:1` (`TERRAIN_<BLOCK_ID>` giữ nguyên chuỗi `TERRAIN`, khớp biên `0.000 m`), `15.000–180.000 tris`, `<= 18 MB`, có PBR textures, kèm `<BLOCK_ID>_qa.json`.
3. Nộp kết quả (không dừng hỏi lại):
   - Nếu phiên này ĐÃ có quyền Editor trên Drive: ghi `<TASK_ID>.lock.json` vào `00_STATE/locks`, upload tệp sản phẩm vào đúng thư mục đích (`{', '.join(t['allowed_write_paths'])}`), ghi `<TASK_ID>_result.json` vào `00_STATE/results` và `<TASK_ID>.released.json` vào `00_STATE/locks`.
   - Nếu thư mục Drive tạm thời mới ở chế độ Reader đối với `letui010190@gmail.com`: KHÔNG DỪNG HỎI LẠI — vẫn chạy hoàn tất kiểm định nhị phân và đóng gói toàn bộ tệp (`.lock.json`, sản phẩm `.glb`/`.json`, `_manifest.json`/`_qa.json`, `_result.json`, `.released.json`) đúng cấu trúc `DANANG_3D_DIGITAL_TWIN/...` thành **01 tệp ZIP tải trực tiếp** kèm bảng thông số kiểm toán."""

        (WAVE3_DIR / fname).write_text(prompt, encoding="utf-8")
        tabs.append({
            "tab_code": code,
            "action_name": action_name,
            "chat_name": chat_name,
            "task_id": task_id,
            "lane": lane,
            "file": fname,
        })

    manifest = {
        "schema_version": "3.0.0-danang-wave3-letui30",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "project_name": "DANANG_3D_DIGITAL_TWIN",
        "target_email": "letui010190@gmail.com",
        "tabs": tabs,
    }
    (WAVE3_DIR / "DANANG_WAVE3_LETUI_MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"GENERATED_WAVE3_LETUI_OK: {len(tabs)} prompts under {WAVE3_DIR}")


if __name__ == "__main__":
    main()
