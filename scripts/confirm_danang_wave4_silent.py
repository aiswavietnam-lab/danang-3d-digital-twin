# -*- coding: utf-8 -*-
"""
Xác nhận quyền Google Drive & kiểm tra thẻ remy-scheduled-task-chip qua Chrome CDP chạy ngầm
cho cả 14 luồng Đà Nẵng Wave 4 trên phiet.gemini@gmail.com (10) và swavietnam2024@gmail.com (4).
"""

from __future__ import annotations

import functools
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

print = functools.partial(print, flush=True)

sys.path.insert(0, r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\MARKDOWN\scripts")
from chrome_cdp_guardian import SharedChromeCDPClient

DRIVE_PROJ = Path(r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\DANANG_3D_DIGITAL_TWIN")
WAVE4_DIR = DRIVE_PROJ / "00_STATE" / "prompts" / "wave4_continuous"
LAUNCH_REPORT = WAVE4_DIR / "WAVE4_LAUNCH_REPORT.json"
CONFIRM_REPORT = WAVE4_DIR / "WAVE4_CONFIRM_REPORT.json"

CONFIRM_TEXT_REPLY = (
    "Đồng ý, cho phép kết nối Google Drive, tạo lịch chạy lặp định kỳ mỗi 2 tiếng "
    "và tiếp tục thực thi ngay nhiệm vụ 1:1 này."
)

FIND_AND_CLICK_JS = r"""(() => {
  const denyRe = /không, cảm ơn|không cho phép|từ chối|\bhủy\b|\bdừng\b|\bxóa\b|\bđóng\b|no, thanks|deny|cancel|reject|stop|delete|close/i;
  const priorityTiers = [
    ['cho phép cuộc trò chuyện này', 'allow for this chat', 'allow always for this chat', 'cho phép tất cả', 'allow all'],
    ['kết nối', 'connect'],
    ['cho phép', 'allow', 'xác nhận', 'confirm', 'tiếp tục', 'continue', 'đồng ý', 'approve', 'accept', 'thử lại', 'retry'],
    ['cho phép một lần', 'allow once']
  ];

  const isVisible = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const isDisabled = (el) => !!el.disabled || el.getAttribute('aria-disabled') === 'true';
  const isExcluded = (el) => !!(
    el.closest('remy-plan-pill') ||
    el.closest('input-area-v2') ||
    el.closest('remy-scheduled-task-chip') ||
    el.closest('.thinking-header') ||
    el.closest('.body-row--disclosure')
  );

  const normalizeText = (el) => {
    const raw = el.innerText || el.textContent || el.getAttribute('aria-label') || '';
    return raw.replace(/\s+/g, ' ').trim().toLowerCase();
  };

  const pickBestButton = (buttons) => {
    const valid = [];
    for (const b of buttons) {
      if (!isVisible(b) || isDisabled(b) || isExcluded(b)) continue;
      const txt = normalizeText(b);
      if (!txt || denyRe.test(txt)) continue;
      valid.push({ el: b, txt });
    }
    for (const tier of priorityTiers) {
      for (const item of valid) {
        if (tier.includes(item.txt)) {
          return item;
        }
      }
    }
    return null;
  };

  const dlgButtons = Array.from(document.querySelectorAll(
    'mat-dialog-container button, [role="dialog"] button, [role="alertdialog"] button'
  ));
  const bestDlg = pickBestButton(dlgButtons);
  if (bestDlg) {
    const dlg = bestDlg.el.closest('mat-dialog-container, [role="dialog"], [role="alertdialog"]');
    bestDlg.el.click();
    return {
      action: 'clicked_dialog',
      label: bestDlg.txt,
      dialogTitle: (dlg ? (dlg.innerText || '') : '').replace(/\s+/g, ' ').trim().slice(0, 140)
    };
  }

  const cardButtons = Array.from(document.querySelectorAll(
    'remy-confirmation-card-v2 button, [data-test-id="banner-action-button"] button, model-response gem-button button'
  ));
  const bestCard = pickBestButton(cardButtons);
  if (bestCard) {
    bestCard.el.click();
    return { action: 'clicked_card', label: bestCard.txt };
  }

  const footerEl = document.querySelector('remy-goal-status-footer');
  const footerText = footerEl ? (footerEl.innerText || '').replace(/\s+/g, ' ').trim() : '';
  const thinking = Array.from(
    document.querySelectorAll('model-response:last-of-type .thinking-header, .thinking-header:not(.done)')
  ).some(el => !el.classList.contains('done'));
  const resps = Array.from(document.querySelectorAll('model-response, message-content'));
  const lastResp = resps.length ? (resps[resps.length - 1].innerText || '').replace(/\s+/g, ' ').trim() : '';
  const stopBtn = !!document.querySelector('input-area-v2 button[aria-label*="Dừng"], input-area-v2 button[aria-label*="Stop"]');
  const chips = Array.from(document.querySelectorAll('remy-scheduled-task-chip')).map(
    c => (c.innerText || '').replace(/\s+/g, ' ').trim()
  ).filter(Boolean);

  return {
    action: 'none',
    footerText,
    thinking,
    stopBtn,
    chips,
    lastRespTail: lastResp.slice(-450)
  };
})()"""


def build_send_text_js(text: str) -> str:
    return f"""(() => {{
  const txt = {json.dumps(text, ensure_ascii=False)};
  const ed = document.querySelector('input-area-v2 rich-textarea div[contenteditable="true"], div[contenteditable="true"][role="textbox"]');
  if (!ed) return {{ ok: false, reason: 'no_editor' }};
  ed.replaceChildren();
  const p = document.createElement('p');
  p.textContent = txt;
  ed.appendChild(p);
  ed.dispatchEvent(new InputEvent('input', {{ bubbles: true, cancelable: true, inputType: 'insertFromPaste', data: txt }}));
  ed.dispatchEvent(new Event('change', {{ bubbles: true }}));
  const area = document.querySelector('input-area-v2');
  if (!area) return {{ ok: false, reason: 'no_input_area' }};
  const btns = Array.from(area.querySelectorAll('button'));
  let sendBtn = btns.find(b => /gửi tin nhắn|send message/i.test(b.getAttribute('aria-label') || ''));
  if (!sendBtn) {{
    sendBtn = btns.find(b => b.querySelector('mat-icon[fonticon="arrow_upward"]'));
  }}
  if (!sendBtn || sendBtn.disabled || sendBtn.getAttribute('aria-disabled') === 'true') {{
    return {{ ok: false, reason: 'send_btn_disabled_or_missing' }};
  }}
  sendBtn.click();
  return {{ ok: true }};
}})()"""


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


def find_tabs_by_email(cli: SharedChromeCDPClient) -> Dict[str, str]:
    res = cli.call("Target.getTargets", timeout=15.0)
    targets = res.get("result", {}).get("targetInfos", [])
    out: Dict[str, str] = {}
    for t in targets:
        if t.get("type") != "page":
            continue
        u = t.get("url") or ""
        if "gemini.google.com" not in u or "/usage" in u:
            continue
        tid = t["targetId"]
        att = cli.call("Target.attachToTarget", {"targetId": tid, "flatten": True}, timeout=10.0)
        sid = att.get("result", {}).get("sessionId")
        if not sid:
            continue
        try:
            acc = (eval_js(cli, sid, '(window.WIZ_global_data && window.WIZ_global_data.oPEP7c) || ""') or "").strip().lower()
            if acc and acc not in out:
                out[acc] = tid
        finally:
            try:
                cli.call("Target.detachFromTarget", {"sessionId": sid}, timeout=5.0)
            except Exception:
                pass
    return out


def snapshot_page_targets(cli: SharedChromeCDPClient) -> Dict[str, str]:
    res = cli.call("Target.getTargets", timeout=15.0)
    return {
        t["targetId"]: t.get("url") or ""
        for t in res.get("result", {}).get("targetInfos", [])
        if t.get("type") == "page"
    }


def check_oauth_popup(cli: SharedChromeCDPClient, baseline_pages: Dict[str, str]) -> Optional[str]:
    cur_pages = snapshot_page_targets(cli)
    for tid, url in cur_pages.items():
        if tid not in baseline_pages:
            low = url.lower()
            if "accounts.google.com" in low or "oauth" in low or "consent" in low:
                return url
    return None


def navigate_to_cid(cli: SharedChromeCDPClient, sid: str, cid: str) -> None:
    target_url = f"https://gemini.google.com/app/{cid}"
    cur_href = eval_js(cli, sid, "location.href") or ""
    if cid not in cur_href:
        eval_js(cli, sid, f"location.assign({json.dumps(target_url)})")
    for _ in range(30):
        time.sleep(0.6)
        st = eval_js(
            cli,
            sid,
            '({href: location.href, ready: document.readyState, hasDom: document.querySelectorAll("model-response, message-content, remy-plan-pill, mat-dialog-container, remy-confirmation-card-v2").length})',
        ) or {}
        if cid in st.get("href", "") and st.get("ready") == "complete" and st.get("hasDom", 0) > 0:
            time.sleep(1.2)
            return
    time.sleep(1.2)


def needs_text_confirm(state: Dict[str, Any]) -> bool:
    if state.get("thinking") or state.get("stopBtn"):
        return False
    footer = (state.get("footerText") or "").lower()
    return (
        "đang chờ bạn cung cấp thông tin" in footer
        or "waiting for your input" in footer
        or "needs your input" in footer
    )


def process_one_thread(
    cli: SharedChromeCDPClient,
    sid: str,
    item: Dict[str, Any],
    baseline_pages: Dict[str, str],
    pass_num: int,
) -> Dict[str, Any]:
    code = item["tab_code"]
    email = item["target_email"]
    cid = item["cid"]
    navigate_to_cid(cli, sid, cid)

    clicks: List[Dict[str, Any]] = []
    final_state: Dict[str, Any] = {}

    for step_idx in range(4):
        res = eval_js(cli, sid, FIND_AND_CLICK_JS)
        popup_url = check_oauth_popup(cli, baseline_pages)
        if popup_url:
            raise RuntimeError(f"OAUTH_POPUP_DETECTED at {email}/{code} ({cid}): {popup_url}")

        action = res.get("action")
        if action in ("clicked_dialog", "clicked_card"):
            clicks.append({"step": step_idx + 1, **res})
            time.sleep(2.5 if action == "clicked_card" else 3.0)
            continue
        final_state = res
        break
    else:
        final_state = eval_js(cli, sid, FIND_AND_CLICK_JS)

    text_sent = False
    if not clicks and needs_text_confirm(final_state):
        send_res = eval_js(cli, sid, build_send_text_js(CONFIRM_TEXT_REPLY))
        if send_res.get("ok"):
            text_sent = True
            time.sleep(2.5)
            final_state = eval_js(cli, sid, FIND_AND_CLICK_JS)

    chips = final_state.get("chips") or []
    if final_state.get("thinking") or final_state.get("stopBtn"):
        status = "RUNNING"
    elif clicks or text_sent:
        status = "CONFIRMED_TRIGGERED"
    elif needs_text_confirm(final_state):
        status = "WAITING_INPUT"
    else:
        status = "IDLE_OR_DONE"

    record = {
        "pass": pass_num,
        "tab_code": code,
        "target_email": email,
        "action_name": item.get("action_name", ""),
        "cid": cid,
        "clicks": clicks,
        "text_sent": text_sent,
        "has_schedule_chip": len(chips) > 0,
        "schedule_chips": chips,
        "status": status,
        "footer_text": final_state.get("footerText", ""),
        "thinking": bool(final_state.get("thinking")),
        "stop_btn": bool(final_state.get("stopBtn")),
        "last_resp_tail": final_state.get("lastRespTail", ""),
    }
    print(
        f"[P{pass_num}] {email[:12]} | {code} ({cid}) -> {status} | chip={len(chips)} | clicks={len(clicks)} | text_sent={text_sent}",
    )
    return record


def run_pass_group(
    cli: SharedChromeCDPClient,
    tabs_by_email: Dict[str, str],
    items: List[Dict[str, Any]],
    baseline_pages: Dict[str, str],
    pass_num: int,
) -> List[Dict[str, Any]]:
    by_email: Dict[str, List[Dict[str, Any]]] = {}
    for it in items:
        by_email.setdefault(it["target_email"].lower(), []).append(it)

    out_records: List[Dict[str, Any]] = []
    for email, grp in by_email.items():
        tid = tabs_by_email.get(email)
        if not tid:
            raise RuntimeError(f"Không tìm thấy tab nền cho {email}")
        att = cli.call("Target.attachToTarget", {"targetId": tid, "flatten": True}, timeout=10.0)
        sid = att["result"]["sessionId"]
        try:
            for item in grp:
                rec = process_one_thread(cli, sid, item, baseline_pages, pass_num=pass_num)
                out_records.append(rec)
        finally:
            cli.call("Target.detachFromTarget", {"sessionId": sid}, timeout=5.0)
    return out_records


def main() -> None:
    if not LAUNCH_REPORT.exists():
        raise FileNotFoundError(f"Không thấy báo cáo phát: {LAUNCH_REPORT}")
    launch_data = json.loads(LAUNCH_REPORT.read_text(encoding="utf-8"))
    tabs = launch_data.get("tabs", [])
    if not tabs:
        raise RuntimeError("WAVE4_LAUNCH_REPORT.json không có luồng nào")

    cli = SharedChromeCDPClient(auto_watch=False)
    try:
        tabs_by_email = find_tabs_by_email(cli)
        baseline_pages = snapshot_page_targets(cli)
        print(f"ATTACHED_ACCOUNTS={list(tabs_by_email.keys())} TOTAL_THREADS={len(tabs)}")

        p1 = run_pass_group(cli, tabs_by_email, tabs, baseline_pages, pass_num=1)

        print("=== CHỜ 35s SANG VÒNG 2 (BẮT HỘP THOẠI DRIVE / CHIP LỊCH) ===")
        time.sleep(35.0)
        p2 = run_pass_group(cli, tabs_by_email, tabs, baseline_pages, pass_num=2)

        # Vòng 3 quét những luồng chưa có schedule chip hoặc vẫn WAITING_INPUT hoặc vừa mới bấm
        tab_by_code = {t["tab_code"]: t for t in tabs}
        need_p3 = [
            tab_by_code[r["tab_code"]]
            for r in p2
            if (not r["has_schedule_chip"]) or r["status"] in ("WAITING_INPUT", "CONFIRMED_TRIGGERED")
        ]
        p3: List[Dict[str, Any]] = []
        if need_p3:
            print(f"=== CHỜ 45s SANG VÒNG 3 CHO {len(need_p3)} LUỒNG CHƯA XÁC NHẬN CHIP ===")
            time.sleep(45.0)
            p3 = run_pass_group(cli, tabs_by_email, need_p3, baseline_pages, pass_num=3)

        # Hợp nhất trạng thái mới nhất của từng tab_code
        latest_by_code: Dict[str, Dict[str, Any]] = {r["tab_code"]: r for r in p2}
        for r in p3:
            latest_by_code[r["tab_code"]] = r
        latest_list = [latest_by_code[t["tab_code"]] for t in tabs if t["tab_code"] in latest_by_code]

        summary = {
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            "total_threads": len(tabs),
            "chips_detected_count": sum(1 for r in latest_list if r["has_schedule_chip"]),
            "waiting_input_count": sum(1 for r in latest_list if r["status"] == "WAITING_INPUT"),
            "latest": latest_list,
            "pass1": p1,
            "pass2": p2,
            "pass3": p3,
        }
        CONFIRM_REPORT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(
            f"SAVED_CONFIRM_REPORT={CONFIRM_REPORT} | chips_detected={summary['chips_detected_count']}/{len(tabs)} | waiting={summary['waiting_input_count']}"
        )
    finally:
        cli.close()


if __name__ == "__main__":
    main()
