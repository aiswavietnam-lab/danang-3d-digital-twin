# -*- coding: utf-8 -*-
"""
Kích hoạt chạy ngầm 100% (Zero-Focus-Steal) 14 luồng Wave 4 chạy lặp liên tục:
- 10 luồng chính trên phiet.gemini@gmail.com (DN_LOOP_01..DN_LOOP_10)
- 4 luồng bổ sung trên swavietnam2024@gmail.com (DN_LOOP_11..DN_LOOP_14)

Quy tắc an toàn tuyệt đối:
- Dùng DUY NHẤT 01 tab nền Gemini đang mở sẵn trên từng tài khoản.
- Tuyệt đối KHÔNG gọi Target.createTarget, window.open, Target.activateTarget,
  Page.bringToFront, Emulation.setFocusEmulationEnabled, focus() hay Input.insertText.
- Tuyệt đối KHÔNG chạm vào bất kỳ lịch dự án nào đã có trên /scheduled.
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
WAVE4_DIR = DRIVE_PROJ / "00_STATE" / "prompts" / "wave4_continuous"
MANIFEST_PATH = WAVE4_DIR / "DANANG_WAVE4_CONTINUOUS_MANIFEST.json"
REPORT_PATH = WAVE4_DIR / "WAVE4_LAUNCH_REPORT.json"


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


def find_gemini_tabs_by_email(cli: SharedChromeCDPClient) -> Dict[str, str]:
    tgs = cli.call("Target.getTargets", timeout=15.0)["result"]["targetInfos"]
    by_email: Dict[str, str] = {}
    for t in tgs:
        if t.get("type") != "page":
            continue
        u = t.get("url") or ""
        if "gemini.google.com" not in u or "/usage" in u:
            continue
        att = cli.call("Target.attachToTarget", {"targetId": t["targetId"], "flatten": True}, timeout=10.0)
        sid = att.get("result", {}).get("sessionId")
        if not sid:
            continue
        try:
            em = eval_js(cli, sid, "(window.WIZ_global_data || {}).oPEP7c || ''") or ""
            em = str(em).strip().lower()
            if em and em not in by_email:
                by_email[em] = t["targetId"]
        except Exception:
            pass
        finally:
            try:
                cli.call("Target.detachFromTarget", {"sessionId": sid}, timeout=5.0)
            except Exception:
                pass
    return by_email


def wait_scheduled_snapshot(cli: SharedChromeCDPClient, sid: str) -> Dict[str, Any]:
    eval_js(cli, sid, "location.assign('https://gemini.google.com/scheduled')")
    t0 = time.time()
    while time.time() - t0 < 25.0:
        time.sleep(0.8)
        st = eval_js(
            cli,
            sid,
            r"""(() => {
                const href = location.href || '';
                const items = document.querySelectorAll('.schedules-list-item').length;
                const progress = document.querySelectorAll('mat-progress-bar, mat-spinner, [role="progressbar"]').length;
                const bodyLen = (document.body?.innerText || '').trim().length;
                return { href, ready: document.readyState, items, progress, bodyLen };
            })()""",
        ) or {}
        if "accounts.google.com" in st.get("href", ""):
            raise RuntimeError(f"Tài khoản bị đăng xuất về {st.get('href')}")
        if st.get("ready") == "complete" and st.get("progress", 0) == 0 and (st.get("items", 0) > 0 or (time.time() - t0 > 7.0 and st.get("bodyLen", 0) > 40)):
            time.sleep(1.2)
            break

    snap = eval_js(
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
            const parsed = rows.map(row => {
                const btn = row.querySelector('button.schedules-list-item-primary-action, .schedules-list-item-content');
                const lines = (btn ? btn.innerText : row.innerText || '').split('\n').map(s => s.trim()).filter(Boolean);
                const sec = rowSec.get(row) || 'unknown';
                const low = sec.toLowerCase();
                return {
                    section: sec,
                    is_active: low.includes('active') || low.includes('đang hoạt động'),
                    is_paused: low.includes('paused') || low.includes('đã tạm dừng'),
                    title: lines[0] || ''
                };
            });
            return {
                href: location.href,
                active_titles: parsed.filter(r => r.is_active).map(r => r.title),
                paused_titles: parsed.filter(r => r.is_paused).map(r => r.title),
                total_rows: parsed.length
            };
        })()""",
    ) or {}
    return snap


def ensure_fresh_new_chat(cli: SharedChromeCDPClient, sid: str) -> str:
    cur_st = eval_js(
        cli,
        sid,
        r"""(() => {
            const href = location.href || '';
            if (href.includes('/scheduled')) return {href, ready: false, blank: false};
            const ed = document.querySelector('rich-textarea .ql-editor, .ql-editor[contenteditable="true"]');
            const resps = document.querySelectorAll('model-response, response-container').length;
            const txt = ed ? (ed.innerText || '').trim() : '';
            return {href, ready: !!ed, blank: txt.length === 0 && resps === 0};
        })()""",
    ) or {}
    old_href = cur_st.get("href", "")
    if cur_st.get("ready") and cur_st.get("blank") and old_href.rstrip("/").endswith("/app"):
        time.sleep(0.5)
        return old_href

    clicked = False
    if "/scheduled" not in old_href:
        clicked = bool(
            eval_js(
                cli,
                sid,
                r"""(() => {
                    const nc = document.querySelector('a[aria-label="Cuộc trò chuyện mới"], a[aria-label="New chat"], button[aria-label="Cuộc trò chuyện mới"], button[aria-label="New chat"]');
                    if (nc) { nc.click(); return true; }
                    return false;
                })()""",
            )
        )
    if not clicked:
        eval_js(cli, sid, "location.assign('https://gemini.google.com/app')")

    for _ in range(36):
        time.sleep(0.5)
        st = eval_js(
            cli,
            sid,
            r"""(() => {
                const href = location.href || '';
                if (href.includes('accounts.google.com')) return {oauth: true, href};
                const ed = document.querySelector('rich-textarea .ql-editor, .ql-editor[contenteditable="true"]');
                const sn = !!(window.WIZ_global_data || {}).SNlM0e;
                const resps = document.querySelectorAll('model-response, response-container').length;
                const empty = ed ? (ed.innerText || '').trim().length === 0 : false;
                const hasSeg = document.querySelectorAll('.gem-segmented-button-action').length >= 2 || !!document.querySelector('[role="tab"]');
                return {href, ok: !!(ed && sn && empty && resps === 0 && hasSeg)};
            })()""",
        ) or {}
        if st.get("oauth"):
            raise RuntimeError(f"Redirect login OAuth tại {st.get('href')}")
        if st.get("ok"):
            time.sleep(0.5)
            return st.get("href", "")
    return eval_js(cli, sid, "location.href") or ""


def send_prompt_silent(cli: SharedChromeCDPClient, sid: str, prompt_text: str) -> Dict[str, Any]:
    # 1. Đợi và bật chế độ Nhiệm vụ / Tasks (nếu chưa bật sẵn)
    tasks_info = eval_js(
        cli,
        sid,
        r"""(() => {
            const btns = Array.from(document.querySelectorAll('.gem-segmented-button-action, button, [role="tab"]'));
            const tbtn = btns.find(b => {
                const t = (b.innerText || b.getAttribute('aria-label') || '').trim().toLowerCase();
                return t === 'nhiệm vụ' || t === 'task' || t === 'tasks' || t === 'agent';
            });
            if (!tbtn) {
                const allLabels = Array.from(document.querySelectorAll('.gem-segmented-button-action')).map(x => (x.innerText || '').trim());
                return {found: false, label: '', allLabels};
            }
            const ariaPressed = (tbtn.getAttribute('aria-pressed') || '').toLowerCase();
            const ariaSelected = (tbtn.getAttribute('aria-selected') || '').toLowerCase();
            const cls = (tbtn.className || '').toLowerCase();
            const alreadyActive = ariaPressed === 'true' || ariaSelected === 'true' || cls.includes('selected') || cls.includes('checked') || cls.includes('active');
            if (!alreadyActive) {
                tbtn.click();
            }
            return {found: true, label: (tbtn.innerText || '').trim(), alreadyActive};
        })()""",
    ) or {}

    if not tasks_info.get("found"):
        # Đợi thêm 1.5s đề phòng nút segmented render chậm rồi thử lại 1 lần
        time.sleep(1.5)
        tasks_info = eval_js(
            cli,
            sid,
            r"""(() => {
                const btns = Array.from(document.querySelectorAll('.gem-segmented-button-action, button, [role="tab"]'));
                const tbtn = btns.find(b => {
                    const t = (b.innerText || b.getAttribute('aria-label') || '').trim().toLowerCase();
                    return t === 'nhiệm vụ' || t === 'tasks' || t === 'agent';
                });
                if (!tbtn) return {found: false, label: ''};
                const ariaPressed = (tbtn.getAttribute('aria-pressed') || '').toLowerCase();
                const ariaSelected = (tbtn.getAttribute('aria-selected') || '').toLowerCase();
                const cls = (tbtn.className || '').toLowerCase();
                const alreadyActive = ariaPressed === 'true' || ariaSelected === 'true' || cls.includes('selected') || cls.includes('checked') || cls.includes('active');
                if (!alreadyActive) tbtn.click();
                return {found: true, label: (tbtn.innerText || '').trim(), alreadyActive};
            })()""",
        ) or {}

    if not tasks_info.get("found"):
        raise RuntimeError(f"TASKS_MODE_NOT_AVAILABLE: {tasks_info}")

    time.sleep(0.55)
    # Bấm Tiếp tục / Continue nếu hiện dialog giới thiệu chế độ Nhiệm vụ
    eval_js(
        cli,
        sid,
        r"""(() => {
            const dlgBtns = Array.from(document.querySelectorAll('mat-dialog-container button, [role="dialog"] button, button'));
            const b = dlgBtns.find(x => ['tiếp tục', 'continue', 'tôi đồng ý', 'bắt đầu', 'got it', 'ok'].includes((x.innerText || '').trim().toLowerCase()));
            if (b && !b.disabled) b.click();
        })()""",
    )
    time.sleep(0.35)

    # 2. Chọn model 4 Carbon (fallback tìm Carbon/Pro/Thinking)
    cur_mode = eval_js(cli, sid, "document.querySelector('[data-test-id=\"bard-mode-menu-button\"]')?.innerText?.trim() || ''") or ""
    if "carbon" not in cur_mode.lower():
        eval_js(cli, sid, "document.querySelector('[data-test-id=\"bard-mode-menu-button\"]')?.click()")
        time.sleep(0.45)
        eval_js(
            cli,
            sid,
            r"""(() => {
                const c = document.querySelector('[data-test-id="bard-mode-option-95a4c0abcba24364"]');
                if (c) { c.click(); return; }
                const opts = Array.from(document.querySelectorAll('[role="menuitem"], [data-test-id^="bard-mode-option-"]'));
                const best = opts.find(o => /carbon|pro|thinking|tư duy/i.test(o.innerText || ''));
                if (best) best.click();
            })()""",
        )
        time.sleep(0.35)
        cur_mode = eval_js(cli, sid, "document.querySelector('[data-test-id=\"bard-mode-menu-button\"]')?.innerText?.trim() || ''") or ""

    # 3. Chèn prompt thuần DOM qua replaceChildren (KHÔNG innerHTML, KHÔNG focus())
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

    time.sleep(0.45)
    sent = eval_js(
        cli,
        sid,
        r"""(() => {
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

    # 4. Đợi nhận /app/<cid> mới & bấm Allow Drive / Tiếp tục nếu bật sớm
    cid = ""
    allow_drive = "Chưa hỏi"
    t0 = time.time()
    while time.time() - t0 < 18.0:
        time.sleep(1.2)
        st = eval_js(
            cli,
            sid,
            r"""(() => {
                const cont = Array.from(document.querySelectorAll('button')).find(x => ['tiếp tục', 'continue'].includes((x.innerText || '').trim().toLowerCase()));
                if (cont && !cont.disabled) cont.click();
                const cards = Array.from(document.querySelectorAll('remy-confirmation-card-v2'));
                const scope = cards.length ? cards[cards.length - 1] : null;
                let clickedAllow = '';
                if (scope) {
                    const b = Array.from(scope.querySelectorAll('button')).find(x => {
                        if (x.closest('.body-row--disclosure')) return false;
                        const t = (x.innerText || '').trim().toLowerCase();
                        return t === 'cho phép cuộc trò chuyện này' || t === 'allow for this chat' || t === 'allow always for this chat';
                    });
                    if (b && !b.disabled && b.getAttribute('aria-disabled') !== 'true') {
                        b.click();
                        clickedAllow = b.innerText.trim();
                    }
                }
                return {href: location.href, clickedAllow};
            })()""",
        ) or {}
        m = re.search(r"/app/([0-9a-f]+)", st.get("href", ""))
        if m:
            cid = m.group(1)
        if st.get("clickedAllow"):
            allow_drive = st["clickedAllow"]
        if cid and (time.time() - t0 >= 5.0) and not st.get("clickedAllow"):
            break

    return {
        "cid": cid,
        "url": f"https://gemini.google.com/app/{cid}" if cid else "",
        "model_ui": cur_mode,
        "tasks_mode_clicked": tasks_info.get("label", ""),
        "tasks_already_active": bool(tasks_info.get("alreadyActive")),
        "allow_drive": allow_drive,
        "status": "DISPATCHED_RUNNING" if cid else "SENT_PENDING_CID",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--codes", nargs="*", default=[], help="Chỉ chạy các mã DN_LOOP_01..DN_LOOP_14 cụ thể")
    ap.add_argument("--reset-report", action="store_true", help="Xóa báo cáo phát cũ trước khi chạy")
    args = ap.parse_args()

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    specs = manifest["tabs"]
    if args.codes:
        want = set(args.codes)
        specs = [s for s in specs if s["tab_code"] in want]

    by_code: Dict[str, Dict[str, Any]] = {}
    pre_snapshots: Dict[str, Any] = {}
    if REPORT_PATH.exists() and not args.reset_report:
        old = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
        by_code = {r["tab_code"]: r for r in old.get("tabs", []) if r.get("cid")}
        pre_snapshots = old.get("pre_launch_scheduled_snapshots", {})

    # Gom nhóm theo tài khoản để mỗi tài khoản chỉ thao tác trên 1 tab nền duy nhất
    by_email_specs: Dict[str, List[Dict[str, Any]]] = {}
    for s in specs:
        by_email_specs.setdefault(s["target_email"].lower(), []).append(s)

    cli = SharedChromeCDPClient(auto_watch=False)
    try:
        tabs_by_email = find_gemini_tabs_by_email(cli)
        print("AVAILABLE_GEMINI_TABS:", {k: v[:10] for k, v in tabs_by_email.items()})

        for email, acc_specs in by_email_specs.items():
            # Bỏ qua nếu toàn bộ luồng của tài khoản này đã phát xong
            pending_acc = [s for s in acc_specs if s["tab_code"] not in by_code]
            if not pending_acc:
                print(f"[{email}] Tất cả {len(acc_specs)} luồng đã có cid, bỏ qua.")
                continue

            tid = tabs_by_email.get(email)
            if not tid:
                raise RuntimeError(f"Không tìm thấy tab nền Gemini đang mở của tài khoản {email}")

            att = cli.call("Target.attachToTarget", {"targetId": tid, "flatten": True}, timeout=10.0)
            sid = att["result"]["sessionId"]
            try:
                print(f"\n=== TÀI KHOẢN {email} (tab={tid[:10]}, pending={len(pending_acc)}) ===")
                if email not in pre_snapshots:
                    snap = wait_scheduled_snapshot(cli, sid)
                    pre_snapshots[email] = snap
                    print(f"  [Pre-check /scheduled] active={len(snap.get('active_titles', []))} {snap.get('active_titles', [])} | paused={len(snap.get('paused_titles', []))}")

                for spec in pending_acc:
                    tc = spec["tab_code"]
                    prompt_text = (WAVE4_DIR / spec["file"]).read_text(encoding="utf-8")
                    ensure_fresh_new_chat(cli, sid)
                    res = send_prompt_silent(cli, sid, prompt_text)
                    rec = {
                        "tab_code": tc,
                        "target_email": spec["target_email"],
                        "action_name": spec["action_name"],
                        "short_title": spec["short_title"],
                        "schedule_text": spec["schedule_text"],
                        "preferred_lane": spec["preferred_lane"],
                        "chat_name": spec["chat_name"],
                        **res,
                    }
                    by_code[tc] = rec
                    ordered = [by_code[s["tab_code"]] for s in manifest["tabs"] if s["tab_code"] in by_code]
                    REPORT_PATH.write_text(
                        json.dumps(
                            {
                                "updated_at_utc": datetime.now(timezone.utc).isoformat(),
                                "schema_version": manifest["schema_version"],
                                "total_dispatched": len(ordered),
                                "pre_launch_scheduled_snapshots": pre_snapshots,
                                "tabs": ordered,
                            },
                            ensure_ascii=False,
                            indent=2,
                        ),
                        encoding="utf-8",
                    )
                    print(f"  [{tc}] DISPATCHED cid={rec['cid']} mode={rec['tasks_mode_clicked']!r} model={rec['model_ui']!r} allow={rec['allow_drive']!r}")
            finally:
                cli.call("Target.detachFromTarget", {"sessionId": sid}, timeout=5.0)
    finally:
        cli.close()

    print(f"\nWAVE4_LAUNCH_DONE total_dispatched={len(by_code)}/14")


if __name__ == "__main__":
    main()
