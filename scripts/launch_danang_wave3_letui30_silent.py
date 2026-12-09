# -*- coding: utf-8 -*-
"""
Kích hoạt 30 luồng Wave 3 (LT01..LT30) trên tài khoản letui010190@gmail.com
theo chuẩn 100% CHẠY NGẦM KHÔNG CHIẾM CHUỘT HAY CƯỚP MÀN HÌNH (Zero-Focus):
- Dùng DUY NHẤT 01 tab nền Gemini đang mở sẵn của letui010190@gmail.com.
- Tuyệt đối KHÔNG mở tab mới (window.open / Target.createTarget), KHÔNG activateTarget,
  KHÔNG bringToFront, KHÔNG focus(), KHÔNG Input.insertText, KHÔNG auto_watch, KHÔNG innerHTML.
- Bấm thuần DOM nút 'Nhiệm vụ' (nếu có), chọn 'Carbon' (hoặc giữ 'Neon'), chèn <p> qua replaceChildren(),
  bấm Gửi, đợi server trả /app/<cid> mới rồi ghi vào WAVE3_LETUI_LAUNCH_REPORT.json.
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
from typing import Any, Dict, List

print = functools.partial(print, flush=True)

sys.path.insert(0, r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\MARKDOWN\scripts")
from chrome_cdp_guardian import SharedChromeCDPClient

DRIVE_PROJ = Path(r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\DANANG_3D_DIGITAL_TWIN")
WAVE3_DIR = DRIVE_PROJ / "00_STATE" / "prompts" / "wave3_letui_30x"
MANIFEST_PATH = WAVE3_DIR / "DANANG_WAVE3_LETUI_MANIFEST.json"
REPORT_PATH = WAVE3_DIR / "WAVE3_LETUI_LAUNCH_REPORT.json"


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


def find_letui_tab(cli: SharedChromeCDPClient, target_email: str) -> str:
    tgs = cli.call("Target.getTargets", timeout=15.0)["result"]["targetInfos"]
    for t in tgs:
        if t.get("type") != "page":
            continue
        u = t.get("url") or ""
        if "gemini.google.com" not in u or "/usage" in u:
            continue
        att = cli.call("Target.attachToTarget", {"targetId": t["targetId"], "flatten": True}, timeout=8.0)
        sid = att["result"]["sessionId"]
        try:
            em = eval_js(cli, sid, "(window.WIZ_global_data || {}).oPEP7c || ''") or ""
            if em.lower() == target_email.lower():
                return t["targetId"]
        finally:
            cli.call("Target.detachFromTarget", {"sessionId": sid}, timeout=5.0)
    raise RuntimeError(f"Không tìm thấy tab Gemini Web đang mở của {target_email}")


def ensure_fresh_new_chat(cli: SharedChromeCDPClient, sid: str) -> str:
    cur_st = eval_js(
        cli,
        sid,
        """(() => {
            const ed = document.querySelector('rich-textarea .ql-editor, .ql-editor[contenteditable="true"]');
            const resps = document.querySelectorAll('model-response, response-container').length;
            const txt = ed ? (ed.innerText || '').trim() : '';
            return {href: location.href, ready: !!ed, blank: txt.length === 0 && resps === 0};
        })()""",
    ) or {}
    old_href = cur_st.get("href", "")
    # Nếu đang ở sẵn trang /app sạch chưa chat gì thì dùng luôn
    if cur_st.get("ready") and cur_st.get("blank") and old_href.rstrip("/").endswith("/app"):
        return old_href

    clicked = eval_js(
        cli,
        sid,
        """(() => {
            const nc = document.querySelector('a[aria-label="Cuộc trò chuyện mới"], a[aria-label="New chat"], button[aria-label="Cuộc trò chuyện mới"], button[aria-label="New chat"]');
            if (nc) { nc.click(); return true; }
            return false;
        })()""",
    )
    if not clicked:
        eval_js(cli, sid, "location.assign('https://gemini.google.com/app')")

    for _ in range(32):
        time.sleep(0.45)
        st = eval_js(
            cli,
            sid,
            """(() => {
                const ed = document.querySelector('rich-textarea .ql-editor, .ql-editor[contenteditable="true"]');
                const sn = !!(window.WIZ_global_data || {}).SNlM0e;
                const resps = document.querySelectorAll('model-response, response-container').length;
                const empty = ed ? (ed.innerText || '').trim().length === 0 : false;
                return {href: location.href, ok: !!(ed && sn && empty && resps === 0)};
            })()""",
        ) or {}
        if st.get("ok"):
            time.sleep(0.35)
            return st.get("href", "")
    return eval_js(cli, sid, "location.href") or ""


def send_prompt_silent(cli: SharedChromeCDPClient, sid: str, prompt_text: str) -> Dict[str, Any]:
    # 1. Chọn chế độ Nhiệm vụ (hoặc Tasks) nếu có segmented button
    tasks_clicked = eval_js(
        cli,
        sid,
        """(() => {
            const btns = Array.from(document.querySelectorAll('.gem-segmented-button-action, button, [role="tab"]'));
            const tbtn = btns.find(b => {
                const t = (b.innerText || b.getAttribute('aria-label') || '').trim().toLowerCase();
                return t === 'nhiệm vụ' || t === 'tasks' || t === 'agent';
            });
            if (tbtn) { tbtn.click(); return (tbtn.innerText || '').trim(); }
            return '';
        })()""",
    ) or ""
    if tasks_clicked:
        time.sleep(0.45)
        eval_js(cli, sid, "Array.from(document.querySelectorAll('button')).find(x => ['tiếp tục', 'continue', 'tôi đồng ý', 'bắt đầu'].includes((x.innerText || '').trim().toLowerCase()))?.click()")
        time.sleep(0.3)

    # 2. Chọn model: ưu tiên Carbon, fallback giữ Neon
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

    # 3. Chèn text thuần DOM (replaceChildren, KHÔNG innerHTML, KHÔNG focus())
    payload_js = json.dumps(prompt_text, ensure_ascii=False)
    ins = eval_js(
        cli,
        sid,
        f"""(() => {{
            const txt = {payload_js};
            const ed = document.querySelector('rich-textarea .ql-editor, .ql-editor[contenteditable="true"]');
            if (!ed) return {{ok: false}};
            ed.replaceChildren();
            for (const line of txt.split('\\n')) {{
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

    time.sleep(0.4)
    sent = eval_js(
        cli,
        sid,
        """(() => {
            const area = document.querySelector('input-area-v2') || document;
            const btns = Array.from(area.querySelectorAll('button'));
            const sb = btns.find(b => {
                const ar = (b.getAttribute('aria-label') || '').toLowerCase();
                const ic = (b.querySelector('mat-icon')?.getAttribute('fonticon') || b.querySelector('mat-icon')?.innerText || '').toLowerCase();
                return (ar === 'gửi tin nhắn' || ar === 'send message' || ic === 'arrow_upward' || ic === 'send')
                    && !b.disabled && b.getAttribute('aria-disabled') !== 'true';
            });
            if (!sb) return false;
            sb.click();
            return true;
        })()""",
    )
    if not sent:
        raise RuntimeError("Nút Gửi bị vô hiệu hóa hoặc không bấm được")

    # 4. Đợi nhận /app/<cid> mới & tự bấm Tiếp tục (nếu bật lại popup) hoặc Allow Drive
    cid = ""
    allow_drive = "Chưa hỏi"
    t0 = time.time()
    while time.time() - t0 < 16.0:
        time.sleep(1.2)
        st = eval_js(
            cli,
            sid,
            """(() => {
                const cont = Array.from(document.querySelectorAll('button')).find(x => ['tiếp tục', 'continue'].includes((x.innerText || '').trim().toLowerCase()));
                if (cont && !cont.disabled) cont.click();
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
                return {href: location.href, clickedAllow};
            })()""",
        ) or {}
        m = re.search(r"/app/([0-9a-f]+)", st.get("href", ""))
        if m:
            cid = m.group(1)
        if st.get("clickedAllow"):
            allow_drive = st["clickedAllow"]
        if cid and (time.time() - t0 >= 4.0) and not st.get("clickedAllow"):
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
    ap.add_argument("--tabs", nargs="*", default=[], help="Chỉ chạy các mã LT01..LT30 cụ thể")
    args = ap.parse_args()

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    target_email = manifest["target_email"]
    specs = manifest["tabs"]
    if args.tabs:
        want = set(args.tabs)
        specs = [s for s in specs if s["tab_code"] in want]

    by_code: Dict[str, Dict[str, Any]] = {}
    if REPORT_PATH.exists():
        old = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
        by_code = {r["tab_code"]: r for r in old.get("tabs", []) if r.get("cid")}

    cli = SharedChromeCDPClient(auto_watch=False)
    try:
        bg_tid = find_letui_tab(cli, target_email)
        print(f"LETUI_BG_TAB_READY tid={bg_tid[:8]} email={target_email}")
        att = cli.call("Target.attachToTarget", {"targetId": bg_tid, "flatten": True}, timeout=10.0)
        sid = att["result"]["sessionId"]
        try:
            for spec in specs:
                tc = spec["tab_code"]
                if tc in by_code:
                    print(f"[{tc}] Đã có cid={by_code[tc]['cid']}, bỏ qua.")
                    continue
                prompt_text = (WAVE3_DIR / spec["file"]).read_text(encoding="utf-8")
                ensure_fresh_new_chat(cli, sid)
                res = send_prompt_silent(cli, sid, prompt_text)
                rec = {
                    "tab_code": tc,
                    "task_id": spec["task_id"],
                    "lane": spec["lane"],
                    "chat_name": spec["chat_name"],
                    **res,
                }
                by_code[tc] = rec
                ordered = [by_code[s["tab_code"]] for s in manifest["tabs"] if s["tab_code"] in by_code]
                REPORT_PATH.write_text(
                    json.dumps(
                        {
                            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
                            "target_email": target_email,
                            "total_dispatched": len(ordered),
                            "tabs": ordered,
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                print(f"[{tc}] DISPATCHED cid={rec['cid']} mode={rec['tasks_mode_clicked']!r} model={rec['model_ui']} url={rec['url']}")
        finally:
            cli.call("Target.detachFromTarget", {"sessionId": sid}, timeout=5.0)
    finally:
        cli.close()
    print(f"WAVE3_LETUI_DONE total={len(by_code)}")


if __name__ == "__main__":
    main()
