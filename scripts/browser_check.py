"""実ブラウザーによる画面検証（要件定義書 10・21章、T07・T19 の自動化できる部分）。

Chromium・WebKit（Safari と同じエンジン）・Firefox と、iPhone・Android の端末エミュレーションで実行できる。

確認する内容
- 主要画面を幅 320・375・768・1280px で表示し、ページ全体に横スクロールが出ないこと
- 社員画面・管理者画面のヘッダー右上に「ログアウト」が見えていること
- axe-core による WCAG 2.0/2.1/2.2 A・AA の自動検査で違反がないこと
- キーボード：スキップリンク、通知パネル（開く→見出しへフォーカス→Esc→起点へ戻る）、
  スマートフォン幅のメニュー（Esc で閉じて起点へ戻る）、キーボードでのログアウト
- 読み上げ名（アクセシビリティツリー）：スクリーンリーダーに渡る名前・状態
  （通知ボタン「通知 未読 n 件」と開閉状態、メニュー、ログアウト、打刻ボタン、見出し・ランドマーク）
- ログイン画面の「ログイン情報を保存する」：チェック状態の記録・復元・削除、認証失敗・通信不可で
  記録しないこと、自動ログインしないこと、ブラウザーの保存領域に認証情報がないこと、
  JavaScript が無効でもログインできること（パスワードマネージャーの保存・自動入力そのものは手動で確認する）
- Credential Management API（Chromium だけ）：保存の依頼がログイン成功後だけであること、
  チェックがオンのときだけ取得すること、空の欄だけに入力し自動ログインしないこと
  （store()・get() を記録用の代わりに差し替えて確認する）

これは自動検査であり、実機の Safari やスクリーンリーダー（NVDA・VoiceOver）で聞いて確かめる確認や
目視確認の代わりにはならない。

準備（プロジェクトの仮想環境とは別の環境に入れる。requirements には追加しない）
    py -m venv %USERPROFILE%\\attendance-browser-check
    %USERPROFILE%\\attendance-browser-check\\Scripts\\python -m pip install playwright axe-playwright-python
    %USERPROFILE%\\attendance-browser-check\\Scripts\\python -m playwright install chromium webkit firefox

実行（開発サーバーを起動しておく。本番環境に対して実行しないこと）
    $env:CHECK_BASE_URL = "http://127.0.0.1:8000"
    $env:CHECK_EMPLOYEE_NUMBER = "一般社員の社員番号"
    $env:CHECK_ADMIN_NUMBER = "業務管理者の社員番号"
    $env:CHECK_PASSWORD = "両アカウントのパスワード（検証用アカウントを使う）"
    %USERPROFILE%\\attendance-browser-check\\Scripts\\python -X utf8 scripts/browser_check.py

ブラウザー・端末の切替（既定は Chromium・PC の4幅）
    $env:CHECK_BROWSER = "webkit"        # chromium / webkit / firefox
    $env:CHECK_DEVICE = "iPhone 13"      # Playwright の端末名（例 "iPhone SE"・"Pixel 7"）。指定時はその画面幅だけで検査
    $env:CHECK_CHANNEL = "chrome"        # chromium で導入済みの Chrome・Edge（"msedge"）を使う場合

結果は scripts/browser_check_output/<ブラウザー名または端末名>/（Git 管理外にすること）に
results.json とスクリーンショットとして保存し、問題があれば終了コード 1 で終わる。
"""

import json
import os
import re
import sys
from datetime import date
from pathlib import Path

from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("CHECK_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
EMPLOYEE_NUMBER = os.environ.get("CHECK_EMPLOYEE_NUMBER", "")
ADMIN_NUMBER = os.environ.get("CHECK_ADMIN_NUMBER", "")
PASSWORD = os.environ.get("CHECK_PASSWORD", "")
BROWSER = os.environ.get("CHECK_BROWSER", "chromium").strip().lower()
CHANNEL = os.environ.get("CHECK_CHANNEL", "").strip()
DEVICE = os.environ.get("CHECK_DEVICE", "").strip()
RUN_LABEL = (DEVICE or BROWSER).replace(" ", "_")
OUTPUT_DIR = Path(os.environ.get(
    "CHECK_OUTPUT_DIR", Path(__file__).resolve().parent / "browser_check_output",
)) / RUN_LABEL

WIDTHS = [320, 375, 768, 1280]
# axe の検査は代表の2幅（スマートフォン・PC）で行う
AXE_WIDTHS = {320, 1280}
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
TODAY = date.today()
MONTH = TODAY.strftime("%Y-%m")

EMPLOYEE_PAGES = {
    "E01_home": "/employee/",
    "E02_monthly": f"/employee/monthly/?month={MONTH}",
    "E03_daily": f"/employee/daily/{TODAY.year}/{TODAY.month}/{TODAY.day}/",
    "C02_overview": "/accounts/overview/",
    "C02_guide": "/accounts/guide/",
    "C03_notifications": "/notifications/",
    "password_change": "/accounts/password/change/",
}
ADMIN_PAGES = {
    "A01_attendance": f"/management/attendance/?month={MONTH}",
    "A02_corrections": "/management/corrections/",
    "A03_employees": "/management/employees/",
    "A03_create": "/management/employees/new/",
    "A05_audit": "/management/audit/",
    "A06_roles": "/management/roles/",
    "A07_departments": "/management/departments/new/",
    "C02_admin_account": "/management/account/",
    "C02_admin_guide": "/management/account/guide/",
    "bulk_export": "/management/exports/",
}
# ヘッダー右上のログアウトを確認する画面（ログイン後の画面）
LOGGED_IN_PREFIXES = ("/employee", "/management", "/notifications", "/accounts/overview", "/accounts/guide")


def main():
    if not (EMPLOYEE_NUMBER and ADMIN_NUMBER and PASSWORD):
        sys.exit("CHECK_EMPLOYEE_NUMBER・CHECK_ADMIN_NUMBER・CHECK_PASSWORD を設定してください。")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    results = {"run": RUN_LABEL, "overflow": [], "logout_hidden": [], "axe": {}, "keyboard": [],
               "accessible_names": [], "login_remember": [], "errors": []}
    axe = Axe()

    with sync_playwright() as playwright:
        if BROWSER not in {"chromium", "webkit", "firefox"}:
            sys.exit("CHECK_BROWSER は chromium・webkit・firefox のいずれかを指定してください。")
        browser = getattr(playwright, BROWSER).launch(**({"channel": CHANNEL} if CHANNEL else {}))
        context_options = {"locale": "ja-JP", "timezone_id": "Asia/Tokyo"}
        if DEVICE:
            if DEVICE not in playwright.devices:
                sys.exit(f"CHECK_DEVICE「{DEVICE}」は Playwright の端末一覧にありません。")
            device = dict(playwright.devices[DEVICE])
            device.pop("default_browser_type", None)
            context_options = {**device, **context_options}
        page = browser.new_context(**context_options).new_page()
        page.on("pageerror", lambda exc: results["errors"].append(f"JavaScript エラー: {exc}"))
        # 端末エミュレーションではその端末の画面幅だけで検査する。
        widths = [page.viewport_size["width"]] if DEVICE else WIDTHS

        for width in widths:
            check_page(page, axe, results, "anonymous", "C01_login", "/accounts/login/", width)

        check_login_remember(browser, context_options, results)
        check_credential_api(browser, context_options, results)

        login(page, EMPLOYEE_NUMBER)
        for name, path in EMPLOYEE_PAGES.items():
            for width in widths:
                check_page(page, axe, results, "employee", name, path, width)
        check_accessible_names(page, results, "employee")
        if not DEVICE:
            # タッチ端末ではキーボードを主な操作としないため、PC 表示でだけ確認する。
            check_keyboard(page, results)

        login(page, ADMIN_NUMBER)
        for name, path in ADMIN_PAGES.items():
            for width in widths:
                check_page(page, axe, results, "admin", name, path, width)
        check_accessible_names(page, results, "admin")
        browser.close()

    (OUTPUT_DIR / "results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8",
    )
    problems = results["overflow"] + results["logout_hidden"] + list(results["axe"]) + results["errors"]
    problems += [item for item in results["accessible_names"] + results["login_remember"] if item.startswith("NG")]
    print(json.dumps(results, ensure_ascii=False, indent=1))
    print("問題なし" if not problems else f"問題 {len(problems)} 件（{OUTPUT_DIR / 'results.json'}）")
    sys.exit(1 if problems else 0)


def login(page, employee_number):
    page.goto(BASE_URL + "/accounts/login/")
    page.fill("#id_username", employee_number)
    page.fill("#id_password", PASSWORD)
    page.click("button.auth-submit")
    page.wait_for_url(lambda url: "/accounts/login/" not in url, timeout=10000)


def check_page(page, axe, results, role, name, path, width):
    if not DEVICE:
        page.set_viewport_size({"width": width, "height": 900})
    response = page.goto(BASE_URL + path)
    if response is None or response.status != 200:
        results["errors"].append(f"{role}:{name} {path} の応答 {response.status if response else '-'}")
        return

    overflow = page.evaluate(
        "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
    )
    if overflow > 1:
        results["overflow"].append(f"{role}:{name} 幅{width}px で横に {overflow}px はみ出し")

    if path.startswith(LOGGED_IN_PREFIXES):
        logout = page.locator(".topbar-logout__button")
        box = logout.bounding_box() if logout.count() else None
        if not box or not logout.is_visible() or box["x"] + box["width"] > width + 1 or box["y"] > 80:
            results["logout_hidden"].append(f"{role}:{name} 幅{width}px でログアウトが右上に見えない")

    if DEVICE or width in AXE_WIDTHS:
        page.screenshot(path=str(OUTPUT_DIR / f"{role}_{name}_{width}.png"))
        report = axe.run(page, options={"runOnly": {"type": "tag", "values": AXE_TAGS}})
        for violation in report.response["violations"]:
            key = f"{violation['id']}（{violation['impact']}）"
            entry = results["axe"].setdefault(key, {"説明": violation["help"], "画面": [], "例": []})
            entry["画面"].append(f"{role}:{name}@{width}")
            if len(entry["例"]) < 3:
                entry["例"].append(violation["nodes"][0]["target"])


def check_keyboard(page, results):
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(BASE_URL + "/employee/")
    page.keyboard.press("Tab")
    first = page.evaluate("() => document.activeElement.classList.contains('skip-link')")
    results["keyboard"].append(f"最初の Tab がスキップリンク: {first}")
    if not first and BROWSER == "webkit":
        # WebKit（Safari）は既定で Tab がリンクに移動しない（Safari の「Tab キーで各項目を強調表示」
        # または Option＋Tab で移動する）。エンジンの既定動作のため、実機の Safari で設定を有効にして確認する。
        results["keyboard"].append("WebKit：既定では Tab がリンクを飛ばす（実機 Safari で設定を有効にして確認）")
    elif not first:
        results["errors"].append("最初の Tab でスキップリンクにフォーカスしない")

    page.focus("#notification-panel-open")
    page.keyboard.press("Enter")
    page.wait_for_selector("#notification-panel:not([hidden])", timeout=5000)
    page.wait_for_timeout(300)
    opened = page.evaluate("() => document.activeElement.id")
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    closed = page.evaluate("() => document.activeElement.id")
    results["keyboard"].append(f"通知パネル：開いた直後={opened}／Esc 後={closed}")
    if opened != "notification-panel-title" or closed != "notification-panel-open":
        results["errors"].append("通知パネルのフォーカス移動が 14章の条件と異なる")

    page.set_viewport_size({"width": 320, "height": 800})
    page.goto(BASE_URL + "/employee/")
    page.focus(".app-menu-toggle")
    page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    state = page.evaluate(
        "() => [document.activeElement.classList.contains('app-menu-toggle'),"
        " document.querySelector('.app-menu-toggle').getAttribute('aria-expanded')]"
    )
    results["keyboard"].append(f"メニュー（320px）：Esc 後に起点へ戻る={state[0]}／aria-expanded={state[1]}")
    if state != [True, "false"]:
        results["errors"].append("メニューが Esc で閉じない、または起点にフォーカスが戻らない（21章）")

    page.focus(".topbar-logout__button")
    page.keyboard.press("Enter")
    page.wait_for_url("**/accounts/login/**", timeout=10000)
    results["keyboard"].append("キーボードでログアウトできる: True")


REMEMBER_PREFERENCE_KEY = "attendance.login.remember"  # static/js/login.js と同じ名前
UNREGISTERED_NUMBER = "0"  # 存在しない社員番号（失敗の確認用。実在の社員の失敗回数を増やさない）


def check_login_remember(browser, context_options, results):
    """「ログイン情報を保存する」のチェック状態の記録（login.js）を確認する（11・15章）。

    パスワードマネージャーによる保存の確認・自動入力そのものは、自動テスト用のブラウザーに
    搭載されていないため、ここでは確認できない（実際のブラウザーで手動確認する）。
    """

    def expect(ok, label):
        results["login_remember"].append(f"{'OK' if ok else 'NG'} {label}")

    login_url = BASE_URL + "/accounts/login/"
    checkbox = "#id_remember_login"
    context = browser.new_context(**context_options)
    page = context.new_page()

    def stored():
        return page.evaluate(f"() => window.localStorage.getItem({REMEMBER_PREFERENCE_KEY!r})")

    def submit(number, password, remember):
        page.fill("#id_username", number)
        page.fill("#id_password", password)
        page.set_checked(checkbox, remember)
        page.click("button.auth-submit")

    def logout():
        page.click(".topbar-logout__button")
        page.wait_for_url("**/accounts/login/**", timeout=10000)

    page.goto(login_url)
    expect(not page.is_checked(checkbox) and stored() is None, "初回の表示ではチェックがオフで、記録もない")

    submit(UNREGISTERED_NUMBER, "wrong-password", True)
    page.wait_for_selector("#login-form-errors:not([hidden])")
    expect("/accounts/login/" in page.url and stored() is None and page.input_value("#id_password") == "",
           "認証に失敗したときはチェック状態を記録せず、パスワードを再表示しない")

    # 通信できない場合は、認証の失敗とは別の案内を出す（記録もしない）。
    page.route("**/accounts/login/", lambda route: route.abort() if route.request.method == "POST" else route.fallback())
    submit(EMPLOYEE_NUMBER, PASSWORD, True)
    page.wait_for_function(
        "() => document.querySelector('[data-login-error-list]').textContent.includes('通信できませんでした')"
    )
    expect(stored() is None, "通信できないときは通信の案内を表示し、チェック状態を記録しない")
    page.unroute("**/accounts/login/")

    submit(EMPLOYEE_NUMBER, PASSWORD, True)
    page.wait_for_url(lambda url: "/accounts/login/" not in url, timeout=10000)
    expect(stored() == "on", "チェックありでログインに成功すると、チェック状態（オン）を記録する")
    storages = page.evaluate("() => JSON.stringify([Object.entries(localStorage), Object.entries(sessionStorage)])")
    cookies = page.evaluate("() => document.cookie")
    expect(PASSWORD not in storages + cookies and EMPLOYEE_NUMBER not in storages,
           "localStorage・sessionStorage・Cookie に社員番号とパスワードを保存しない")

    logout()
    page.wait_for_timeout(500)
    expect(page.is_checked(checkbox), "次回の表示では、チェックが入った状態に戻る")
    expect("/accounts/login/" in page.url and page.input_value("#id_password") == "",
           "自動ログインせず、アプリはパスワード欄に入力しない")

    submit(EMPLOYEE_NUMBER, PASSWORD, False)
    page.wait_for_url(lambda url: "/accounts/login/" not in url, timeout=10000)
    expect(stored() is None, "チェックなしでログインに成功すると、以前の記録を削除する")
    logout()
    expect(not page.is_checked(checkbox), "次回の表示では、チェックなしに戻る")
    context.close()

    # JavaScript が無効でも、フォームの通常送信でログインできる。
    context = browser.new_context(**context_options, java_script_enabled=False)
    page = context.new_page()
    page.goto(login_url)
    page.fill("#id_username", EMPLOYEE_NUMBER)
    page.fill("#id_password", PASSWORD)
    page.click("button.auth-submit")
    page.wait_for_url(lambda url: "/accounts/login/" not in url, timeout=10000)
    expect(True, "JavaScript が無効でも通常の送信でログインできる")
    context.close()


def check_credential_api(browser, context_options, results):
    """Credential Management API を使う流れ（login.js）を確認する。対応ブラウザー（Chromium）だけ。

    自動テスト用のブラウザーにはパスワードマネージャーがないため、navigator.credentials の
    store()・get() を記録用の代わりに差し替え、呼ばれる条件と入力欄への反映を確認する。
    """

    def expect(ok, label):
        results["login_remember"].append(f"{'OK' if ok else 'NG'} [API] {label}")

    login_url = BASE_URL + "/accounts/login/"
    checkbox = "#id_remember_login"

    def open_context(get_result):
        """get_result：none（保存なし）・saved（保存あり）・slow（保存あり・取得に時間がかかる）"""
        calls = []
        context = browser.new_context(**context_options)
        context.expose_function("__recordCredentialCall", lambda *args: calls.append(list(args)))
        saved = json.dumps({"type": "password", "id": EMPLOYEE_NUMBER, "password": PASSWORD})
        context.add_init_script(f"""
            if ("PasswordCredential" in window && navigator.credentials) {{
              navigator.credentials.store = async (credential) => {{
                window.__recordCredentialCall("store", credential.id, Boolean(credential.password));
              }};
              navigator.credentials.get = async (options) => {{
                window.__recordCredentialCall("get", options && options.mediation);
                if ({json.dumps(get_result)} === "none") return null;
                await new Promise((resolve) => setTimeout(resolve, {json.dumps(get_result)} === "slow" ? 1500 : 0));
                return {saved};
              }};
            }}
        """)
        return context, context.new_page(), calls

    def submit(page, number, password, remember):
        page.fill("#id_username", number)
        page.fill("#id_password", password)
        page.set_checked(checkbox, remember)
        page.click("button.auth-submit")

    def logout(page):
        page.click(".topbar-logout__button")
        page.wait_for_url("**/accounts/login/**", timeout=10000)

    context, page, calls = open_context("none")
    page.goto(login_url)
    if not page.evaluate("() => window.isSecureContext && 'PasswordCredential' in window"):
        results["login_remember"].append("（このブラウザーは Credential Management API に対応していないため、[API] の確認は省略）")
        context.close()
        return
    expect(not calls, "初回の表示（チェックオフ）では保存済みの情報を取得しない")

    submit(page, UNREGISTERED_NUMBER, "wrong-password", True)
    page.wait_for_selector("#login-form-errors:not([hidden])")
    expect(not [c for c in calls if c[0] == "store"], "認証に失敗したときは保存を依頼しない")

    submit(page, EMPLOYEE_NUMBER, PASSWORD, True)
    page.wait_for_url(lambda url: "/accounts/login/" not in url, timeout=10000)
    stores = [c for c in calls if c[0] == "store"]
    expect(stores == [["store", EMPLOYEE_NUMBER, True]], "チェックありでログインに成功したときだけ、保存を1回依頼する")

    logout(page)
    page.wait_for_timeout(500)
    expect(["get", "silent"] in calls, "次回の表示（チェックオン）では確認画面なしで取得を試みる")
    expect(page.input_value("#id_password") == "" and "/accounts/login/" in page.url,
           "保存済みの情報がない場合は何も入力せず、手入力でログインできる状態のまま")

    calls.clear()
    submit(page, EMPLOYEE_NUMBER, PASSWORD, False)
    page.wait_for_url(lambda url: "/accounts/login/" not in url, timeout=10000)
    expect(not [c for c in calls if c[0] == "store"], "チェックなしでは保存を依頼しない")
    logout(page)
    page.wait_for_timeout(500)
    expect(not [c for c in calls if c[0] == "get"], "チェックオフに戻した後は取得しない")
    context.close()

    # 保存済みの情報がある場合：空の欄に入力し、ログインボタンは押さない。入力した内容で変更・ログインできる。
    context, page, calls = open_context("saved")
    page.goto(login_url)
    submit(page, EMPLOYEE_NUMBER, PASSWORD, True)
    page.wait_for_url(lambda url: "/accounts/login/" not in url, timeout=10000)
    logout(page)
    page.wait_for_function("() => document.querySelector('#id_password').value !== ''", timeout=5000)
    page.wait_for_timeout(1000)
    expect(page.input_value("#id_username") == EMPLOYEE_NUMBER and "/accounts/login/" in page.url,
           "保存済みの社員番号とパスワードを入力し、自動ログインはしない")
    page.fill("#id_username", "99999")
    expect(page.input_value("#id_username") == "99999", "自動入力された内容を手で変更できる")
    page.fill("#id_username", EMPLOYEE_NUMBER)
    page.click("button.auth-submit")
    page.wait_for_url(lambda url: "/accounts/login/" not in url, timeout=10000)
    expect(True, "自動入力された内容でログインできる")
    context.close()

    # 取得より先に利用者が入力した場合は上書きしない。
    context, page, calls = open_context("slow")
    page.goto(login_url)
    submit(page, EMPLOYEE_NUMBER, PASSWORD, True)
    page.wait_for_url(lambda url: "/accounts/login/" not in url, timeout=10000)
    page.click(".topbar-logout__button")
    page.wait_for_url("**/accounts/login/**", timeout=10000)
    page.fill("#id_username", "12345")
    page.wait_for_timeout(2500)
    expect(page.input_value("#id_username") == "12345" and page.input_value("#id_password") == "",
           "利用者がすでに入力した内容は上書きしない")
    context.close()


def check_accessible_names(page, results, role):
    """スクリーンリーダーに渡る名前・状態を、アクセシビリティツリー（role と accessible name）で確認する。"""

    def expect(ok, label):
        results["accessible_names"].append(f"{'OK' if ok else 'NG'} {role}: {label}")

    if not DEVICE:
        page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(BASE_URL + ("/employee/" if role == "employee" else "/management/attendance/"))

    bell = page.get_by_role("button", name="通知")
    expect(bell.count() == 1, "通知ボタンの読み上げ名が「通知」で始まる")
    expect(page.get_by_role("button", name=re.compile(r"^通知\s*未読\s*\d+\s*件")).count() == 1,
           "通知ボタンの読み上げ名に未読件数を含む（通知 未読 n 件）")
    expect(bell.count() == 1 and bell.first.get_attribute("aria-expanded") == "false",
           "通知ボタンが閉じた状態（aria-expanded=false）を伝える")
    expect(page.get_by_role("button", name="ログアウト", exact=True).count() == 1, "「ログアウト」ボタンの読み上げ名")
    expect(page.get_by_role("main").count() == 1, "main ランドマークが1つある")
    expect(page.get_by_role("heading", level=1).count() == 1, "h1 見出しが1つある")
    expect(page.get_by_role("link", name="本文へ移動").count() == 1, "スキップリンク「本文へ移動」")

    if role == "employee":
        group = page.get_by_role("group", name="打刻操作")
        expect(group.count() == 1, "打刻ボタンが「打刻操作」グループにまとまっている")
        texts = [text.strip() for text in group.get_by_role("button").all_inner_texts()] if group.count() else []
        labels = ("出勤", "退勤", "休憩開始", "休憩終了")
        expect(bool(texts) and all(any(label in text for label in labels) for text in texts),
               f"打刻ボタンの読み上げ名に操作名を含む（{'、'.join(texts)}）")
    else:
        expect(page.get_by_role("search", name="勤怠一覧の検索").count() == 1, "A01 の検索フォームに名前がある")
        if page.viewport_size["width"] < 768:
            # 10章：スマートフォンでは社員単位のカード（項目名付きの定義リスト）に切り替える。
            cards = page.locator(".mobile-cards .record-card")
            expect(cards.count() >= 1 and cards.first.is_visible()
                   and cards.first.locator("dt").count() >= 1,
                   "A01 の一覧がスマートフォンでは項目名付きのカードで読み上げられる")
        else:
            expect(page.get_by_role("table").count() >= 1, "A01 の一覧が表として読み上げられる")

    # 狭い画面のメニュー：開閉状態を読み上げ可能にする（21章）。
    if not DEVICE:
        page.set_viewport_size({"width": 320, "height": 800})
        page.goto(page.url)
    menu = page.get_by_role("button", name="メニュー")
    if menu.count() and menu.first.is_visible():
        menu.first.click()
        page.wait_for_timeout(300)
        expect(menu.first.get_attribute("aria-expanded") == "true", "メニューを開くと aria-expanded=true になる")
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
        expect(menu.first.get_attribute("aria-expanded") == "false", "Esc で閉じると aria-expanded=false に戻る")
    else:
        expect(False, "狭い画面で「メニュー」ボタンが見える")
    if not DEVICE:
        page.set_viewport_size({"width": 1280, "height": 900})


if __name__ == "__main__":
    main()
