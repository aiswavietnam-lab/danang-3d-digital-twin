# -*- coding: utf-8 -*-
"""
Kiểm chứng kép trang https://gemini.google.com/scheduled trên cả 2 tài khoản Ultra
(phiet.gemini@gmail.com và swavietnam2024@gmail.com) sau Page.reload(ignoreCache=True):
- Xác nhận số lịch Đà Nẵng mới đang Active & tần suất lặp định kỳ.
- Xác nhận toàn bộ lịch dự án khác còn nguyên vẹn, 0 lịch Đà Lạt bị bật lại.
- Chụp ảnh .jpg Q95 4:4:4 và ghép contact_sheet_danang_continuous.jpg.
- Đóng nốt tab letui010190 nếu còn sót, đưa tab nền phiet/swa2024 về /app sạch sẽ.
"""

from __future__ import annotations

import argparse
import base64
import functools
import io
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List
from PIL import Image, ImageDraw, ImageFont

print = functools.partial(print, flush=True)

sys.path.insert(0, r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\MARKDOWN\scripts")
from chrome_cdp_guardian import SharedChromeCDPClient

OUT_DIR = Path(r"D:\MAA\DANANG_TERRAIN_3D\OUTPUT\02_NHAT_KY_HE_THONG_AI\CONTINUOUS_SCHEDULES_VERIFY")
OUT_DIR.mkdir(parents=True, exist_ok=True)
WAVE4_LAUNCH_REPORT = Path(
    r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\DANANG_3D_DIGITAL_TWIN\00_STATE\prompts\wave4_continuous\WAVE4_LAUNCH_REPORT.json"
)
FINAL_REPORT = OUT_DIR / "CONTINUOUS_ACTIVATION_REPORT.json"

EXPECTED_NON_DANANG = {
    "phiet.gemini@gmail.com": [
        "Dựng Biệt thự Pha lê",
        "Dựng thành phố nước Altissia",
        "Tìm tuyển dụng KTS Concept AI",
        "Phát triển Sky Valley Resort",
        "Cập nhật giá vàng và tỷ giá",
    ],
    "swavietnam2024@gmail.com": [
        "Phát triển Saigon Time Machine",
        "Phát triển Megastructure Engineering",
        "WA PDF TAKEOFF",
        "Thực thi HCMC P3 B3",
        "Thực thi HCMC P3 B2",
        "Báo cáo dashboard hàng tuần",
    ],
}


def eval_js(cli: SharedChromeCDPClient, sid: str, expr: str, timeout: float = 20.0) -> Any:
    r = cli.call(
        "Runtime.evaluate",
        {"expression": expr, "returnByValue": True, "userGesture": False},
        session_id=sid,
        timeout=timeout,
    )
    if r.get("error"):
        raise RuntimeError(str(r["error"]))
    res = r.get("result", {})
    if res.get("exceptionDetails"):
        raise RuntimeError(str(res["exceptionDetails"]))
    return res.get("result", {}).get("value")


def find_tabs_by_email(cli: SharedChromeCDPClient):
    tgs = cli.call("Target.getTargets", timeout=15.0)["result"]["targetInfos"]
    by_email: Dict[str, str] = {}
    all_pages = []
    for t in tgs:
        if t.get("type") != "page":
            continue
        u = t.get("url") or ""
        em = ""
        if "gemini.google.com" in u and "/usage" not in u:
            try:
                att = cli.call("Target.attachToTarget", {"targetId": t["targetId"], "flatten": True}, timeout=8.0)
                sid = att["result"]["sessionId"]
                try:
                    em = (eval_js(cli, sid, "(window.WIZ_global_data || {}).oPEP7c || ''") or "").strip().lower()
                finally:
                    cli.call("Target.detachFromTarget", {"sessionId": sid}, timeout=5.0)
            except Exception:
                pass
        all_pages.append({"tid": t["targetId"], "ctx": t.get("browserContextId"), "email": em, "url": u, "title": t.get("title")})
        if em and em not in by_email:
            by_email[em] = t["targetId"]
    return by_email, all_pages


def wait_scheduled_loaded(cli: SharedChromeCDPClient, sid: str, timeout_s: float = 30.0) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        info = eval_js(
            cli,
            sid,
            r"""(() => {
                const items = document.querySelectorAll('.schedules-list-item').length;
                const progress = document.querySelectorAll('mat-progress-bar, mat-spinner, [role="progressbar"]').length;
                const bodyLen = (document.body?.innerText || '').trim().length;
                return { ready: document.readyState, items, progress, href: location.href, bodyLen };
            })()""",
        ) or {}
        if info.get("ready") == "complete" and info.get("progress", 0) == 0 and (info.get("items", 0) > 0 or (time.time() - t0 > 8.0 and info.get("bodyLen", 0) > 40)):
            time.sleep(1.8)
            return
        time.sleep(0.8)


def get_rows_snapshot(cli: SharedChromeCDPClient, sid: str) -> List[Dict[str, Any]]:
    return eval_js(
        cli,
        sid,
        r"""(() => {
            const tab = document.querySelector('scheduled-tasks-tab') || document.querySelector('main') || document.body;
            const rows = Array.from(tab.querySelectorAll('.schedules-list-item'));
            const allNodes = Array.from(tab.querySelectorAll('*'));
            const secNames = new Set(['active', 'paused', 'completed', 'đang hoạt động', 'đã tạm dừng', 'đã hoàn tất']);
            let curSec = 'unknown';
            const rowSec = new Map();
            for (const el of allNodes) {
                if (el.children.length === 0) {
                    const t = (el.textContent || '').trim().toLowerCase();
                    if (secNames.has(t)) curSec = (el.textContent || '').trim();
                }
                if (el.classList && el.classList.contains('schedules-list-item')) {
                    rowSec.set(el, curSec);
                }
            }
            return rows.map((row, idx) => {
                const btn = row.querySelector('button.schedules-list-item-primary-action, .schedules-list-item-content');
                const fullText = (btn ? btn.innerText : row.innerText || '').trim().replace(/\s+/g, ' ');
                const lines = (btn ? btn.innerText : row.innerText || '').split('\n').map(s => s.trim()).filter(Boolean);
                const sec = rowSec.get(row) || 'unknown';
                const low = sec.toLowerCase();
                return {
                    idx,
                    section: sec,
                    is_active: low.includes('active') || low.includes('đang hoạt động'),
                    is_paused: low.includes('paused') || low.includes('đã tạm dừng'),
                    title: lines[0] || fullText,
                    lines,
                    summary: fullText
                };
            });
        })()""",
    ) or []


def capture_jpg(cli: SharedChromeCDPClient, sid: str, out_path: Path) -> Image.Image:
    eval_js(
        cli,
        sid,
        r"""(() => {
            const p = document.querySelector('scheduled-tasks-side-pane');
            if (p) {
                const c = Array.from(p.querySelectorAll('button')).find(b =>
                    (b.getAttribute('aria-label') || '').toLowerCase().includes('close') ||
                    (b.getAttribute('aria-label') || '').toLowerCase().includes('đóng') ||
                    (b.querySelector('mat-icon')?.innerText || '').trim() === 'close'
                );
                if (c) c.click();
            }
            window.scrollTo(0, 0);
        })()""",
    )
    time.sleep(0.5)
    cli.call(
        "Emulation.setDeviceMetricsOverride",
        {"width": 1280, "height": 1480, "deviceScaleFactor": 1, "mobile": False},
        session_id=sid,
        timeout=10.0,
    )
    time.sleep(0.6)
    shot = cli.call("Page.captureScreenshot", {"format": "png"}, session_id=sid, timeout=20.0)
    cli.call("Emulation.clearDeviceMetricsOverride", {}, session_id=sid, timeout=8.0)

    png_bytes = base64.b64decode(shot["result"]["data"])
    img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    img.save(out_path, format="JPEG", quality=95, subsampling=0, optimize=True)
    return img


def make_contact_sheet(images_info, out_path: Path) -> None:
    pad = 24
    header_h = 56
    target_h = 1120
    resized = []
    for label, im in images_info:
        w, h = im.size
        new_w = int(w * (target_h / h))
        resized.append((label, im.resize((new_w, target_h), Image.Resampling.LANCZOS)))

    total_w = sum(im.width for _, im in resized) + pad * (len(resized) + 1)
    total_h = target_h + header_h + pad * 2
    canvas = Image.new("RGB", (total_w, total_h), (24, 26, 32))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 22)
    except Exception:
        font = ImageFont.load_default()

    x = pad
    for label, im in resized:
        draw.text((x + 6, pad + 8), label, fill=(240, 244, 250), font=font)
        canvas.paste(im, (x, pad + header_h))
        x += im.width + pad

    canvas.save(out_path, format="JPEG", quality=95, subsampling=0, optimize=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--accounts", nargs="*", default=["phiet.gemini@gmail.com", "swavietnam2024@gmail.com"])
    args = ap.parse_args()

    pre_snaps = {}
    if WAVE4_LAUNCH_REPORT.exists():
        pre_snaps = json.loads(WAVE4_LAUNCH_REPORT.read_text(encoding="utf-8")).get("pre_launch_scheduled_snapshots", {})

    cli = SharedChromeCDPClient(auto_watch=False)
    report: Dict[str, Any] = {
        "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        "accounts": {},
        "remaining_pages": [],
    }
    shot_pairs = []
    try:
        by_email, all_pages = find_tabs_by_email(cli)
        for p in all_pages:
            if p["email"] == "letui010190@gmail.com":
                try:
                    cli.call("Target.closeTarget", {"targetId": p["tid"]}, timeout=8.0)
                    print(f"Closed leftover letui tab: {p['tid']}")
                except Exception:
                    pass

        all_targets = [
            ("phiet.gemini@gmail.com", "verify_phiet_gemini_scheduled.jpg"),
            ("swavietnam2024@gmail.com", "verify_swa2024_scheduled.jpg"),
        ]
        want = {a.lower() for a in args.accounts}
        targets = [(e, s) for (e, s) in all_targets if e in want]
        for email, shot_name in targets:
            tid = by_email.get(email)
            if not tid:
                raise RuntimeError(f"Thiếu tab nền của {email}")
            att = cli.call("Target.attachToTarget", {"targetId": tid, "flatten": True}, timeout=10.0)
            sid = att["result"]["sessionId"]
            try:
                cli.call("Page.enable", {}, session_id=sid, timeout=10.0)
                eval_js(cli, sid, "location.assign('https://gemini.google.com/scheduled')")
                time.sleep(2.0)
                cli.call("Page.reload", {"ignoreCache": True}, session_id=sid, timeout=15.0)
                time.sleep(2.0)
                wait_scheduled_loaded(cli, sid, timeout_s=30.0)

                rows = get_rows_snapshot(cli, sid)
                active = [r for r in rows if r["is_active"]]
                paused = [r for r in rows if r["is_paused"]]

                pre_active = set(pre_snaps.get(email, {}).get("active_titles", EXPECTED_NON_DANANG[email]))
                preserved_old = [t for t in EXPECTED_NON_DANANG[email] if any(r["title"].strip() == t for r in active)]
                dalat_active = [r["title"] for r in active if any(k in r["title"].lower() for k in ("đà lạt", "da lat", "dalat"))]
                new_danang = [
                    {"title": r["title"], "lines": r["lines"]}
                    for r in active
                    if r["title"].strip() not in pre_active and r["title"].strip() not in EXPECTED_NON_DANANG[email]
                ]

                shot_p = OUT_DIR / shot_name
                im = capture_jpg(cli, sid, shot_p)
                shot_pairs.append((f"{email} | Active={len(active)} | New Danang={len(new_danang)}", im))

                # Khôi phục tab nền về /app sạch sẽ
                eval_js(cli, sid, "location.assign('https://gemini.google.com/app')")
                time.sleep(1.5)

                report["accounts"][email] = {
                    "active_total": len(active),
                    "paused_total": len(paused),
                    "preserved_expected_old_count": f"{len(preserved_old)}/{len(EXPECTED_NON_DANANG[email])}",
                    "dalat_active": dalat_active,
                    "new_danang_active_count": len(new_danang),
                    "new_danang_active": new_danang,
                    "all_active_titles": [r["title"] for r in active],
                    "screenshot": str(shot_p),
                }
                print(
                    f"[{email}] Active={len(active)} (New Danang={len(new_danang)}, Preserved Old={len(preserved_old)}/{len(EXPECTED_NON_DANANG[email])}, Dalat={len(dalat_active)})"
                )
            finally:
                cli.call("Target.detachFromTarget", {"sessionId": sid}, timeout=5.0)

        cs_path = OUT_DIR / "contact_sheet_danang_continuous.jpg"
        make_contact_sheet(shot_pairs, cs_path)
        report["contact_sheet"] = str(cs_path)

        # Kiểm tra danh sách tab còn lại
        tgs_end = cli.call("Target.getTargets", timeout=12.0)["result"]["targetInfos"]
        report["remaining_pages"] = [
            {"tid": t["targetId"], "ctx": t.get("browserContextId"), "url": t.get("url"), "title": t.get("title")}
            for t in tgs_end if t.get("type") == "page"
        ]
    finally:
        cli.close()

    FINAL_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"SAVED_FINAL_REPORT={FINAL_REPORT}")


if __name__ == "__main__":
    main()
