# -*- coding: utf-8 -*-
"""
Kích hoạt giao việc chạy ngầm 100% cho 6 luồng Gemini Web (DANANG_3D_DIGITAL_TWIN Wave 1)
qua Chrome CDP (`chrome_cdp_guardian.py`).
- Tuyệt đối KHÔNG gọi Target.activateTarget, Page.bringToFront hay chiếm chuột/focus.
- Tuyệt đối KHÔNG xóa Scheduled Actions cũ của các dự án trước (HCMC, Đà Lạt, Huế).
- Tự động bấm "Cho phép cuộc trò chuyện này" khi Gemini Web xin quyền truy cập Google Drive.
- Tự động fallback sang chạy lượt thủ công Wave 1 nếu tài khoản đã đầy trần Scheduled Actions.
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
RESULTS_DIR = DRIVE_PROJ / "00_STATE" / "results"
MANIFEST_PATH = WAVE1_DIR / "DANANG_DISPATCH_MANIFEST.json"
REPORT_PATH = WAVE1_DIR / "LAUNCH_REPORT.json"

MANUAL_FALLBACK_PROMPT = (
    "Nếu hệ thống đã đạt giới hạn tối đa Scheduled Actions đang hoạt động, bỏ qua bước tạo lịch tự động "
    "và thực thi ngay 01 lượt trực tiếp cho đúng 01 TASK_ID khả dụng ưu tiên của bạn trên TASK_BOARD.json "
    "(tạo file khóa .lock.json trong 00_STATE/locks, thu thập dữ liệu / dựng sản phẩm 1:1, upload lên Drive và ghi _result.json + .released.json)."
)
FOLLOWUP_PROMPT = "Tiếp tục thực thi trọn vẹn nhiệm vụ 1:1 hiện tại và nộp kết quả lên Google Drive."


def eval_js(cli: SharedChromeCDPClient, sid: str, expr: str, timeout: float = 25.0) -> Any:
    r = cli.call(
        "Runtime.evaluate",
        {"expression": expr, "returnByValue": True, "userGesture": True},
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
            u = it.get("url", "")
            if "gemini.google.com" in u:
                att = cli.call("Target.attachToTarget", {"targetId": it["targetId"], "flatten": True}, timeout=12.0)
                sid = att["result"]["sessionId"]
                try:
                    info = eval_js(cli, sid, "(() => ({email: (window.WIZ_global_data || {}).oPEP7c || ''}))()") or {}
                    em = (info.get("email") or "").lower()
                    if em == target_email.lower():
                        return ctx, it["targetId"], items
                finally:
                    cli.call("Target.detachFromTarget", {"sessionId": sid}, timeout=5.0)
    raise RuntimeError(f"Không tìm thấy cửa sổ Chrome CDP đang đăng nhập {target_email}")


def send_chat_text(cli: SharedChromeCDPClient, sid: str, text: str) -> None:
    ok = eval_js(
        cli,
        sid,
        """(() => {
            const ed = document.querySelector('rich-textarea .ql-editor, .ql-editor[contenteditable="true"]');
            if (!ed) return false;
            ed.focus();
            return true;
        })()""",
    )
    if not ok:
        raise RuntimeError("Không tìm thấy ô nhập .ql-editor trên Gemini Web")
    time.sleep(0.25)
    cli.call("Input.insertText", {"text": text}, session_id=sid, timeout=30.0)
    time.sleep(0.6)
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


def rename_chat_ui(cli: SharedChromeCDPClient, sid: str, cid: str, new_title: str) -> bool:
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
    time.sleep(0.5)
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
    time.sleep(0.4)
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
    time.sleep(0.4)
    focused = eval_js(
        cli,
        sid,
        """(() => {
            const inp = document.querySelector('mat-dialog-container input, [role="dialog"] input');
            if (!inp) return false;
            inp.focus();
            inp.select();
            return true;
        })()""",
    )
    if not focused:
        return False
    cli.call("Input.insertText", {"text": new_title}, session_id=sid, timeout=15.0)
    time.sleep(0.2)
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


def monitor_tab(cli: SharedChromeCDPClient, sid: str, tab: Dict[str, Any], target_id: str, max_wait_s: float = 110.0) -> Dict[str, Any]:
    tab_code = tab["tab_code"]
    prefix = tab_code.lower() + "_"
    cid = ""
    allow_state = "Chưa hỏi"
    chip_title = ""
    worker_id = ""
    locked_task = ""
    limit_hit = False
    manual_sent = False
    followup_sent = False
    allow_clicked_at: Optional[float] = None
    lock_seen_at: Optional[float] = None
    last_msg_at = time.time()
    t0 = time.time()

    while time.time() - t0 < max_wait_s:
        time.sleep(3.5)
        elapsed = int(time.time() - t0)
        st = eval_js(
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
                const respTxt = Array.from(document.querySelectorAll('model-response, response-container')).map(r => r.textContent || '').join('\n');
                return {
                    href: location.href,
                    stop,
                    allowChatFound: !!allowChat,
                    allowChatDis: allowChat ? (!!allowChat.disabled || allowChat.getAttribute('aria-disabled') === 'true') : null,
                    allowOnceFound: !!allowOnce,
                    allowOnceDis: allowOnce ? (!!allowOnce.disabled || allowOnce.getAttribute('aria-disabled') === 'true') : null,
                    chip: chip ? chip.innerText.trim().replace(/\s+/g, ' ') : '',
                    respTail: respTxt.slice(-3000),
                };
            })()""",
        )

        m_cid = re.search(r"/app/([0-9a-f]+)", st["href"])
        if m_cid:
            cid = m_cid.group(1)
        if st["chip"] and not chip_title:
            chip_title = st["chip"]

        cur_locks = snapshot_locks()
        for fn, ld in cur_locks.items():
            wid = str(ld.get("worker_id", ""))
            if wid.startswith(prefix):
                worker_id = wid
                locked_task = ld.get("task_id") or fn.replace(".lock.json", "")
                if lock_seen_at is None:
                    lock_seen_at = time.time()

        low = (st["respTail"] or "").lower()
        if any(k in low for k in (
            "tối đa 10", "maximum of 10", "đã đạt giới hạn", "scheduled actions limit",
            "quá số lượng lịch", "hạn mức lịch", "limit of active", "giới hạn tác vụ đã lên lịch",
            "maximum number of scheduled", "too many scheduled", "vượt quá giới hạn lịch",
            "cannot create more scheduled", "scheduled task limit", "không thể tạo thêm lịch",
        )):
            limit_hit = True

        if st["allowChatFound"] and st["allowChatDis"] is False:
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
            allow_state = "Allow (Cho phép cuộc trò chuyện này)"
            allow_clicked_at = time.time()
            print(f"[{tab_code} +{elapsed}s] Bấm Allow Drive chat!")
            continue

        if st["allowOnceFound"] and st["allowOnceDis"] is False:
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
            if allow_state == "Chưa hỏi":
                allow_state = "Allow once"
            allow_clicked_at = time.time()
            print(f"[{tab_code} +{elapsed}s] Bấm Allow once!")
            continue

        if not st["stop"] and (time.time() - last_msg_at > 15.0):
            if limit_hit and not manual_sent:
                print(f"[{tab_code} +{elapsed}s] Chạm giới hạn lịch -> Gửi fallback chạy ngay lượt thủ công!")
                send_chat_text(cli, sid, MANUAL_FALLBACK_PROMPT)
                manual_sent = True
                last_msg_at = time.time()
                continue
            if ("đang chờ bạn cung cấp thông tin" in low or "waiting for your input" in low) and not followup_sent:
                send_chat_text(cli, sid, FOLLOWUP_PROMPT)
                followup_sent = True
                last_msg_at = time.time()
                continue

        if lock_seen_at is not None and (time.time() - lock_seen_at >= 8.0):
            print(f"[{tab_code} +{elapsed}s] Xác nhận khóa {locked_task} ({worker_id}) trên Drive!")
            break
        if allow_clicked_at is not None and (time.time() - allow_clicked_at >= 32.0) and not st["stop"]:
            print(f"[{tab_code} +{elapsed}s] Sau Allow đã chạy xong lượt ổn định.")
            break
        if not st["stop"] and elapsed >= 35 and cid and len(st["respTail"]) > 120 and not st["allowChatFound"] and not limit_hit:
            # Nếu Gemini đã trả lời xong lượt đầu mà không hỏi thêm card nào
            break

    renamed = False
    if cid:
        try:
            renamed = rename_chat_ui(cli, sid, cid, tab["chat_name"])
        except Exception:
            pass

    return {
        "tab_code": tab_code,
        "action_name": tab["action_name"],
        "chat_name": tab["chat_name"],
        "cid": cid,
        "url": f"https://gemini.google.com/app/{cid}" if cid else "",
        "target_id": target_id,
        "scheduled_chip": chip_title,
        "allow_drive": allow_state,
        "limit_hit": limit_hit,
        "manual_fallback_sent": manual_sent,
        "locked_task": locked_task,
        "worker_id": worker_id,
        "renamed": renamed,
        "status": "LIMIT_MANUAL_ACTIVE" if limit_hit else ("SCHEDULED_OR_RUNNING" if cid else "OPENED"),
    }


def launch_tab(cli: SharedChromeCDPClient, ctx: str, seed_tid: str, tab: Dict[str, Any], wait_s: float) -> Dict[str, Any]:
    tab_code = tab["tab_code"]
    prompt_text = (WAVE1_DIR / tab["file"]).read_text(encoding="utf-8")
    print(f"\n=== [{tab_code}] {tab['chat_name']} ===")

    s_seed = cli.call("Target.attachToTarget", {"targetId": seed_tid, "flatten": True})["result"]["sessionId"]
    before_tids = {t["targetId"] for t in cli.call("Target.getTargets")["result"]["targetInfos"]}
    eval_js(cli, s_seed, "void(window.open('https://gemini.google.com/app', '_blank'));")
    cli.call("Target.detachFromTarget", {"sessionId": s_seed})

    new_tid = None
    for _ in range(25):
        time.sleep(0.4)
        tgs = cli.call("Target.getTargets")["result"]["targetInfos"]
        cands = [t for t in tgs if t.get("type") == "page" and t["targetId"] not in before_tids and t.get("browserContextId") == ctx]
        if cands:
            new_tid = cands[0]["targetId"]
            break
    if not new_tid:
        raise RuntimeError(f"[{tab_code}] Không mở được tab mới")

    sid = cli.call("Target.attachToTarget", {"targetId": new_tid, "flatten": True})["result"]["sessionId"]
    try:
        cli.call("Page.enable", {}, session_id=sid)
        cli.call("Emulation.setFocusEmulationEnabled", {"enabled": True}, session_id=sid)
        for _ in range(35):
            time.sleep(0.5)
            if eval_js(cli, sid, "!!(document.querySelector('.ql-editor') && (window.WIZ_global_data || {}).SNlM0e)"):
                time.sleep(0.7)
                break

        # Chế độ Nhiệm vụ + chọn model mạnh nhất hiện có
        eval_js(cli, sid, "Array.from(document.querySelectorAll('.gem-segmented-button-action, button')).find(x => (x.innerText || '').trim() === 'Nhiệm vụ' || (x.innerText || '').includes('Nhiệm vụ'))?.click()")
        time.sleep(0.6)
        eval_js(cli, sid, "Array.from(document.querySelectorAll('button')).find(x => (x.innerText || '').trim() === 'Không, cảm ơn')?.click()")
        time.sleep(0.3)

        eval_js(
            cli,
            sid,
            """(() => {
                const b = document.querySelector('[data-test-id="bard-mode-menu-button"]');
                if (b) { b.click(); }
            })()""",
        )
        time.sleep(0.5)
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
        time.sleep(0.4)
        mode_now = eval_js(cli, sid, "document.querySelector('[data-test-id=\"bard-mode-menu-button\"]')?.innerText?.trim() || ''")
        print(f"[{tab_code}] Model UI: {mode_now}")

        send_chat_text(cli, sid, prompt_text)
        print(f"[{tab_code}] Đã gửi prompt, theo dõi tối đa {int(wait_s)}s...")
        return monitor_tab(cli, sid, tab, new_tid, max_wait_s=wait_s)
    finally:
        cli.call("Target.detachFromTarget", {"sessionId": sid})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tabs", nargs="*", default=[], help="Chỉ chạy các mã tab cụ thể, vd DN01 DN02")
    ap.add_argument("--wait-sec", type=float, default=95.0)
    args = ap.parse_args()

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    target_email = manifest["target_email"]
    tabs = manifest["tabs"]
    if args.tabs:
        want = set(args.tabs)
        tabs = [t for t in tabs if t["tab_code"] in want]

    cli = SharedChromeCDPClient(auto_watch=True)
    results: List[Dict[str, Any]] = []
    try:
        ctx, seed_tid, _ = find_target_context(cli, target_email)
        print(f"CDP_READY email={target_email} ctx={ctx}")
        for t in tabs:
            res = launch_tab(cli, ctx, seed_tid, t, wait_s=args.wait_sec)
            results.append(res)
            if res.get("target_id"):
                seed_tid = res["target_id"]
            REPORT_PATH.write_text(
                json.dumps(
                    {
                        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
                        "target_email": target_email,
                        "launched_count": len(results),
                        "tabs": results,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
    finally:
        cli.close()
    print(f"LAUNCH_ALL_DONE total={len(results)}")


if __name__ == "__main__":
    main()
