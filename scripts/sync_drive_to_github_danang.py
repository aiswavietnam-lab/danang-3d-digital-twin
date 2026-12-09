# -*- coding: utf-8 -*-
"""
Đồng bộ kết quả 1:1 mới từ không gian cộng tác Google Drive (DANANG_3D_DIGITAL_TWIN)
sang repo GitHub local, kiểm định GLB, nén Draco, cập nhật api/world-index.json + TASK_BOARD.json,
và đẩy lên GitHub Pages (tuỳ chọn --push).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import struct
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_DIR = Path(r"D:\MAA\DANANG_TERRAIN_3D\danang-3d-digital-twin")
DEFAULT_DRIVE_PROJECT = Path(r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\DANANG_3D_DIGITAL_TWIN")
DRACO_WORKER = REPO_DIR / "scripts" / "draco_compress_worker.mjs"
TOOLS_NM = r"D:\MAA\HCMC_3D_DIGITAL_TWIN\tools_env\node_modules"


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


def compress_draco_batch(files: List[Path]) -> None:
    if not files or not DRACO_WORKER.exists() or not shutil.which("node"):
        return
    jobs = [{"filePath": str(f), "kind": "landmark"} for f in files]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        json.dump(jobs, tf)
        jpath = tf.name
    try:
        env = dict(os.environ)
        env["HCMC_TOOLS_NODE_MODULES"] = TOOLS_NM
        subprocess.run(["node", str(DRACO_WORKER), jpath], check=True, env=env)
    finally:
        if os.path.exists(jpath):
            os.remove(jpath)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--drive-dir", default=str(DEFAULT_DRIVE_PROJECT))
    ap.add_argument("--push", action="store_true")
    args = ap.parse_args()

    drive_root = Path(args.drive_dir)
    if not drive_root.exists():
        raise RuntimeError(f"Không thấy thư mục Drive: {drive_root}")

    # 1. Đồng bộ research_1to1 JSON
    src_res = drive_root / "01_DATA_REFS" / "research_1to1"
    dst_res = REPO_DIR / "assets" / "gis" / "research_1to1"
    dst_res.mkdir(parents=True, exist_ok=True)
    synced_specs = 0
    if src_res.exists():
        for jp in src_res.glob("*.json"):
            shutil.copy2(jp, dst_res / jp.name)
            synced_specs += 1

    # 2. Đồng bộ Hero Landmarks GLB (tìm đệ quy trong 02_ASSETS_3D/landmarks)
    src_lm_root = drive_root / "02_ASSETS_3D" / "landmarks"
    dst_lm_root = REPO_DIR / "assets" / "landmarks"
    dst_lm_root.mkdir(parents=True, exist_ok=True)
    copied_glbs: List[Path] = []
    ready_lm_ids = set()
    if src_lm_root.exists():
        for gp in src_lm_root.rglob("*.glb"):
            dst = dst_lm_root / gp.name
            if not dst.exists() or gp.stat().st_mtime > dst.stat().st_mtime:
                try:
                    verify_glb_basic(gp, max_mb=24.0)
                    shutil.copy2(gp, dst)
                    copied_glbs.append(dst)
                except Exception as e:
                    print(f"[SKIP_BAD_LM] {gp.name}: {e}")
                    continue
            ready_lm_ids.add(gp.stem)

    # 3. Đồng bộ Microblocks GLB
    src_mb_root = drive_root / "02_ASSETS_3D" / "microblocks"
    dst_mb_root = REPO_DIR / "assets" / "microblocks"
    dst_mb_root.mkdir(parents=True, exist_ok=True)
    ready_mb_ids = set()
    if src_mb_root.exists():
        for gp in src_mb_root.rglob("*.glb"):
            dst = dst_mb_root / gp.name
            if not dst.exists() or gp.stat().st_mtime > dst.stat().st_mtime:
                try:
                    verify_glb_basic(gp, max_mb=24.0)
                    shutil.copy2(gp, dst)
                    copied_glbs.append(dst)
                except Exception as e:
                    print(f"[SKIP_BAD_MB] {gp.name}: {e}")
                    continue
            ready_mb_ids.add(gp.stem)

    if copied_glbs:
        compress_draco_batch(copied_glbs)

    # 4. Cập nhật world-index.json & LANDMARKS_MASTER_REGISTRY.json
    wi_path = REPO_DIR / "api" / "world-index.json"
    wi = json.loads(wi_path.read_text(encoding="utf-8"))
    for lm in wi.get("landmarks", []):
        if lm["id"] in ready_lm_ids or (dst_lm_root / f"{lm['id']}.glb").exists():
            lm["status"] = "ready"
            lm["glb_ready"] = True
            lm["glb_url"] = f"./assets/landmarks/{lm['id']}.glb"
    for mb in wi.get("microblocks", []):
        if mb["block_id"] in ready_mb_ids or (dst_mb_root / f"{mb['block_id']}.glb").exists():
            mb["status"] = "ready"
            mb["glb_ready"] = True
    wi["stats"]["landmarks_ready"] = sum(1 for x in wi.get("landmarks", []) if x.get("glb_ready"))
    wi["stats"]["microblocks_ready"] = sum(1 for x in wi.get("microblocks", []) if x.get("glb_ready"))
    wi["generated_at_utc"] = datetime.now(timezone.utc).isoformat()
    wi_path.write_text(json.dumps(wi, ensure_ascii=False, indent=2), encoding="utf-8")

    # Đồng bộ trạng thái task từ Drive results/
    src_results = drive_root / "00_STATE" / "results"
    tb_path = REPO_DIR / "state" / "TASK_BOARD.json"
    tb = json.loads(tb_path.read_text(encoding="utf-8"))
    if src_results.exists():
        done_ids = {p.stem.replace("_result", "") for p in src_results.glob("*_result.json")}
        for t in tb.get("tasks", []):
            if t["task_id"] in done_ids and t["status"] == "pending":
                t["status"] = "ready_for_qa"
        tb["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
        tb_path.write_text(json.dumps(tb, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"SYNC_OK: specs={synced_specs}, new_glbs={len(copied_glbs)}, landmarks_ready={wi['stats']['landmarks_ready']}, microblocks_ready={wi['stats']['microblocks_ready']}")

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
