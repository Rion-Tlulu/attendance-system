const { withGuidepup } = require("@guidepup/playwright");

// スクリーンリーダーは画面を表示したブラウザーでしか動かないため、withGuidepup が
// 表示ありの実行と1件ずつの実行に設定する。インストール済みの Chrome を使う。
module.exports = withGuidepup({
  testDir: ".",
  testMatch: "nvda.spec.js",
  timeout: 10 * 60 * 1000,
  reporter: [["list"]],
  use: {
    channel: "chrome",
    locale: "ja-JP",
    timezoneId: "Asia/Tokyo",
    viewport: { width: 1280, height: 900 },
  },
});
