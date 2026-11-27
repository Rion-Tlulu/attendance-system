// NVDA＋Chrome で読み上げを確認する（docs/testing.md「NVDA による読み上げ確認」）。
//
// 判定は NVDA 自身のログ（ログレベル「入出力」の Speaking 行）で行う。キー操作中に限らず、
// ページ表示やライブ領域で自動的に読み上げた内容も含めて、NVDA が実際に話した文を調べる。
// ログレベルは実行中だけ「入出力」にし、終了後に元へ戻す。
//
// 対象は verify_settings で起動した検証用サーバー（DB のコピー）。本番・実 DB には実行しない。
// 実行中は NVDA がキーボードと音声を使うため、PC を操作しないこと。
const fs = require("fs");
const os = require("os");
const path = require("path");
const { nvdaTest: test } = require("@guidepup/playwright");
const { NVDAKeyCodeCommands } = require("@guidepup/guidepup");
const { expect } = require("@playwright/test");

// インストール済みの Chrome（channel: chrome）に合わせる。既定の名前は Playwright 同梱版のもの。
// 日本語の NVDA は「|」を「タテセン」と読むため、ページのタイトルでは一致しない。
require(require.resolve("@guidepup/playwright/lib/applicationNameMap.js"))
  .applicationNameMap.chromium = "Google Chrome";
const { resolveGuidepupUserConfigPath } = require(
  require.resolve("@guidepup/guidepup/lib/windows/NVDA/config/resolveGuidepupUserConfigPath.js"),
);

const BASE = (process.env.CHECK_BASE_URL || "http://127.0.0.1:8765").replace(/\/$/, "");
const PASSWORD = process.env.CHECK_PASSWORD || "";
const NVDA_LOG = path.join(os.tmpdir(), "nvda.log");
const OUT = path.join(__dirname, "nvda-results.json");
const results = {};

// seed_verification_data.py と同じ「今月」と「前月末」。
const now = new Date(new Date().toLocaleString("en-US", { timeZone: "Asia/Tokyo" }));
const thisMonth = new Date(now.getFullYear(), now.getMonth(), 1);
const previousLast = new Date(now.getFullYear(), now.getMonth(), 0);
const ym = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
const jaDate = (d) => new RegExp(`${d.getFullYear()}年\\s*${d.getMonth() + 1}月\\s*${d.getDate()}日`);

// NVDA のログレベルを実行中だけ「入出力」にする。
const iniPath = path.join(resolveGuidepupUserConfigPath(), "nvda.ini");
let iniBackup = null;
test.beforeAll(() => {
  if (!PASSWORD) throw new Error("CHECK_PASSWORD を設定してください。");
  iniBackup = fs.readFileSync(iniPath, "utf8");
  fs.writeFileSync(iniPath, iniBackup.replace(/(\n\s*loggingLevel\s*=\s*)\w+/, "$1IO"), "utf8");
});
test.afterAll(() => {
  if (iniBackup !== null) fs.writeFileSync(iniPath, iniBackup, "utf8");
});

const logSize = () => (fs.existsSync(NVDA_LOG) ? fs.statSync(NVDA_LOG).size : 0);

// ログの指定位置以降の Speaking 行から、読み上げた文字列だけを取り出す。
function speechSince(offset) {
  const text = fs.readFileSync(NVDA_LOG).subarray(offset).toString("utf8");
  return text.split(/\r?\n/)
    .filter((line) => line.startsWith("Speaking ["))
    .map((line) => [...line.matchAll(/'((?:[^'\\]|\\.)*)'/g)]
      .map((m) => m[1].replace(/\\u3000/g, "　"))
      .filter((s) => !/^[a-z]{2}_[A-Z]{2}$/.test(s))
      .join(", "))
    .filter(Boolean);
}

async function heard(page, action, wait = 1500) {
  const offset = logSize();
  await action();
  await page.waitForTimeout(wait);
  return speechSince(offset);
}

function record(name, spoken, checks) {
  results[name] = { spoken, checks: Object.fromEntries(checks) };
  fs.writeFileSync(OUT, JSON.stringify(results, null, 1), "utf8");
  for (const [label, ok] of checks) {
    expect.soft(ok, `${name}: ${label}\n読み上げ: ${spoken.join(" / ")}`).toBe(true);
  }
}

async function login(page, number) {
  await page.goto(BASE + "/accounts/login/");
  await page.fill("#id_username", number);
  await page.fill("#id_password", PASSWORD);
  await page.click("button.auth-submit");
  await page.waitForURL((url) => !url.pathname.startsWith("/accounts/login/"));
}

async function readDown(nvda, steps) {
  for (let i = 0; i < steps; i++) await nvda.next();
}

test("NVDA＋Chrome の読み上げ確認", async ({ page, nvda }) => {
  // 先に NVDA を Chrome の画面へ移す（以降は同じウィンドウで操作する）。
  await page.goto(BASE + "/accounts/login/");
  await nvda.navigateToWebContent();

  // 1. 打刻後：ログイン画面で種別と時刻を読み上げる（04章）
  await login(page, "99904");
  const kind = (await page.locator(".clock-actions button").first().innerText()).trim();
  const punch = await heard(page, async () => {
    await page.locator(".clock-actions button").first().click();
    await page.waitForURL("**/accounts/login/**");
  }, 4000);
  const punchText = punch.join(" / ");
  record("C01 打刻後のログイン画面", punch, [
    [`押した打刻（${kind}）の種別と時刻を「…を記録しました HH:MM」と自動で読み上げる`,
      new RegExp(`${kind}を記録しました\\s*\\d{1,2}:\\d{2}`).test(punchText)],
    ["続けて「ログアウトしました」を読み上げる", punchText.includes("ログアウトしました")],
    ["打刻結果に氏名・社員番号を含めない",
      !/移動|99904/.test(punch.filter((p) => p.includes("記録しました")).join(" "))],
  ]);

  // 確認する画面の URL を一覧からたどる（ID を固定しない）。
  await login(page, "99901");
  await page.goto(`${BASE}/management/attendance/?month=${ym(thisMonth)}&q=99904`);
  const a04Url = await page.locator(".table-wrap.desktop-only tbody a:has-text('詳細')").first().getAttribute("href");
  await page.goto(`${BASE}/management/corrections/?status=pending&q=99904`);
  const detailUrl = await page.locator(".table-wrap.desktop-only tbody a:has-text('詳細')").first().getAttribute("href");

  // 2. A01：ヘッダーの区切り、見出し・ランドマーク・表
  await page.goto(`${BASE}/management/attendance/?month=${ym(previousLast)}`);
  await page.locator("h1").waitFor();
  await nvda.navigateToWebContent();
  const header = await heard(page, () => readDown(nvda, 2));
  const heading = await heard(page, () => nvda.nextHeading());
  const landmarks = await heard(page, async () => { for (let i = 0; i < 4; i++) await nvda.nextLandmark(); });
  await nvda.navigateToWebContent();
  const table = await heard(page, async () => { await nvda.press("t"); await readDown(nvda, 4); });
  const a01 = [...header, "---", ...heading, "---", ...landmarks, "---", ...table];
  const a01Text = a01.join(" / ");
  const headingText = heading.join(" ");
  const tableText = table.join(" ");
  record("A01 見出し・ランドマーク・表", a01, [
    ["ヘッダーの「管理者画面」と氏名を続けて読まない（区切りがある）", !header.join(" ").includes("管理者画面検証")],
    ["H で「勤怠一覧 見出し レベル 1」へ移動できる",
      headingText.includes("勤怠一覧") && headingText.includes("見出し") && /レベル\s*1/.test(headingText)],
    ["メイン ランドマークがある", a01Text.includes("メイン ランドマーク")],
    ["検索ランドマーク（勤怠一覧の検索）がある", a01Text.includes("検索 ランドマーク")],
    ["T で表へ移動し「テーブル」と行数・列数を読む", tableText.includes("テーブル") && /\d+行\s*\d+列/.test(tableText)],
    // NVDA のログには記号を読み替える前の文字（「・」を含む）が残る。
    ["表の列見出し（氏名・社員番号）を読む", /氏名・?\s*社員番号/.test(tableText)],
  ]);

  // 3. A04（今月）：区切り、確定できない理由・絞り込みリンク、照合チェックボックス
  await page.goto(BASE + a04Url);
  await page.locator("#finalize-blockers").waitFor();
  await nvda.navigateToWebContent();
  const a04 = await heard(page, () => readDown(nvda, 36), 1000);
  const a04Text = a04.join(" / ");
  record("A04 確定できない理由", a04, [
    ["社員番号と年月を続けて読まない（「99904」の直後に年が続かない）", a04Text.includes("99904") && !/99904\d{4}年/.test(a04Text)],
    ["確定条件の件数を項目ごとに区切って読む（「1件審査中」にならない）", !/件審査中|件整合検査/.test(a04Text)],
    ["「次の理由で確定できません」を読む", a04Text.includes("次の理由で確定できません")],
    ["理由と件数（審査中の修正申請が 1件）を読む", /審査中の修正申請が\s*1件/.test(a04Text)],
    ["絞り込みリンク「申請一覧で審査中を確認」をリンクとして読む", /リンク, 申請一覧で審査中を確認/.test(a04Text)],
    ["月をまたぐ移動の申請を読む", a04Text.includes("月をまたぐ移動")],
    ["照合チェックボックスを「必須」と読み、操作前に「正しくない入力内容」と読まない",
      a04Text.includes("チェックボックス") && a04Text.includes("必須") && !a04Text.includes("正しくない入力内容")],
    ["月次確定ボタンを「使用不能」と読む", a04Text.includes("使用不能")],
  ]);

  // 4. 申請詳細：変更元 → 変更先、種別と状態の区切り
  await page.goto(BASE + detailUrl);
  await page.locator("dl.detail-head").waitFor();
  await nvda.navigateToWebContent();
  const detail = await heard(page, () => readDown(nvda, 22), 1000);
  const detailText = detail.join(" / ");
  record("申請詳細 変更元 → 変更先", detail, [
    ["「勤務日 変更元 → 変更先」を読む", /変更元.*変更先/.test(detailText)],
    ["移動元の日付（前月末）を読む", jaDate(previousLast).test(detailText)],
    ["移動先の日付（今月1日）を読む", jaDate(thisMonth).test(detailText)],
    ["種別と状態を区切って読む（「通常審査中」にならない）", detailText.includes("審査中") && !detailText.includes("通常審査中")],
  ]);

  // 5. 通知ボタン：名前・未読件数・開閉状態、開くとダイアログと見出し、Esc で戻る
  await page.goto(`${BASE}/management/attendance/?month=${ym(previousLast)}`);
  await page.locator("h1").waitFor();
  await nvda.navigateToWebContent();
  await page.locator(".topbar-switch").focus();
  const bell = await heard(page, () => nvda.press("Tab"));
  const opened = await heard(page, () => nvda.press("Enter"), 2500);
  const focusInPanel = await heard(page, () => nvda.perform(NVDAKeyCodeCommands.reportCurrentFocus));
  const closed = await heard(page, () => nvda.press("Escape"));
  const bellText = bell.join(" / ");
  const openedText = opened.join(" / ");
  record("通知ボタンとパネル", [...bell, "---", ...opened, "---", ...focusInPanel, "---", ...closed], [
    ["通知ボタンを「通知 未読 n 件」と読む", /通知\s*未読\s*\d+\s*件/.test(bellText)],
    ["ボタンで、閉じた状態（折りたたみ）とダイアログを開くことを伝える",
      bellText.includes("ボタン") && bellText.includes("折りたたみ") && bellText.includes("ダイアログあり")],
    ["開くと「通知 ダイアログ」と見出しを読む", openedText.includes("通知, ダイアログ") && openedText.includes("見出し")],
    ["開いた後のフォーカスは見出し「通知」", focusInPanel.join(" / ").includes("通知, 見出し")],
    ["Esc で閉じると通知ボタンへ戻る", /通知\s*未読\s*\d+\s*件/.test(closed.join(" / "))],
  ]);
});
