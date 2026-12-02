# -*- coding: utf-8 -*-
"""
東華宿舍電費自動查詢 + Discord 通知
- 只會「讀取」餘額，不會按任何開/關電按鈕
- 用法：python check_power.py           正常執行並發送 Discord
        python check_power.py --test    只查詢並印出結果，不發 Discord
        python check_power.py --show    開啟看得見的瀏覽器（除錯用）
"""
import os
import re
import sys
import json
import datetime
import urllib.request
from pathlib import Path

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

ACCOUNT = os.getenv("NDHU_ACCOUNT", "").strip()
PASSWORD = os.getenv("NDHU_PASSWORD", "").strip()
WEBHOOK = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
THRESHOLD = float(os.getenv("WARN_THRESHOLD", "50"))
MENTION = os.getenv("WARN_MENTION", "@everyone").strip()

LOGIN_URL = "https://www.aotech.tw/ndhu_power/index.php"
MEMBER_URL = "https://www.aotech.tw/ndhu_power/new-member2.php"

LOG_FILE = BASE_DIR / "power_log.csv"
DEBUG_DIR = BASE_DIR / "debug"

TEST_MODE = "--test" in sys.argv
SHOW_BROWSER = "--show" in sys.argv


def log(msg):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    with open(BASE_DIR / "run.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def send_discord(content):
    if TEST_MODE:
        log("[測試模式] 不發送 Discord，內容如下：\n" + content)
        return
    if not WEBHOOK:
        log("沒有設定 DISCORD_WEBHOOK_URL，略過發送")
        return
    data = json.dumps({"content": content, "allowed_mentions": {"parse": ["everyone", "roles", "users"]}}).encode("utf-8")
    req = urllib.request.Request(
        WEBHOOK, data=data,
        headers={"Content-Type": "application/json", "User-Agent": "ndhu-power-bot/1.0"},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        log(f"Discord 發送完成 (HTTP {r.status})")


# 找「學生登入」那一區的帳號、密碼欄位，並幫它們加上標記，避免填到管理員登入
FIND_STUDENT_FORM_JS = r"""
() => {
  const visible = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const pwds = [...document.querySelectorAll('input[type=password]')].filter(visible);
  if (pwds.length === 0) return 'no-password-field';
  let target = null, box = null;
  for (const p of pwds) {
    let node = p;
    for (let i = 0; i < 8 && node; i++) {
      node = node.parentElement;
      if (node && /學生|Student/i.test(node.innerText || '') && !/管理員/.test(node.innerText || '')) {
        target = p; box = node; break;
      }
    }
    if (target) break;
  }
  if (!target) { target = pwds[pwds.length - 1]; box = target.form || target.parentElement.parentElement; }
  const texts = [...box.querySelectorAll('input:not([type]), input[type=text], input[type=number], input[type=tel], input[type=email]')].filter(visible);
  if (texts.length === 0) return 'no-account-field';
  texts[0].setAttribute('data-bot', 'account');
  target.setAttribute('data-bot', 'password');
  const btn = [...box.querySelectorAll('button, input[type=submit], input[type=button], a')]
      .find(b => visible(b) && /登入|Login/i.test(b.innerText || b.value || ''));
  if (btn) btn.setAttribute('data-bot', 'submit');
  return 'ok';
}
"""


def parse_balance(text):
    m = re.search(r"購電餘額[^0-9\-]*(-?[\d,]+(?:\.\d+)?)", text)
    if not m:
        m = re.search(r"Balance[^0-9\-]*(-?[\d,]+(?:\.\d+)?)", text)
    return float(m.group(1).replace(",", "")) if m else None


def fetch_balance():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not SHOW_BROWSER)
        page = browser.new_page(locale="zh-TW")
        page.on("dialog", lambda d: d.dismiss())  # 網頁跳 alert 時不要卡住
        try:
            page.goto(LOGIN_URL, wait_until="networkidle", timeout=45000)
            status = page.evaluate(FIND_STUDENT_FORM_JS)
            if status != "ok":
                raise RuntimeError(f"找不到學生登入欄位（{status}），網站可能改版了")

            page.fill('[data-bot=account]', ACCOUNT)
            page.fill('[data-bot=password]', PASSWORD)
            if page.locator('[data-bot=submit]').count():
                page.click('[data-bot=submit]')
            else:
                page.press('[data-bot=password]', "Enter")
            page.wait_for_load_state("networkidle", timeout=30000)

            if "new-member2.php" not in page.url:
                page.goto(MEMBER_URL, wait_until="networkidle", timeout=45000)

            body = page.inner_text("body")
            if "購電餘額" not in body and "Balance" not in body:
                raise RuntimeError("登入失敗或看不到餘額，可能是帳號密碼錯了（密碼被改過？）")

            balance = parse_balance(body)
            if balance is None:
                raise RuntimeError("有進到頁面但讀不到餘額數字，網站格式可能改了")

            room = re.search(r"房號[^：:]*[：:]\s*(\S+)", body)
            room = room.group(1) if room else "?"
            return balance, room
        except Exception:
            DEBUG_DIR.mkdir(exist_ok=True)
            try:
                page.screenshot(path=str(DEBUG_DIR / "last_error.png"), full_page=True)
                (DEBUG_DIR / "last_error.html").write_text(page.content(), encoding="utf-8")
            except Exception:
                pass
            raise
        finally:
            browser.close()


def save_history(balance):
    new = not LOG_FILE.exists()
    with open(LOG_FILE, "a", encoding="utf-8-sig" if new else "utf-8") as f:
        if new:
            f.write("時間,餘額(NTD)\n")
        f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M},{balance}\n")


def daily_usage_hint(balance):
    """用前一筆紀錄估算一天大概用多少、還能撐幾天"""
    if not LOG_FILE.exists():
        return ""
    rows = LOG_FILE.read_text(encoding="utf-8-sig").strip().splitlines()[1:]
    if not rows:
        return ""
    try:
        t_str, b_str = rows[-1].split(",")
        t_prev = datetime.datetime.strptime(t_str, "%Y-%m-%d %H:%M")
        b_prev = float(b_str)
    except ValueError:
        return ""
    days = (datetime.datetime.now() - t_prev).total_seconds() / 86400
    used = b_prev - balance
    if days < 0.5 or used <= 0:  # 間隔太短或中間有儲值，就不估
        return ""
    per_day = used / days
    return f"\n📉 上次查詢到現在平均每天用 {per_day:.1f} 元，照這速度大約還能撐 {balance / per_day:.1f} 天"


def main():
    if not ACCOUNT or not PASSWORD:
        log("請先在 .env 填好 NDHU_ACCOUNT 和 NDHU_PASSWORD")
        sys.exit(1)
    try:
        balance, room = fetch_balance()
    except Exception as e:
        log(f"查詢失敗：{e}")
        send_discord(f"❌ **電費查詢失敗**\n原因：{e}\n請手動上網確認餘額：{MEMBER_URL}")
        sys.exit(2)

    hint = daily_usage_hint(balance)
    save_history(balance)
    log(f"房號 {room} 餘額 {balance} 元")

    if balance < THRESHOLD:
        msg = (f"{MENTION} ⚠️ **電費快用完了！**\n房號 {room} 剩餘 **{balance} 元**"
               f"（低於 {THRESHOLD:g} 元）\n請盡快儲值，避免斷電！{hint}")
    else:
        msg = f"🔌 房號 {room} 目前電費餘額：**{balance} 元**{hint}"
    send_discord(msg)


if __name__ == "__main__":
    main()
