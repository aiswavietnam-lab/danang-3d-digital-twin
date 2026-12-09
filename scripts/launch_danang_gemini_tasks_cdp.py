# -*- coding: utf-8 -*-
"""
Kích hoạt giao việc chạy ngầm 100% (Zero-Focus-Steal) cho 6 luồng Gemini Web (DANANG_3D_DIGITAL_TWIN Wave 1)
qua Chrome CDP (`chrome_cdp_guardian.py`):
- Tuyệt đối KHÔNG dùng window.open, Target.activateTarget, Page.bringToFront,
  Emulation.setFocusEmulationEnabled, element.focus(), hay Input.insertText.
- Mọi thao tác mở tab dùng Target.createTarget(background=True); mọi nhập liệu & bấm nút dùng thuần DOM JS.
- Tuyệt đối KHÔNG xóa Scheduled Actions cũ của các dự án trước (HCMC, Đà Lạt, Huế).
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
WAVE1_DIR = DRIVE_PROJ / "00_STATE" / "prompts" / "wave1_danang"
LOCKS_DIR = DRIVE_PROJ / "00_STATE" / "locks"
MANIFEST_PATH = WAVE1_DIR / "DANANG_DISPATCH_MANIFEST.json"
REPORT_PATH = WAVE1_DIR / "LAUNCH_REPORT.json"

MANUAL_FALLBACK_PROMPT = (
    "Nếu hệ thống đã đạt giới hạn tối đa Scheduled Actions đang hoạt động, bỏ qua bước tạo lịch tự động "
    "và thực thi ngay 01 lượt trực tiếp cho đúng 01 TASK_ID khả dụng ưu tiên của bạn trên TASK_BOARD.json "
    "(tạo file khóa .lock.json trong 00_STATE/locks, thu thập dữ liệu / dựng sản phẩm 1:1, upload lên Drive và ghi _result.json + .released.json)."
)
FOLLOWUP_PROMPT = "Tiếp tục thực thi trọn vẹn nhiệm vụ 1:1 hiện tại và nộp kết quả lên Google Drive."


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


def find_target_context(cli: SharedChromeCDPClient, target_email: str):
    tgs = cli.call("Target.getTargets", timeout=20.0)["result"]["targetInfos"]
    by_ctx: Dict[str, List[Dict[str, Any]]] = {}
    for t in tgs:
        if t.get("type") == "page":
            by_ctx.setdefault(t.get("browserContextId", ""), []).append(t)

    for ctx, items in by_ctx.items():
        for it in items:
            if "gemini.google.com" in it.get("url", ""):
                att = cli.call("Target.attachToTarget", {"targetId": it["targetId"], "flatten": True}, timeout=12.0)
                sid = att["result"]["sessionId"]
                try:
                    info = eval_js(cli, sid, "(() => ({email: (window.WIZ_global_data || {}).oPEP7c || ''}))()") or {}
                    if (info.get("email") or "").lower() == target_email.lower():
                        return ctx, it["targetId"], items
                finally:
                    cli.call("Target.detachFromTarget", {"sessionId": sid}, timeout=5.0)
    raise RuntimeError(f"Không tìm thấy cửa sổ Chrome CDP đang đăng nhập {target_email}")


def send_chat_text_dom(cli: SharedChromeCDPClient, sid: str, text: str) -> None:
    """Nhập liệu & bấm Gửi thuần DOM JS — tuyệt đối không focus() hay Input.insertText."""
    js_payload = json.dumps(text, ensure_ascii=False)
    ok = eval_js(
        cli,
        sid,
        f"""(() => {{
            const txt = {js_payload};
            const ed = document.querySelector('rich-textarea .ql-editor, .ql-editor[contenteditable="true"]');
            if (!ed) return false;
            ed.textContent = txt;
            ed.dispatchEvent(new InputEvent('input', {{ bubbles: true, cancelable: true, data: txt, inputType: 'insertText' }}));
            ed.dispatchEvent(new Event('change', {{ bubbles: true }}));
            return true;
        }})()""",
    )
    if not ok:
        raise RuntimeError("Không tìm thấy ô nhập .ql-editor trên Gemini Web")
    time.sleep(0.5)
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
        raise RuntimeError("Không bấm được nút Gửi trên Gemini Web")


def rename_chat_ui_dom(cli: SharedChromeCDPClient, sid: str, cid: str, new_title: str) -> bool:
    if not cid:
        return False
    eval_js(
        cli,
        sid,
        """(() => {
            const openBtn = document.querySelector('button[aria-label="Mở thanh bên"], button[aria-label*="Open menu"]');
            if (openBtn && openBtn.offsetParent !== null) openBtn.click();
        })()""",
    )
    time.sleep(0.4)
    opened = eval_js(
        cli,
        sid,
        f"""(() => {{
            const topBtn = document.querySelector('button[aria-label*="Mở trình đơn thao tác"], button[aria-label*="Conversation actions"]');
            if (topBtn && topBtn.offsetParent !== null) {{ topBtn.click(); return 'top'; }}
            const item = document.querySelector('[data-conversation-id="c_{cid}"]');
            if (item) {{
                const btn = item.querySelector('[data-test-id="actions-menu-button"] button, button[aria-label*="Lựa chọn khác"]');
                if (btn) {{ btn.click(); return 'sidebar'; }}
            }}
            return '';
        }})()""",
    )
    if not opened:
        return False
    time.sleep(0.35)
    clicked_ren = eval_js(
        cli,
        sid,
        """(() => {
            const items = Array.from(document.querySelectorAll('[role="menuitem"], button'));
            const rn = items.find(el => {
                const t = (el.innerText || '').trim().toLowerCase();
                return t === 'đổi tên' || t === 'rename';
            });
            if (rn) { rn.click(); return true; }
            return false;
        })()""",
    )
    if not clicked_ren:
        return False
    time.sleep(0.35)
    title_js = json.dumps(new_title, ensure_ascii=False)
    set_ok = eval_js(
        cli,
        sid,
        f"""(() => {{
            const inp = document.querySelector('mat-dialog-container input, [role="dialog"] input');
            if (!inp) return false;
            const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
            setter.call(inp, {title_js});
            inp.dispatchEvent(new Event('input', {{ bubbles: true }}));
            inp.dispatchEvent(new Event('change', {{ bubbles: true }}));
            return true;
        }})()""",
    )
    if not set_ok:
        return False
    time.sleep(0.25)
    saved = eval_js(
        cli,
        sid,
        """(() => {
            const btns = Array.from(document.querySelectorAll('mat-dialog-container button, [role="dialog"] button'));
            const ok = btns.find(b => {
                const t = (b.innerText || '').trim().toLowerCase();
                return t === 'đổi tên' || t === 'lưu' || t === 'rename' || t === 'save';
            });
            if (ok && !ok.disabled) { ok.click(); return true; }
            return false;
        })()""",
    )
    return bool(saved)


def snapshot_locks() -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    if LOCKS_DIR.exists():
        for p in LOCKS_DIR.glob("*.lock.json"):
            try:
                out[p.name] = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                out[p.name] = {}
    return out


def open_and_send_tab(cli: SharedChromeCDPClient, ctx: str, tab: Dict[str, Any]) -> Dict[str, Any]:
    tab_code = tab["tab_code"]
    prompt_text = (WAVE1_DIR / tab["file"]).read_text(encoding="utf-8")
    print(f"=== Tạo tab nền & gửi [{tab_code}] {tab['chat_name']} ===")

    created = cli.call(
        "Target.createTarget",
        {"url": "https://gemini.google.com/app", "browserContextId": ctx, "background": True},
        timeout=15.0,
    )
    new_tid = created["result"]["targetId"]

    sid = cli.call("Target.attachToTarget", {"targetId": new_tid, "flatten": True})["result"]["sessionId"]
    try:
        cli.call("Page.enable", {}, session_id=sid)
        for _ in range(35):
            time.sleep(0.5)
            if eval_js(cli, sid, "!!(document.querySelector('.ql-editor') && (window.WIZ_global_data || {}).SNlM0e)"):
                time.sleep(0.5)
                break

        eval_js(cli, sid, "Array.from(document.querySelectorAll('.gem-segmented-button-action, button')).find(x => (x.innerText || '').trim() === 'Nhiệm vụ' || (x.innerText || '').includes('Nhiệm vụ'))?.click()")
        time.sleep(0.5)
        eval_js(cli, sid, "Array.from(document.querySelectorAll('button')).find(x => (x.innerText || '').trim() === 'Không, cảm ơn')?.click()")
        time.sleep(0.25)

        eval_js(cli, sid, "document.querySelector('[data-test-id=\"bard-mode-menu-button\"]')?.click()")
        time.sleep(0.45)
        eval_js(
            cli,
            sid,
            """(() => {
                const c = document.querySelector('[data-test-id="bard-mode-option-95a4c0abcba24364"]');
                const n = document.querySelector('[data-test-id="bard-mode-option-797f3d0293f288ad"]');
                if (c || n) { (c || n).click(); return; }
                const opts = Array.from(document.querySelectorAll('[role="menuitem"], [data-test-id^="bard-mode-option-"]'));
                const best = opts.find(o => /pro|carbon|neon|thinking|tư duy/i.test(o.innerText || ''));
                if (best) best.click();
            })()""",
        )
        time.sleep(0.3)
        mode_now = eval_js(cli, sid, "document.querySelector('[data-test-id=\"bard-mode-menu-button\"]')?.innerText?.trim() || ''")
        send_chat_text_dom(cli, sid, prompt_text)
        print(f"[{tab_code}] Sent OK (Model={mode_now}, tid={new_tid[:8]})")
        return {
            "tab_code": tab_code,
            "action_name": tab["action_name"],
            "chat_name": tab["chat_name"],
            "target_id": new_tid,
            "cid": "",
            "url": "",
            "model_ui": mode_now,
            "allow_drive": "Chưa hỏi",
            "scheduled_chip": "",
            "limit_hit": False,
            "manual_fallback_sent": False,
            "followup_sent": False,
            "locked_task": "",
            "worker_id": "",
            "renamed": False,
            "last_msg_at": time.time(),
            "allow_clicked_at": None,
            "done": False,
        }
    finally:
        cli.call("Target.detachFromTarget", {"sessionId": sid})


def poll_all_tabs(cli: SharedChromeCDPClient, states: List[Dict[str, Any]], max_wait_s: float = 60.0) -> None:
    t0 = time.time()
    while time.time() - t0 < max_wait_s:
        elapsed = int(time.time() - t0)
        cur_locks = snapshot_locks()
        all_done = True

        for st_rec in states:
            tc = st_rec["tab_code"]
            prefix = tc.lower() + "_"
            for fn, ld in cur_locks.items():
                wid = str(ld.get("worker_id", ""))
                if wid.startswith(prefix):
                    st_rec["worker_id"] = wid
                    st_rec["locked_task"] = ld.get("task_id") or fn.replace(".lock.json", "")

            if st_rec["done"]:
                continue
            all_done = False

            tid = st_rec["target_id"]
            try:
                att = cli.call("Target.attachToTarget", {"targetId": tid, "flatten": True}, timeout=8.0)
                sid = att["result"]["sessionId"]
            except Exception:
                continue

            try:
                ui = eval_js(
                    cli,
                    sid,
                    r"""(() => {
                        const cards = Array.from(document.querySelectorAll('remy-confirmation-card-v2'));
                        const lastCard = cards.length ? cards[cards.length - 1] : null;
                        const scope = lastCard || document;
                        const sBtns = Array.from(scope.querySelectorAll('button'));
                        const allowChat = sBtns.find(b => {
                            const t = (b.innerText || '').trim().toLowerCase();
                            return t === 'cho phép cuộc trò chuyện này' || t === 'allow for this chat' || t === 'allow always for this chat';
                        });
                        const allowOnce = sBtns.find(b => {
                            const t = (b.innerText || '').trim().toLowerCase();
                            return t === 'cho phép một lần' || t === 'allow once' || t === 'allow' || t === 'cho phép';
                        });
                        const stop = !!document.querySelector('button[aria-label*="Ngừng"], button mat-icon[fonticon="stop"]');
                        const chip = document.querySelector('.remy-scheduled-task-chip');
                        const respTxt = Array.from(document.querySelectorAll('model-response, response-container')).map(r => r.innerText || '').join('\n');
                        return {
                            href: location.href,
                            stop,
                            allowChatFound: !!allowChat,
                            allowChatDis: allowChat ? (!!allowChat.disabled || allowChat.getAttribute('aria-disabled') === 'true') : null,
                            allowOnceFound: !!allowOnce,
                            allowOnceDis: allowOnce ? (!!allowOnce.disabled || allowOnce.getAttribute('aria-disabled') === 'true') : null,
                            chip: chip ? chip.innerText.trim().replace(/\s+/g, ' ') : '',
                            respTail: respTxt.slice(-2600),
                        };
                    })()""",
                )
                m_cid = re.search(r"/app/([0-9a-f]+)", ui["href"])
                if m_cid:
                    st_rec["cid"] = m_cid.group(1)
                    st_rec["url"] = f"https://gemini.google.com/app/{st_rec['cid']}"
                if ui["chip"]:
                    st_rec["scheduled_chip"] = ui["chip"]

                low = (ui["respTail"] or "").lower()
                if any(k in low for k in (
                    "tối đa 10", "maximum of 10", "đã đạt giới hạn", "scheduled actions limit",
                    "quá số lượng lịch", "hạn mức lịch", "limit of active", "giới hạn tác vụ đã lên lịch",
                    "maximum number of scheduled", "too many scheduled", "vượt quá giới hạn lịch",
                    "cannot create more scheduled", "scheduled task limit", "không thể tạo thêm lịch",
                )):
                    st_rec["limit_hit"] = True

                if ui["allowChatFound"] and ui["allowChatDis"] is False:
                    eval_js(
                        cli,
                        sid,
                        """(() => {
                            const cards = Array.from(document.querySelectorAll('remy-confirmation-card-v2'));
                            const scope = cards.length ? cards[cards.length - 1] : document;
                            const b = Array.from(scope.querySelectorAll('button')).find(x => {
                                const t = (x.innerText || '').trim().toLowerCase();
                                return t === 'cho phép cuộc trò chuyện này' || t === 'allow for this chat' || t === 'allow always for this chat';
                            });
                            if (b && !b.disabled) b.click();
                        })()""",
                    )
                    st_rec["allow_drive"] = "Allow (Cho phép cuộc trò chuyện này)"
                    st_rec["allow_clicked_at"] = time.time()
                    print(f"[{tc} +{elapsed}s] Clicked Allow Drive (DOM)!")
                elif ui["allowOnceFound"] and ui["allowOnceDis"] is False:
                    eval_js(
                        cli,
                        sid,
                        """(() => {
                            const cards = Array.from(document.querySelectorAll('remy-confirmation-card-v2'));
                            const scope = cards.length ? cards[cards.length - 1] : document;
                            const b = Array.from(scope.querySelectorAll('button')).find(x => {
                                const t = (x.innerText || '').trim().toLowerCase();
                                return t === 'cho phép một lần' || t === 'allow once' || t === 'allow' || t === 'cho phép';
                            });
                            if (b && !b.disabled) b.click();
                        })()""",
                    )
                    if st_rec["allow_drive"] == "Chưa hỏi":
                        st_rec["allow_drive"] = "Allow once"
                    st_rec["allow_clicked_at"] = time.time()
                    print(f"[{tc} +{elapsed}s] Clicked Allow once (DOM)!")
                elif not ui["stop"] and (time.time() - st_rec["last_msg_at"] > 12.0):
                    if st_rec["limit_hit"] and not st_rec["manual_fallback_sent"]:
                        print(f"[{tc} +{elapsed}s] Chạm giới hạn lịch -> Gửi Manual Fallback (DOM)!")
                        send_chat_text_dom(cli, sid, MANUAL_FALLBACK_PROMPT)
                        st_rec["manual_fallback_sent"] = True
                        st_rec["last_msg_at"] = time.time()
                    elif ("đang chờ bạn cung cấp thông tin" in low or "waiting for your input" in low) and not st_rec["followup_sent"]:
                        send_chat_text_dom(cli, sid, FOLLOWUP_PROMPT)
                        st_rec["followup_sent"] = True
                        st_rec["last_msg_at"] = time.time()

                st_rec["resp_summary"] = " ".join((ui["respTail"] or "").splitlines()[-6:])[:320]
                if st_rec["locked_task"]:
                    st_rec["done"] = True
            finally:
                cli.call("Target.detachFromTarget", {"sessionId": sid}, timeout=5.0)

        save_report(states)
        if all_done or time.time() - t0 >= max_wait_s:
            break
        time.sleep(8.0)


def save_report(states: List[Dict[str, Any]]) -> None:
    clean = []
    for s in states:
        item = {k: v for k, v in s.items() if k not in ("last_msg_at", "allow_clicked_at", "done")}
        item["status"] = (
            "LOCKED_AND_RUNNING" if s.get("locked_task")
            else ("LIMIT_MANUAL_ACTIVE" if s.get("limit_hit")
            else ("DRIVE_ALLOWED" if s.get("allow_clicked_at")
            else ("SCHEDULED_OR_RUNNING" if s.get("cid") else "OPENED")))
        )
        clean.append(item)
    REPORT_PATH.write_text(
        json.dumps(
            {
                "updated_at_utc": datetime.now(timezone.utc).isoformat(),
                "target_email": "ai.swavietnam@gmail.com",
                "launched_count": len(clean),
                "tabs": clean,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tabs", nargs="*", default=[], help="Mở thêm các tab mới ở chế độ background=True")
    ap.add_argument("--include-existing", action="store_true", help="Theo dõi các tab đã ghi trong LAUNCH_REPORT.json")
    ap.add_argument("--wait-sec", type=float, default=60.0)
    args = ap.parse_args()

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    target_email = manifest["target_email"]
    tabs_by_code = {t["tab_code"]: t for t in manifest["tabs"]}

    states: List[Dict[str, Any]] = []
    seen_codes = set()
    if args.include_existing and REPORT_PATH.exists():
        old = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
        for rec in old.get("tabs", []):
            seen_codes.add(rec["tab_code"])
            states.append({
                **rec,
                "last_msg_at": time.time(),
                "allow_clicked_at": None if rec.get("allow_drive") == "Chưa hỏi" else time.time() - 10,
                "followup_sent": rec.get("followup_sent", False),
                "done": False,
            })

    cli = SharedChromeCDPClient(auto_watch=False)
    try:
        ctx, _, _ = find_target_context(cli, target_email)
        for code in args.tabs:
            if code in seen_codes or code not in tabs_by_code:
                continue
            st = open_and_send_tab(cli, ctx, tabs_by_code[code])
            states.append(st)
            seen_codes.add(code)
            save_report(states)
            time.sleep(0.5)

        if states:
            poll_all_tabs(cli, states, max_wait_s=args.wait_sec)
    finally:
        cli.close()
    print(f"POLL_DONE total={len(states)}")


if __name__ == "__main__":
    main()
