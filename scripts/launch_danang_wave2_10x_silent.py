# -*- coding: utf-8 -*-
"""
Kích hoạt thêm 10 luồng Wave 2 (DN07..DN16) trên tài khoản ai.swavietnam@gmail.com
bằng kỹ thuật 100% CHẠY NGẦM KHÔNG CHIẾM CHUỘT HAY CƯỚP MÀN HÌNH (Zero-Focus):
- Sử dụng DUY NHẤT 01 tab nền đang rảnh của Gemini Web (KHÔNG mở 10 tab mới,
  KHÔNG gọi window.open, Target.createTarget, Target.activateTarget, Page.bringToFront,
  Emulation.setFocusEmulationEnabled, element.focus(), Input.insertText, auto_watch).
- Đổi sang trang New chat trong chính tab nền đó bằng thuần DOM JS, chọn Carbon (và
  nút Tasks/Agent/Nhiệm vụ nếu có), chèn prompt thuần DOM, bấm Gửi, chờ server trả
  /app/<cid> mới rồi ghi báo cáo ngay.
"""

from __future__ import annotations

import argparse
import functools
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

print = functools.partial(print, flush=True)

sys.path.insert(0, r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\MARKDOWN\scripts")
from chrome_cdp_guardian import SharedChromeCDPClient

DRIVE_PROJ = Path(r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\DANANG_3D_DIGITAL_TWIN")
WAVE2_DIR = DRIVE_PROJ / "00_STATE" / "prompts" / "wave2_danang_10x"
WAVE1_REPORT = DRIVE_PROJ / "00_STATE" / "prompts" / "wave1_danang" / "LAUNCH_REPORT.json"
MANIFEST_PATH = WAVE2_DIR / "DANANG_WAVE2_MANIFEST.json"
REPORT_PATH = WAVE2_DIR / "WAVE2_LAUNCH_REPORT.json"


def eval_js(cli: SharedChromeCDPClient, sid: str, expr: str, timeout: float = 20.0) -> Any:
    r = cli.call(
        "Runtime.evaluate",
        {"expression": expr, "returnByValue": True, "userGesture": False},
        session_id=sid,
        timeout=timeout,
    )
    if r.get("error"):
        raise RuntimeError(r["error"])
    res = r.get("result", {})
    if res.get("exceptionDetails"):
        raise RuntimeError(res["exceptionDetails"])
    return res.get("result", {}).get("value")


def pick_single_background_gemini_tab(cli: SharedChromeCDPClient, target_email: str) -> str:
    """Chọn duy nhất 1 tab nền Gemini đã hoàn thành (ưu tiên DN01) — tuyệt đối không đụng /usage hay tab đang busy."""
    tgs = cli.call("Target.getTargets", timeout=15.0)["result"]["targetInfos"]
    by_id = {t["targetId"]: t for t in tgs if t.get("type") == "page"}

    # Ưu tiên tab DN01 hoặc DN03 đã xong từ Wave 1
    candidates: List[str] = []
    if WAVE1_REPORT.exists():
        w1 = json.loads(WAVE1_REPORT.read_text(encoding="utf-8"))
        for code in ("DN01", "DN03", "DN06"):
            for r in w1.get("tabs", []):
                if r.get("tab_code") == code and r.get("target_id") in by_id:
                    t = by_id[r["target_id"]]
                    if "/usage" not in (t.get("url") or ""):
                        candidates.append(r["target_id"])

    for tid, t in by_id.items():
        u = t.get("url") or ""
        if "gemini.google.com/app" in u and "/usage" not in u and tid not in candidates:
            candidates.append(tid)

    for tid in candidates:
        att = cli.call("Target.attachToTarget", {"targetId": tid, "flatten": True}, timeout=8.0)
        sid = att["result"]["sessionId"]
        try:
            info = eval_js(
                cli,
                sid,
                """(() => ({
                    email: (window.WIZ_global_data || {}).oPEP7c || '',
                    stop: !!document.querySelector('button[aria-label*="Ngừng"], button[aria-label*="Stop"], button mat-icon[fonticon="stop"]'),
                    url: location.href
                }))()""",
            ) or {}
            if (info.get("email") or "").lower() == target_email.lower() and not info.get("stop"):
                return tid
        finally:
            cli.call("Target.detachFromTarget", {"sessionId": sid}, timeout=5.0)
    raise RuntimeError(f"Không tìm thấy tab Gemini nền nào đang rảnh của {target_email}")


def open_new_chat_in_same_tab(cli: SharedChromeCDPClient, sid: str) -> None:
    """Chuyển sang cuộc trò chuyện mới trong chính tab nền (không mở tab mới, không focus)."""
    old_url = eval_js(cli, sid, "location.href") or ""
    clicked = eval_js(
        cli,
        sid,
        """(() => {
            const nc = document.querySelector('a[aria-label="New chat"], a[aria-label="Cuộc trò chuyện mới"], button[aria-label="New chat"]');
            if (nc) { nc.click(); return true; }
            return false;
        })()""",
    )
    if not clicked:
        eval_js(cli, sid, "location.assign('https://gemini.google.com/app')")

    for _ in range(30):
        time.sleep(0.45)
        st = eval_js(
            cli,
            sid,
            """(() => {
                const ed = document.querySelector('rich-textarea .ql-editor, .ql-editor[contenteditable="true"]');
                const sn = !!(window.WIZ_global_data || {}).SNlM0e;
                return {href: location.href, ready: !!(ed && sn), empty: ed ? (ed.innerText || '').trim().length === 0 : false};
            })()""",
        ) or {}
        if st.get("ready") and st.get("empty") and (st.get("href") != old_url or "/app" == st.get("href", "").split("gemini.google.com")[-1]):
            time.sleep(0.4)
            return
    time.sleep(0.6)


def select_mode_and_send_dom(cli: SharedChromeCDPClient, sid: str, prompt_text: str) -> Dict[str, Any]:
    # 1. Thử chọn chế độ Tasks/Agent/Nhiệm vụ nếu có nút trên trang New chat
    tasks_clicked = eval_js(
        cli,
        sid,
        """(() => {
            const btns = Array.from(document.querySelectorAll('.gem-segmented-button-action, button, [role="tab"]'));
            const tbtn = btns.find(b => {
                const t = (b.innerText || b.getAttribute('aria-label') || '').trim().toLowerCase();
                return t === 'tasks' || t === 'nhiệm vụ' || t === 'agent' || t.includes('scheduled task');
            });
            if (tbtn) { tbtn.click(); return (tbtn.innerText || tbtn.getAttribute('aria-label') || '').trim(); }
            return '';
        })()""",
    ) or ""
    if tasks_clicked:
        time.sleep(0.4)
        eval_js(cli, sid, "Array.from(document.querySelectorAll('button')).find(x => ['không, cảm ơn', 'no thanks', 'no, thanks'].includes((x.innerText || '').trim().toLowerCase()))?.click()")
        time.sleep(0.25)

    # 2. Đảm bảo đang chọn Carbon
    cur_mode = eval_js(cli, sid, "document.querySelector('[data-test-id=\"bard-mode-menu-button\"]')?.innerText?.trim() || ''") or ""
    if "carbon" not in cur_mode.lower():
        eval_js(cli, sid, "document.querySelector('[data-test-id=\"bard-mode-menu-button\"]')?.click()")
        time.sleep(0.4)
        eval_js(
            cli,
            sid,
            """(() => {
                const c = document.querySelector('[data-test-id="bard-mode-option-95a4c0abcba24364"]');
                if (c) { c.click(); return; }
                const opts = Array.from(document.querySelectorAll('[role="menuitem"], [data-test-id^="bard-mode-option-"]'));
                const best = opts.find(o => /carbon|pro|thinking|tư duy/i.test(o.innerText || ''));
                if (best) best.click();
            })()""",
        )
        time.sleep(0.3)
        cur_mode = eval_js(cli, sid, "document.querySelector('[data-test-id=\"bard-mode-menu-button\"]')?.innerText?.trim() || ''") or ""

    # 3. Chèn text thuần DOM (không focus()) vào Quill editor
    payload_js = json.dumps(prompt_text, ensure_ascii=False)
    ins = eval_js(
        cli,
        sid,
        f"""(() => {{
            const txt = {payload_js};
            const ed = document.querySelector('rich-textarea .ql-editor, .ql-editor[contenteditable="true"]');
            if (!ed) return {{ok: false, reason: 'no_editor'}};
            // Tạo đoạn <p> sạch chuẩn Quill không dùng innerHTML (tránh TrustedHTML) và không dùng focus()
            ed.replaceChildren();
            const lines = txt.split('\\n');
            for (const line of lines) {{
                const p = document.createElement('p');
                if (line.length) p.textContent = line;
                else p.appendChild(document.createElement('br'));
                ed.appendChild(p);
            }}
            ed.classList.remove('ql-blank');
            ed.dispatchEvent(new InputEvent('input', {{ bubbles: true, cancelable: true, inputType: 'insertFromPaste', data: txt }}));
            ed.dispatchEvent(new Event('change', {{ bubbles: true }}));
            return {{ok: true, len: (ed.innerText || '').length}};
        }})()""",
    )
    if not ins or not ins.get("ok"):
        raise RuntimeError(f"Không chèn được prompt thuần DOM: {ins}")

    time.sleep(0.45)
    sent = eval_js(
        cli,
        sid,
        """(() => {
            const btns = Array.from(document.querySelectorAll('button'));
            const sb = btns.find(b => {
                const ar = (b.getAttribute('aria-label') || '').toLowerCase();
                const ic = (b.querySelector('mat-icon')?.getAttribute('fonticon') || b.querySelector('mat-icon')?.innerText || '').toLowerCase();
                const cls = (b.className || '').toLowerCase();
                return (ic.includes('arrow_upward') || ic.includes('send') || cls.includes('send') || ar.includes('gửi') || ar.includes('send'))
                    && !b.disabled && b.getAttribute('aria-disabled') !== 'true';
            });
            if (!sb) return false;
            sb.click();
            return true;
        })()""",
    )
    if not sent:
        raise RuntimeError("Nút Gửi chưa kích hoạt hoặc không bấm được")

    # 4. Chờ nhận /app/<cid> mới & tự bấm Allow nếu hỏi Drive trong 16s đầu
    cid = ""
    allow_drive = "Chưa hỏi"
    t0 = time.time()
    while time.time() - t0 < 18.0:
        time.sleep(1.5)
        st = eval_js(
            cli,
            sid,
            """(() => {
                const cards = Array.from(document.querySelectorAll('remy-confirmation-card-v2'));
                const scope = cards.length ? cards[cards.length - 1] : null;
                let clickedAllow = '';
                if (scope) {
                    const b = Array.from(scope.querySelectorAll('button')).find(x => {
                        const t = (x.innerText || '').trim().toLowerCase();
                        return t === 'cho phép cuộc trò chuyện này' || t === 'allow for this chat' || t === 'allow always for this chat';
                    });
                    if (b && !b.disabled) { b.click(); clickedAllow = b.innerText.trim(); }
                }
                const stop = !!document.querySelector('button[aria-label*="Ngừng"], button[aria-label*="Stop"], button mat-icon[fonticon="stop"]');
                const respCount = document.querySelectorAll('model-response, response-container').length;
                return {href: location.href, stop, respCount, clickedAllow};
            })()""",
        ) or {}
        m = re.search(r"/app/([0-9a-f]+)", st.get("href", ""))
        if m:
            cid = m.group(1)
        if st.get("clickedAllow"):
            allow_drive = st["clickedAllow"]
        # Sau khi đã có cid mới và thấy model bắt đầu tạo phản hồi (hoặc hết 6s), chuyển tiếp luồng kế tiếp!
        if cid and (time.time() - t0 >= 5.0) and not st.get("clickedAllow"):
            break

    return {
        "cid": cid,
        "url": f"https://gemini.google.com/app/{cid}" if cid else "",
        "model_ui": cur_mode,
        "tasks_mode_clicked": tasks_clicked,
        "allow_drive": allow_drive,
        "status": "DISPATCHED_RUNNING" if cid else "SENT_PENDING_CID",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tabs", nargs="*", default=[], help="Chỉ chạy một số tab DN07..DN16")
    args = ap.parse_args()

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    target_email = manifest["target_email"]
    specs = manifest["tabs"]
    if args.tabs:
        want = set(args.tabs)
        specs = [s for s in specs if s["tab_code"] in want]

    results: List[Dict[str, Any]] = []
    if REPORT_PATH.exists():
        old = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
        # Giữ lại các tab đã có cid thành công nếu chạy tiếp
        by_code = {r["tab_code"]: r for r in old.get("tabs", []) if r.get("cid")}
    else:
        by_code = {}

    cli = SharedChromeCDPClient(auto_watch=False)
    try:
        bg_tid = pick_single_background_gemini_tab(cli, target_email)
        print(f"SILENT_BG_TAB_READY tid={bg_tid[:8]} email={target_email}")
        att = cli.call("Target.attachToTarget", {"targetId": bg_tid, "flatten": True}, timeout=10.0)
        sid = att["result"]["sessionId"]
        try:
            for spec in specs:
                tc = spec["tab_code"]
                if tc in by_code:
                    results.append(by_code[tc])
                    print(f"[{tc}] Đã có cid={by_code[tc]['cid']}, bỏ qua.")
                    continue
                prompt_text = (WAVE2_DIR / spec["file"]).read_text(encoding="utf-8")
                open_new_chat_in_same_tab(cli, sid)
                res = select_mode_and_send_dom(cli, sid, prompt_text)
                rec = {
                    "tab_code": tc,
                    "action_name": spec["action_name"],
                    "chat_name": spec["chat_name"],
                    "task_ids": spec["task_ids"],
                    "lane": spec["lane"],
                    "target_id_used": bg_tid,
                    **res,
                }
                by_code[tc] = rec
                results = [by_code[s["tab_code"]] for s in manifest["tabs"] if s["tab_code"] in by_code]
                REPORT_PATH.write_text(
                    json.dumps(
                        {
                            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
                            "target_email": target_email,
                            "total_wave2_dispatched": len(results),
                            "tabs": results,
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                print(f"[{tc}] DISPATCHED cid={rec['cid']} model={rec['model_ui']} tasks={rec['tasks_mode_clicked']!r} url={rec['url']}")
        finally:
            cli.call("Target.detachFromTarget", {"sessionId": sid}, timeout=5.0)
    finally:
        cli.close()
    print(f"WAVE2_10X_DONE total={len(results)}")


if __name__ == "__main__":
    main()
