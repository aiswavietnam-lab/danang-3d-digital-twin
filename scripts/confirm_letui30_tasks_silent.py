import json
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\MARKDOWN\scripts")
from chrome_cdp_guardian import SharedChromeCDPClient

TARGET_EMAIL = "letui010190@gmail.com"
DRIVE_PROJ = Path(r"I:\My Drive\02 JOB\02 WORKING\VIBE CODE\DANANG_3D_DIGITAL_TWIN")
WAVE3_DIR = DRIVE_PROJ / "00_STATE" / "prompts" / "wave3_letui_30x"
LAUNCH_REPORT = WAVE3_DIR / "WAVE3_LETUI_LAUNCH_REPORT.json"
CONFIRM_REPORT = WAVE3_DIR / "WAVE3_LETUI_CONFIRM_REPORT.json"

CONFIRM_TEXT_REPLY = "Đồng ý, cho phép thực hiện kết nối và tiếp tục hoàn thành nhiệm vụ ngay."

FIND_AND_CLICK_JS = r"""(() => {
  const denyRe = /không, cảm ơn|không cho phép|từ chối|\bhủy\b|\bdừng\b|\bxóa\b|\bđóng\b|no, thanks|deny|cancel|reject|stop|delete|close/i;
  const priorityTiers = [
    ['cho phép cuộc trò chuyện này', 'allow for this chat', 'cho phép tất cả', 'allow all'],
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

  // Uu tien 1: <button> xac nhan trong mat-dialog-container / [role="dialog"] / [role="alertdialog"]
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

  // Uu tien 2: <button> xac nhan trong remy-confirmation-card-v2 / banner / model-response gem-button
  const cardButtons = Array.from(document.querySelectorAll(
    'remy-confirmation-card-v2 button, [data-test-id="banner-action-button"] button, model-response gem-button button'
  ));
  const bestCard = pickBestButton(cardButtons);
  if (bestCard) {
    bestCard.el.click();
    return { action: 'clicked_card', label: bestCard.txt };
  }

  // Thu thap trang thai hien tai neu khong co nut de bam
  const footerEl = document.querySelector('remy-goal-status-footer');
  const footerText = footerEl ? (footerEl.innerText || '').replace(/\s+/g, ' ').trim() : '';
  const thinking = Array.from(
    document.querySelectorAll('model-response:last-of-type .thinking-header, .thinking-header:not(.done)')
  ).some(el => !el.classList.contains('done'));
  const resps = Array.from(document.querySelectorAll('model-response, message-content'));
  const lastResp = resps.length ? (resps[resps.length - 1].innerText || '').replace(/\s+/g, ' ').trim() : '';
  const stopBtn = !!document.querySelector('input-area-v2 button[aria-label*="Dừng"], input-area-v2 button[aria-label*="Stop"]');

  return {
    action: 'none',
    footerText,
    thinking,
    stopBtn,
    lastRespTail: lastResp.slice(-400)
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
        raise RuntimeError(r["error"])
    res = r.get("result", {})
    if res.get("exceptionDetails"):
        raise RuntimeError(res["exceptionDetails"])
    return res.get("result", {}).get("value")


def find_letui_tab(cli: SharedChromeCDPClient) -> tuple[str, str]:
    res = cli.call("Target.getTargets", {})
    targets = res.get("result", {}).get("targetInfos", [])
    cand = [
        t
        for t in targets
        if t.get("type") == "page" and "gemini.google.com" in (t.get("url") or "")
    ]
    for t in cand:
        tid = t["targetId"]
        att = cli.call("Target.attachToTarget", {"targetId": tid, "flatten": True})
        sid = att.get("result", {}).get("sessionId")
        if not sid:
            continue
        acc = eval_js(cli, sid, '(window.WIZ_global_data && window.WIZ_global_data.oPEP7c) || ""')
        if acc == TARGET_EMAIL:
            return tid, sid
        try:
            cli.call("Target.detachFromTarget", {"sessionId": sid})
        except Exception:
            pass
    raise RuntimeError(f"Khong tim thay tab Gemini Web cua {TARGET_EMAIL}")


def snapshot_page_targets(cli: SharedChromeCDPClient) -> dict[str, str]:
    res = cli.call("Target.getTargets", {})
    return {
        t["targetId"]: t.get("url") or ""
        for t in res.get("result", {}).get("targetInfos", [])
        if t.get("type") == "page"
    }


def check_oauth_popup(cli: SharedChromeCDPClient, baseline_pages: dict[str, str]) -> str | None:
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
            '({href: location.href, ready: document.readyState, hasDom: document.querySelectorAll("model-response, message-content, remy-plan-pill, mat-dialog-container").length})',
        )
        if cid in st.get("href", "") and st.get("ready") == "complete" and st.get("hasDom", 0) > 0:
            time.sleep(1.5)
            return
    time.sleep(1.5)


def needs_text_confirm(state: dict[str, Any]) -> bool:
    if state.get("thinking") or state.get("stopBtn"):
        return False
    footer = (state.get("footerText") or "").lower()
    return "đang chờ bạn cung cấp thông tin" in footer


def process_one_thread(
    cli: SharedChromeCDPClient,
    sid: str,
    item: dict[str, Any],
    baseline_pages: dict[str, str],
    pass_num: int,
) -> dict[str, Any]:
    code = item["tab_code"]
    task_id = item["task_id"]
    cid = item["cid"]
    navigate_to_cid(cli, sid, cid)

    clicks: list[dict[str, Any]] = []
    final_state: dict[str, Any] = {}

    # Lap toi da 4 nhip moi luong de bam tron chuoi (vd: banner Ket noi -> dialog Ket noi -> the Cho phep)
    for step_idx in range(4):
        res = eval_js(cli, sid, FIND_AND_CLICK_JS)
        popup_url = check_oauth_popup(cli, baseline_pages)
        if popup_url:
            raise RuntimeError(f"OAUTH_POPUP_DETECTED at {code} ({cid}): {popup_url}")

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
        # Thu them 1 nhip gui tin nhan xac nhan thuan DOM neu dung cho xac nhan bang chu
        send_res = eval_js(cli, sid, build_send_text_js(CONFIRM_TEXT_REPLY))
        if send_res.get("ok"):
            text_sent = True
            time.sleep(2.5)
            final_state = eval_js(cli, sid, FIND_AND_CLICK_JS)

    if final_state.get("thinking") or final_state.get("stopBtn"):
        status = "RUNNING"
    elif clicks or text_sent:
        status = "CONFIRMED_TRIGGERED"
    elif "đang chờ bạn cung cấp thông tin" in (final_state.get("footerText") or "").lower():
        status = "WAITING_INPUT"
    else:
        status = "IDLE_OR_DONE"

    record = {
        "pass": pass_num,
        "tab_code": code,
        "task_id": task_id,
        "cid": cid,
        "clicks": clicks,
        "text_sent": text_sent,
        "status": status,
        "footer_text": final_state.get("footerText", ""),
        "thinking": bool(final_state.get("thinking")),
        "stop_btn": bool(final_state.get("stopBtn")),
        "last_resp_tail": final_state.get("lastRespTail", ""),
    }
    print(
        f"[P{pass_num}] {code} ({cid}) -> {status} | clicks={len(clicks)} | text_sent={text_sent} | footer={record['footer_text']!r}",
        flush=True,
    )
    return record


def main():
    if not LAUNCH_REPORT.exists():
        raise FileNotFoundError(f"Khong thay file bao cao: {LAUNCH_REPORT}")
    launch_data = json.loads(LAUNCH_REPORT.read_text(encoding="utf-8"))
    tabs = launch_data.get("tabs", [])
    if len(tabs) != 30:
        raise RuntimeError(f"Ky vong 30 luong, tim thay {len(tabs)}")

    cli = SharedChromeCDPClient(auto_watch=False)
    try:
        tid, sid = find_letui_tab(cli)
        baseline_pages = snapshot_page_targets(cli)
        print(f"ATTACHED_TAB={tid} ACCOUNT={TARGET_EMAIL} TOTAL={len(tabs)}", flush=True)

        pass1_records: list[dict[str, Any]] = []
        for item in tabs:
            rec = process_one_thread(cli, sid, item, baseline_pages, pass_num=1)
            pass1_records.append(rec)

        print("=== CHUYEN SANG VONG 2 (CHO 15S DE BAT XAC NHAN TANG 3 NEU CO) ===", flush=True)
        time.sleep(15.0)

        pass2_records: list[dict[str, Any]] = []
        for item in tabs:
            rec = process_one_thread(cli, sid, item, baseline_pages, pass_num=2)
            pass2_records.append(rec)

        tab_by_code = {t["tab_code"]: t for t in tabs}
        waiting_after_p2 = [r for r in pass2_records if r["status"] == "WAITING_INPUT"]
        pass3_followup: list[dict[str, Any]] = []
        if 1 <= len(waiting_after_p2) <= 5:
            print(f"=== QUET BU {len(waiting_after_p2)} LUONG WAITING_INPUT ===", flush=True)
            time.sleep(4.0)
            for wr in waiting_after_p2:
                rec3 = process_one_thread(cli, sid, tab_by_code[wr["tab_code"]], baseline_pages, pass_num=3)
                pass3_followup.append(rec3)

        summary = {
            "account": TARGET_EMAIL,
            "total_threads": len(tabs),
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "pass1_counts": {},
            "pass2_counts": {},
            "pass3_followup": pass3_followup,
            "pass1": pass1_records,
            "pass2": pass2_records,
        }
        for r in pass1_records:
            s = r["status"]
            summary["pass1_counts"][s] = summary["pass1_counts"].get(s, 0) + 1
        for r in pass2_records:
            s = r["status"]
            summary["pass2_counts"][s] = summary["pass2_counts"].get(s, 0) + 1

        CONFIRM_REPORT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print("SAVED_REPORT:", str(CONFIRM_REPORT), flush=True)
        print("PASS1_SUMMARY:", json.dumps(summary["pass1_counts"], ensure_ascii=False), flush=True)
        print("PASS2_SUMMARY:", json.dumps(summary["pass2_counts"], ensure_ascii=False), flush=True)
    finally:
        cli.close()


if __name__ == "__main__":
    main()
