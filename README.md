# 勤怠管理システム

社員が出勤・退勤・休憩を記録し、業務管理者が記録の確認・修正承認・月次確定・CSV 出力を行う Web アプリケーションです（Python / Django / SQLite）。

- 要件定義書：「勤怠管理システム 要件定義書 最小構成版 v1.5.7」（PDF。リポジトリには含まれていません。入手先は前任者・管理者に確認してください）
- 位置付け：**ポートフォリオ用デモ**。実業務の本番運用は対象外です（要件定義書 01章・U10）。本番相当の受入試験は実施していません。

このファイルは、初めてこのプロジェクトを担当する人が **このファイルだけで** 環境構築・起動・テスト・運用・障害対応・引き継ぎを行えるように書いています。プロジェクト内の Markdown 文書はこのファイルだけです（設計判断や注意点の詳細は、各ソースファイルの docstring とコメントにあります）。

## 目次

1. [主な機能と画面](#1-主な機能と画面)
2. [使用技術・動作環境](#2-使用技術動作環境)
3. [開発環境の構築と起動](#3-開発環境の構築と起動)
4. [新しい環境の初期セットアップ](#4-新しい環境の初期セットアップ)
5. [環境変数](#5-環境変数)
6. [ディレクトリ構成](#6-ディレクトリ構成)
7. [システム構成と処理の流れ](#7-システム構成と処理の流れ)
8. [データベース](#8-データベース)
9. [重要な業務ルール（変更時の注意）](#9-重要な業務ルール変更時の注意)
10. [開発の進め方](#10-開発の進め方)
11. [テスト](#11-テスト)
12. [運用・保守](#12-運用保守)
13. [セキュリティ](#13-セキュリティ)
14. [トラブルシューティング](#14-トラブルシューティング)
15. [引き継ぎ](#15-引き継ぎ)
16. [ライセンス・外部素材](#16-ライセンス外部素材)

---

## 1. 主な機能と画面

業務上の役割は「一般社員」と「業務管理者」の 2 種類です。管理者も社員画面で自分の勤怠を記録します。所属部署だけでは権限を与えません。

| 画面 ID | 画面 | 利用者 | URL | 主なファイル |
|---|---|---|---|---|
| C01 | ログイン（初回のパスワード変更を含む） | 全員 | `/accounts/login/` | `accounts/views.py`・`static/js/login.js` |
| E01 | 打刻ホーム（出勤・休憩開始・休憩終了・退勤） | 全員 | `/employee/` | `attendance/views.py`・`attendance/services.py` |
| E02 | 自分の勤怠（月次・グラフ） | 全員 | `/employee/monthly/` | `attendance/views.py`・`attendance/reporting.py` |
| E03 | 日別詳細と修正申請 | 全員 | `/employee/daily/<年>/<月>/<日>/` | `corrections/views.py`・`corrections/services.py` |
| C02 | アカウントと使い方（社員画面） | 全員 | `/accounts/overview/`・`/accounts/guide/` | `accounts/views.py` |
| C02 | アカウントと使い方（管理者画面） | 管理者 | `/management/account/`・`/management/account/guide/` | `management/account_views.py` |
| C03 | 通知パネルと一覧 | 全員 | `/notifications/` | `notifications/`・`static/js/notifications.js` |
| A01 | 勤怠一覧（未完了件数・グラフ） | 管理者 | `/management/attendance/` | `management/views.py`・`management/templatetags/a01_dashboard.py` |
| A02 | 申請一覧と承認・差戻し | 管理者 | `/management/corrections/` | `management/views.py`・`management/services.py` |
| A03 | 社員管理（登録・異動・在籍日・停止・再発行） | 管理者 | `/management/employees/` | `management/views.py`・`management/employee_details.py` |
| A04 | 月次詳細・照合・確定・解除・代理申請 | 管理者 | `/management/employees/<id>/months/<年>/<月>/` | `management/views.py`・`management/proxy_corrections.py` |
| A04 | CSV 出力（出力 ID の発行・取得） | 管理者 | `/management/exports/` | `management/bulk_exports.py`・`management/export_batches.py` |
| A05 | 操作履歴 | 管理者 | `/management/audit/` | `management/views.py`・`management/templatetags/a05_audit.py` |
| A06 | 業務管理者の権限管理 | 管理者 | `/management/roles/` | `management/role_views.py`・`management/role_management.py` |
| A07 | 部署登録 | 管理者 | `/management/departments/new/` | `management/department_views.py`・`management/department_rules.py` |

C02 は社員画面と管理者画面で別の画面です。社員画面は打刻・自分の勤怠の使い方、管理者画面は管理業務の使い方を案内します。パスワードは同じアカウントのもので、変更後は操作した側の画面に移動します（社員画面は打刻ホーム、管理者画面は管理者のアカウント画面。社員画面のアカウント画面からの変更も打刻ホーム）。

幅 861px 以上（PC・横向きタブレット）では、左上の「メニューを閉じる」で左メニューを折りたたみ、本文を広く使えます。状態は Cookie `side_menu`（値は `collapsed`・`open` だけ、有効期限 1 年）に記録し、サーバーが最初の表示から反映します。860px 以下は、ヘッダーの「メニュー」で開く引き出し式です。

画面の見た目は `docs/screenshot/` にあります（例：[打刻ホーム](docs/screenshot/employeeHome.png)、[自分の勤怠](docs/screenshot/employee_Monthly.png)、[勤怠一覧](docs/screenshot/management_Attendance.png)、[申請詳細](docs/screenshot/management_Corrections_details.png)、[月次詳細と出力](docs/screenshot/management_Employees_Months.png)）。

初期版で **扱わない** もの：給与計算、有休・休暇申請、シフト、残業・割増の自動判定、GPS・IC カード、外部連携、多段階承認、メール・OS プッシュ通知（要件定義書 01章）。

---

## 2. 使用技術・動作環境

| 区分 | 内容 | 備考 |
|---|---|---|
| 言語 | Python 3.12（開発環境は 3.12.10） | Windows 版は 3.12.10 が最後のインストーラー。3.13 以降への移行は未決定 |
| フレームワーク | Django 5.2 LTS（`requirements.txt` で版を固定） | 延長サポートは 2028年4月まで |
| DB | SQLite（Python 同梱版） | **SQLite 専用**。他の DB を指定すると起動を拒否する（11章） |
| 認証の失敗制限 | django-axes | 5 回失敗で 10 分ロック（社員番号＋IP 単位） |
| 画面 | Django Templates・HTML・CSS・JavaScript（ビルド工程なし） | `static/css/app.css` 1 ファイル、`static/js/*.js` |
| グラフ | Chart.js（`static/vendor/chartjs/` に同梱） | 静的ファイルとして配信 |
| フォント・アイコン | Google Fonts（Noto Sans JP）、Font Awesome Free 7.3.1（jsDelivr の CDN、SRI 付き） | 読み込めない場合も文字で操作できる |
| 対応ブラウザー | Chrome・Edge・Firefox・Safari の最新版 | 実機の Safari と読み上げソフトでの確認は未実施 |

依存ライブラリは `requirements.txt` の 9 個だけです（間接依存を含めて版を固定）。Node.js などのビルドツールは使いません。

---

## 3. 開発環境の構築と起動

Windows（PowerShell）での手順です。macOS・Linux では `.venv\Scripts\` を `.venv/bin/` に読み替えてください。

```powershell
# 1. 取得
git clone <リポジトリのURL>
cd attendance_system_v1.5.7

# 2. 仮想環境と依存ライブラリ
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# 3. 環境変数ファイル（.env は Git 管理外）
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(64))"
#   → 表示された値を .env の DJANGO_SECRET_KEY= の右に貼り付ける
#   → 開発サーバー（http）で使うため DJANGO_DEBUG=True のままにする

# 4. DB の作成（プロジェクト直下に db.sqlite3 ができる）
python manage.py migrate

# 5. 部署・社員番号の保全台帳を作る（DB 作成直後に 1 回だけ。.local/ に作られる）
python manage.py numbering_ledger initialize

# 6. 起動
python manage.py runserver
#   → http://127.0.0.1:8000/ を開く
```

ログインするアカウントは、次の「4. 新しい環境の初期セットアップ」で作ります。

> `DJANGO_DEBUG` を `True` にしないと Cookie が HTTPS 専用になり、`http://127.0.0.1:8000/` ではログインできません。

---

## 4. 新しい環境の初期セットアップ

要件定義書 12章の手順です。`management/test_initial_setup.py` が同じ手順を自動で再現しています（手順を変えたらテストも直してください）。

1. **初期設定用アカウントを作る**（業務管理者権限つき。パスワードは推測されにくい値にする）

   ```powershell
   python manage.py shell
   ```

   ```python
   from datetime import date
   from django.contrib.auth import get_user_model
   Employee = get_user_model()
   Employee.objects.create_user(
       employee_number="setup01",
       password="ここに安全なパスワード",
       last_name="初期設定用", first_name="管理者",
       is_business_admin=True,
       hire_date=date(2026, 4, 1),   # 雇用情報（EmploymentInfo）も自動で作られる
   )
   exit()
   ```

2. `setup01` でログインし、管理者画面の **A07 部署登録** で最初の部署を登録する。
3. **A03 社員管理** で実際の管理者 2 人を社員登録し、完了画面の初期パスワードを本人に渡す。**A06** で 2 人に業務管理者権限を付与する。
4. 2 人がそれぞれ管理画面にログインできたことを確認してから、そのどちらかが **A06** で `setup01` の権限を取り消し、**A03** で `setup01` を利用停止にする（有効な業務管理者が 2 人以上残るため、人数条件を満たす）。
5. 確認：有効な業務管理者が 2 人以上いること、入社日未登録の社員が 0 件であること。

   ```powershell
   python scripts/check_employee_consistency.py
   ```

技術管理用の `createsuperuser`（Django admin 用）は業務画面の権限とは別物です。業務の操作には使いません。

---

## 5. 環境変数

開発では `.env`（`.env.example` をコピー）、本番ではサーバーの環境変数に設定します。**実際の秘密鍵やパスワードを `.env.example` や README に書かないでください。**

| 変数 | 必須 | 使う設定 | 説明 |
|---|---|---|---|
| `DJANGO_SECRET_KEY` | 必須 | 全部 | 秘密鍵。本番は 50 文字以上で `django-insecure-` で始まらないこと |
| `DJANGO_SECRET_KEY_FALLBACKS` | 任意 | 全部 | 鍵の交換中だけ古い鍵を入れる（カンマ区切り） |
| `DJANGO_DEBUG` | 開発のみ | 開発 | `True` で開発モード。本番設定では無視され常に False |
| `NUMBERING_LEDGER_PATH` | 任意 | 全部 | 番号保全台帳のパス。既定は `.local/numbering-ledger.json` |
| `DJANGO_DB_ENGINE` | 設定しない | 全部 | `sqlite` 以外が入っていると起動を拒否する |
| `DJANGO_SETTINGS_MODULE` | 本番は必須 | 本番 | `config.settings_production` |
| `DJANGO_ALLOWED_HOSTS` | 本番は必須 | 本番 | 公開ホスト名（カンマ区切り。`*` は不可） |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | 本番 | 本番 | 例：`https://attendance.example.co.jp` |
| `DJANGO_SQLITE_PATH` | 任意 | 本番 | DB ファイルの絶対パス（ネットワーク共有・公開ディレクトリは不可） |
| `DJANGO_HSTS_SECONDS` | 任意 | 本番 | 既定 3600。運用確認後に延長する |
| `DJANGO_HSTS_INCLUDE_SUBDOMAINS`・`DJANGO_HSTS_PRELOAD` | 任意 | 本番 | 既定は無効（U10）。全サブドメインが HTTPS のときだけ `true` |
| `DJANGO_TRUST_PROXY_SSL_HEADER` | 任意 | 本番 | 信頼できるリバースプロキシの背後に置く場合だけ `true` |
| `DJANGO_APP_LOG_LEVEL` | 任意 | 本番 | 既定 `WARNING` |

設定ファイルは 3 つです。

- `config/settings.py`：共通・開発用（`python manage.py runserver` などで使う）
- `config/settings_production.py`：公開用。共通設定を読み込み、HTTPS・HSTS・CSP・ログなどを上書きする。必要な環境変数がないと起動を拒否する
- `config/settings_test.py`：テスト用。`python manage.py test` で自動的に使われる。DB と台帳を一時フォルダに作るため、開発用 DB には触れない

> `config/wsgi.py`・`config/asgi.py` は、環境変数がない場合は開発用の `config.settings` を読み込みます。本番の Web サーバーでは必ず `DJANGO_SETTINGS_MODULE=config.settings_production` を設定してください。

---

## 6. ディレクトリ構成

```text
attendance_system_v1.5.7/
├── manage.py                 Django の管理コマンド（test のときだけ settings_test を使う）
├── requirements.txt          依存ライブラリ（版を固定）
├── .env.example              環境変数の例（コピーして .env にする）
├── config/                   プロジェクト設定
│   ├── settings.py               共通・開発用の設定
│   ├── settings_production.py    公開用の設定（HTTPS・CSP・ログ）
│   ├── settings_test.py          テスト用の設定
│   ├── security.py               CSP ヘッダーのミドルウェア（本番のみ）
│   ├── db_errors.py              DB 保存失敗時の共通案内とログ
│   └── urls.py                   URL の入口
├── accounts/                 社員アカウント・ログイン・パスワード（Employee モデル）
├── attendance/               打刻・勤務・休憩・月次確定のモデル、本人の勤怠画面
├── corrections/              修正申請（本人の申請・取り下げ）
├── management/               管理者画面（A01〜A07）・CSV 出力・部署と社員番号の採番
│   └── management/commands/      numbering_ledger・reissue_admin_password・migrate_legacy_numbering
├── notifications/            アプリ内通知（N01〜N04）
│   └── management/commands/      notify_incomplete（毎日 09:00）・cleanup_notifications
├── auditlog/                 操作履歴（AuditLog モデル）
├── templates/                画面のテンプレート
│   ├── base.html                 全画面共通の枠（ヘッダー・メニュー・通知パネル）
│   ├── components/               部品（メニュー、打刻ボタン、差分表、グラフなど）
│   ├── accounts/ employee/ corrections/ management/ notifications/   画面ごと
│   └── 403.html                  権限エラー画面（Django が自動で使う）
├── static/
│   ├── css/app.css               全画面共通のスタイル（冒頭に構成と修正時の注意あり）
│   ├── js/                       app.js（共通）・navigate.js（画面の移動）・login.js・notifications.js・employee-number.js・issued-credentials.js
│   ├── img/                      イラスト・ファビコン
│   └── vendor/chartjs/           Chart.js 本体とライセンス
├── scripts/                  運用・確認用スクリプト（Django の外から実行する）
│   ├── backup_sqlite.py          DB と番号保全台帳のバックアップ・復元確認
│   ├── check_employee_consistency.py   雇用情報の照合（読み取り専用）
│   ├── check_v143.py             旧版（v1.4.3）からの移行時の点検（読み取り専用）
│   └── browser_check.py          実ブラウザーでの画面検証（Playwright・axe-core）
└── docs/screenshot/          画面のスクリーンショット（README から参照）
```

Git 管理外（`.gitignore`）：`.venv/`、`.env`、`db.sqlite3`、`.local/`（番号保全台帳・ローカルのバックアップ）、`staticfiles/`、カバレッジ・ブラウザー検証の出力。

各アプリのテストは、そのアプリの `tests.py` と `test_*.py` にあります。

---

## 7. システム構成と処理の流れ

### 7.1 全体構成

```mermaid
flowchart LR
    B[ブラウザー] -- HTTPS --> W[Web サーバー / リバースプロキシ]
    W --> D[Django アプリ]
    D --> S[(SQLite<br>db.sqlite3)]
    D --> L[[番号保全台帳<br>.local/numbering-ledger.json]]
    T[タスクスケジューラー<br>毎日 09:00] --> C[notify_incomplete<br>cleanup_notifications]
    C --> S
    BK[backup_sqlite.py] --> S
    BK --> L
    B -. フォント・アイコン .-> CDN[Google Fonts / jsDelivr]
```

### 7.2 アプリの役割と依存関係

| アプリ | 役割 | 主に使う相手 |
|---|---|---|
| `accounts` | 社員モデル（`Employee`。ログイン ID は社員番号）、ログイン・ログアウト・パスワード変更、初回変更の強制（ミドルウェア）、停止時のセッション削除（signals） | `management`（雇用情報）、`auditlog` |
| `attendance` | 勤務（`WorkSession`）・原打刻（`ClockEvent`）・休憩・未完了の発生 ID・月次確定（`MonthlyClosing`）のモデル。打刻処理（`services.py`）、勤務時間の計算と月次表（`reporting.py`）、整合性の検証（`validation.py`） | `corrections`、`notifications`、`auditlog` |
| `corrections` | 修正申請（`CorrectionRequest`）の作成・検証・取り下げ | `attendance`、`notifications`、`auditlog` |
| `management` | 管理者画面、承認・差戻し・月次確定（`services.py`）、CSV（`export_batches.py`・`csv_format.py`）、部署と採番（`numbering.py`・`numbering_ledger.py`）、雇用情報（`EmploymentInfo`） | ほぼ全アプリ |
| `notifications` | 通知モデル、通知の作成（`services.py`）、パネルと一覧 | `accounts` |
| `auditlog` | 操作履歴（`AuditLog`）。業務画面からは変更・削除できない | なし |

業務ルールは **views ではなく services** に置いています（例：`attendance/services.py` の `record_clock_action`、`management/services.py` の承認・確定処理）。画面を作り直すときも services を通せば業務ルールが守られます。

### 7.3 主要な処理の流れ

**打刻**（`POST /employee/clock/` → `attendance.views.clock_action` → `attendance.services.record_clock_action`）

```mermaid
sequenceDiagram
    participant U as 社員
    participant V as clock_action
    participant S as record_clock_action
    participant DB as SQLite
    U->>V: 出勤ボタン（操作 ID・画面表示時の勤務 ID と版）
    V->>S: 打刻を依頼
    S->>DB: IMMEDIATE トランザクション開始（書き込みを直列化）
    S->>DB: 社員の状態・同じ操作 ID・確定状態・審査中申請・在籍期間・重複を確認
    S->>DB: 勤務・原打刻・未完了の発生・操作履歴をまとめて保存
    V-->>U: ログアウトしてログイン画面へ（種別と時刻を 1 回だけ表示）
```

**修正申請 → 承認**：E03 で入力 → 確認画面（署名付きの確認チケットで改ざんを防止）→ `CorrectionRequest` を「審査中」で保存し N01 通知 → A02 で別の管理者が承認（`management.services.review_correction`）→ 版・権限・確定状態を再確認して有効値を一括更新し N02 通知。

**月次確定 → CSV**：翌月 1 日 00:00 以降、A04 で照合を確認して確定（`management.services.finalize_month`。画面表示時の版と一致しない場合は確定しない。解除は `reopen_month`）→ 確定版（スナップショット）を保存 → A04 の CSV 出力で出力 ID を発行（`management/export_batches.py`）→ 日次・月次 CSV を同じ出力 ID で取得。解除・再確定で古い出力 ID は失効します。

### 7.4 画面の移動（`static/js/navigate.js`）

画面を移動するときに白い画面が見えないように、ログイン後の画面どうしの **リンク・検索（GET）・戻る／進む** は、文書を読み直さずに本文とメニューだけを差し替えます。次の画面の準備ができるまで前の画面を表示し続け、取得に 0.2 秒以上かかる場合は上端に進行中の線を出します。

- **対象外（これまで通り文書を読み直す）**：打刻・申請・承認などの送信（POST）、ログイン、ログアウト、ログイン画面、初回パスワード変更。
- **通常の移動に自動で切り替える場合**：取得できない、HTML 以外・エラーの応答、ログイン画面へ移された（セッション切れ）、利用者が変わった。
- **サーバー側は変わりません**：権限の確認は毎回行い、応答は `no-store` のままです。JavaScript が無効でも通常のリンクとして動きます。
- **差し替える範囲**：`main`、左メニュー、ヘッダーの画面名・利用者名・切替リンク・ログアウト、通知の未読件数、タイトル。`templates/base.html` で画面ごとに変わる部分を増やした場合は、`navigate.js` の `swap()` にも追加します。
- 移動後は、読み直した場合と同じくフォーカスを画面の先頭に戻し、画面名を読み上げソフトに伝えます。

### 7.5 CSRF トークンが古くなった画面（`static/js/app.js`）

ログインすると、Django は CSRF の値を作り直します。Cookie は **同じブラウザーの全タブ・全ウィンドウで共有** されるため、別のタブでログインし直すと、開いたままの画面のトークンが合わなくなり、そのまま送信すると 403 になります。同じブラウザーで同時にログインできるのは 1 人だけです（管理者と社員を同時に確認する場合は、シークレット（InPrivate）ウィンドウや別のブラウザーを使います）。

| 画面の操作 | 古い画面での動き |
|---|---|
| ログアウト・ログイン（`data-session-form` を付けたフォーム） | 送信の直前に Cookie の現在の値に合わせるため、1 回で成功する。ログアウトは、そのブラウザーで現在ログインしている利用者がログアウトする |
| 打刻・申請・承認・通知の既読などの送信 | **送信せず**、「最新の画面を開く」案内を表示する。タブに戻った時点でも表示する |
| JavaScript が使えない場合など | `templates/403_csrf.html` の日本語の案内（送信した操作は実行されない） |

- `data-session-form` は **ログアウトとログイン以外に付けないでください**。打刻などの値を自動で合わせると、別の利用者に切り替わった後で、その利用者の操作として記録されるおそれがあります（`accounts/test_csrf_stale_page.py` が確認します）。
- `app.js` が Cookie を読むため、`CSRF_COOKIE_HTTPONLY` は既定（False）のままにします。CSRF の検査そのものは緩めていません。

### 7.6 設計方針

- **SQLite で書き込みを直列化**：`transaction_mode=IMMEDIATE`、ロック待ち 20 秒（`config/settings.py`）。`select_for_update` は SQLite では効かないため、トランザクションの開始時に書き込みロックを取ります。
- **部分保存をしない**：保存に失敗した場合は成功と表示せず、「保存結果を確認できませんでした」と案内します（`config/db_errors.py`）。
- **再送の安全性**：打刻・社員登録・部署登録は操作 ID（UUID）で再送を識別し、同じ内容なら元の結果を返します。
- **原記録を変えない**：原打刻（`ClockEvent`）は追加のみ。修正は有効値と履歴に残します。
- **権限はサーバー側で毎回確認**：画面の表示・更新・CSV 取得のたびに、現在の利用状態と管理権限を確認します。

---

## 8. データベース

SQLite の 1 ファイル（既定 `db.sqlite3`）です。主キーはすべて自動採番の整数（`BigAutoField`）です。外部キーは原則 `PROTECT`（参照されているデータは削除できません）で、社員は物理削除しない運用です。

### 8.1 テーブル一覧

| モデル（テーブル） | 役割 | 主な制約 |
|---|---|---|
| `Employee`（accounts_employee） | 社員アカウント。社員番号・氏名・利用状態・管理権限・パスワードハッシュ・変更必須フラグと期限 | 社員番号 UNIQUE |
| `EmploymentInfo`（management_employmentinfo） | 雇用情報（部署・入社日・退社日）の **正本**。`Employee` 側の同名列は照合用の写し | 退社日 ≥ 入社日 |
| `Department`（management_department） | 部署マスター（名前・採番用コード 1〜9・有効状態） | コード 1〜9、名前・コード UNIQUE |
| `DepartmentRegistration` | 部署登録の操作 ID と結果（再送判定・復元用） | 操作 ID・コード UNIQUE |
| `EmployeeNumberHistory` | 発行済み社員番号の履歴（番号は再利用しない） | |
| `EmployeeNumberOperation` | 社員登録・異動の再送に対する確定結果 | 操作 ID UNIQUE |
| `WorkSession`（attendance_worksession） | 1 勤務日 1 件の勤務。有効な出退勤・状態・版（`version`）・移動先 | 社員×勤務日 UNIQUE、進行中の勤務は社員ごとに 1 件 |
| `ClockEvent` | 原打刻（変更しない）。操作 ID・申請時の画面情報 | 操作 ID UNIQUE |
| `BreakInterval` | 休憩（複数可） | 終了 > 開始、未終了の休憩は勤務ごとに 1 件 |
| `IncompleteOccurrence` | 未完了（退勤・休憩終了の未記録）の発生 ID と通知済みの宛先 | 発生 ID UNIQUE |
| `MonthlyClosing` | 社員・月ごとの確定状態、照合・確定者、確定版のスナップショット | 社員×対象月 UNIQUE |
| `CorrectionRequest`（corrections_correctionrequest） | 修正申請（通常・代理）、修正案（JSON）、理由、状態、処理者 | 審査中は勤務・勤務日ごとに 1 件 |
| `ExportBatch` | CSV の出力 ID・対象月・対象社員と確定版・失効理由 | 出力 ID UNIQUE |
| `AuditLog`（auditlog_auditlog） | 操作履歴（実行者・対象・操作・変更前後・理由・日時） | 検索用インデックスあり |
| `Notification`（notifications_notification） | 通知（受信者・種別・業務イベント ID・既読日時） | 受信者×イベント UNIQUE |

django-axes（ログイン失敗の記録）と Django 標準（セッションなど）のテーブルもあります。

### 8.2 ER 図（主要部分）

```mermaid
erDiagram
    Employee ||--|| EmploymentInfo : "雇用情報"
    Department ||--o{ EmploymentInfo : "所属"
    Department ||--o{ DepartmentRegistration : "登録履歴"
    Department ||--o{ EmployeeNumberHistory : "発行番号"
    Employee ||--o{ EmployeeNumberHistory : ""
    Employee ||--o{ WorkSession : "勤務"
    WorkSession ||--o{ ClockEvent : "原打刻"
    WorkSession ||--o{ BreakInterval : "休憩"
    WorkSession ||--o{ IncompleteOccurrence : "未完了"
    WorkSession |o--o| WorkSession : "移動先"
    Employee ||--o{ MonthlyClosing : "月次確定"
    Employee ||--o{ CorrectionRequest : "対象社員・申請者・処理者"
    WorkSession |o--o{ CorrectionRequest : "元勤務"
    Employee ||--o{ ExportBatch : "発行者"
    Employee ||--o{ AuditLog : "実行者・対象"
    Employee ||--o{ Notification : "受信者"
```

### 8.3 データを扱うときの注意

- **DB を直接書き換えない**。業務の訂正は画面（申請・承認・確定解除）で行い、操作履歴を残します。
- **社員・部署は物理削除しない**。利用停止・無効化を使います。
- **社員番号と部署コードは再利用しない**。採番の記録は DB と番号保全台帳（`.local/numbering-ledger.json`）の両方にあり、両者が一致しないと部署登録・新規採番が止まります（20章）。
- 確定済み月のデータは確定版（スナップショット）を正とします。直接上書きせず、解除 → 訂正 → 再照合 → 再確定の順に行います。
- 勤怠・申請・確定・操作履歴は 5 年以上保持する前提です。自動削除するのは作成から 90 日を超えた通知だけです。

---

## 9. 重要な業務ルール（変更時の注意）

修正するときは、要件定義書の該当章と既存テストを必ず確認してください。

| ルール | 実装の場所 | 要件定義書 |
|---|---|---|
| 打刻は 4 種類とも保存後に自動ログアウト。時刻はサーバーの受信時刻（UTC 保存・日本時間表示） | `attendance/services.py`・`attendance/views.py` | 04・06章 |
| 勤務日は出勤日の日本日付。同じ社員の勤務は時間が重ならない（端点の一致は可） | `attendance/validation.py` | 06章 |
| 実働 =（退勤 − 出勤 − 休憩合計）。秒で保持し、表示時だけ分未満を切り捨て | `attendance/reporting.py` | 06章 |
| 審査中の申請は関係する勤務日ごとに 1 件。審査中はその日の打刻を止める | `corrections/services.py`・DB 制約 | 07章 |
| 申請の承認・差戻しは、対象社員本人と申請者以外の有効な管理者だけ | `management/services.py` | 03・07章 |
| 月次確定は翌月 1 日以降、未完了 0 件・審査中 0 件・照合チェックあり・版が一致する場合だけ。本人分は別の管理者が確定 | `management/services.py`・`management/reconciliation.py` | 07章 |
| 有効な業務管理者が 2 人未満になる権限取消・停止は拒否 | `management/role_management.py` | 03章 |
| CSV は UTF-8 BOM・CRLF。先頭が `= + - @`（全角を含む）などの文字列には `TXT_` を付ける | `management/export_batches.py`・`management/csv_format.py` | 08章 |
| 初期パスワードは 16 文字・72 時間有効。平文は発行直後の完了画面だけで表示 | `management/initial_passwords.py` | 15章 |
| 本人が設定するパスワードは 8〜16 文字 | `accounts/validators.py` | 11・15章 |
| 社員番号は「部署コード 1 桁 + 連番 4 桁」。発行済み番号は再利用しない | `management/numbering.py`・`management/department_rules.py` | 20章 |

---

## 10. 開発の進め方

### 10.1 コーディング規約

- Python は PEP 8 に従います。名前は英語、コメントと docstring は日本語で「なぜそうするのか」を書きます。
- 業務ルールは `services.py`（または `validation.py` など専用モジュール）に置き、views は入力の受け取りと画面表示に専念させます。
- 更新処理は `transaction.atomic()` の中で、対象の状態と実行者の権限を **再確認** してから保存します。
- 画面の文言・エラーメッセージは日本語で、次に取れる操作を示します。
- 画面の本文を扱う JavaScript は `DOMContentLoaded` ではなく `window.appPage.onLoad((signal) => { ... })` に登録します（7.4。差し替えた画面でも実行されます）。タイマーや `window` へのイベントは、`signal` の中止で後片付けします。そのスクリプトは `{% block extra_js %}` で読み込みます（本文内に書くと `app.js` より先に実行されます）。テンプレートに実行する JavaScript を直接書きません。
- テンプレートでは `|safe` を使いません（自動エスケープに任せる）。JavaScript では `innerHTML` に外部の値を入れず `textContent` を使います。
- CSS は `static/css/app.css` の冒頭にある「修正するときの注意」に従います（`!important` は使わない、色は `:root` の変数を使う）。
- 画面幅向け（`@media`）の指定は、同じセレクターの無条件の指定より **後** に書きます。前に書くと打ち消され、スマートフォンで画面が崩れます。
- 画面を変えたら、幅 320・375・768・1024・1280px（メニューを閉じた状態も）で、文字の重なり、語の途中の改行、横方向のはみ出しがないことを確認します。本文の文字は 16px 以上を保ちます。見出し・項目名・ボタンは文節で改行し（`word-break: auto-phrase`。未対応のブラウザーでは通常の改行）、氏名や「数値＋単位」は改行させません。
- 新しい画面には `@never_cache` と、管理画面なら `@business_admin_required` を付けます（付け忘れはテストが検出します）。

### 10.2 機能を追加・修正する手順

1. 要件定義書の該当章を確認する。仕様が決まっていない点は推測で決めず、管理者に確認する。
2. モデルを変える場合はマイグレーションを作る（次節）。
3. 業務ルールを services に実装し、views・テンプレート・URL を追加する。
4. テストを追加する（正常系に加え、権限外・境界値・競合も）。
5. `python manage.py test`、`python manage.py check`、`python manage.py makemigrations --check --dry-run` がすべて通ることを確認する。

例：管理画面に新しい一覧画面を追加する場合は、`management/urls.py` に URL を追加し、view に `@never_cache` と `@business_admin_required` を付け、`templates/management/` にテンプレートを置き、左メニューの定義（`attendance/templatetags/navigation.py` の `MANAGEMENT_MENU`）に、表示名・URL 名・現在地として扱う URL 名を追加します。`management/test_access_control.py` が新しい URL も自動で権限チェックします。

### 10.3 マイグレーション

```powershell
python manage.py makemigrations          # モデル変更からマイグレーションを作る
python manage.py migrate                 # 適用する
python manage.py makemigrations --check --dry-run   # 作り忘れがないか確認
python manage.py showmigrations          # 適用状況の確認
```

本番 DB に適用する前に、必ずバックアップを取り（12.4）、コピーした DB で `migrate` を試してください。既存のマイグレーションファイルは編集・削除しないでください。

### 10.4 デバッグ

- 開発サーバーは `DJANGO_DEBUG=True` でエラーの詳細を表示します。
- 保存の失敗は `attendance.db` ロガーに記録されます（`config/db_errors.py`）。
- DB の中身は `python manage.py shell` で確認できます。開発用 DB を壊したくない場合は、バックアップスクリプトで作ったコピーを使います。

### 10.5 Git の運用

- 作業はブランチを切って行い、`master` へはレビュー後に取り込みます。
- `.env`・`db.sqlite3`・`.local/`（台帳・バックアップ）はコミットしません（`.gitignore` 済み）。
- コミットの前に、テストがすべて通ることを確認します。

---

## 11. テスト

### 11.1 実行方法

```powershell
python manage.py test                              # 全テスト（約 2 分）
python manage.py test attendance                   # アプリ単位
python manage.py test management.test_access_control   # ファイル単位
python manage.py test attendance.tests.F11ChartTests   # クラス単位
```

`manage.py test` は自動で `config/settings_test.py` を使い、一時フォルダにテスト用の SQLite（ファイル）と台帳を作ります。**開発用・本番用の DB には触れません。** パスワードのハッシュはテストを速くするため MD5 にしています（本番は Django 標準の PBKDF2）。

### 11.2 テストの構成

| 場所 | 主な内容 |
|---|---|
| `accounts/tests.py`・`accounts/test_*.py` | ログイン、初回変更、ロック、Cache-Control、HTML の ID 重複・参照切れ、ログイン情報の保存、古い画面の CSRF |
| `attendance/tests.py`・`attendance/test_*.py` | 打刻・時間計算・月の範囲・グラフ・CSV 文字列 |
| `corrections/tests.py`・`corrections/test_*.py` | 修正申請・確認・取り下げ |
| `management/test_*.py` | 管理画面の全 URL の権限、承認・確定・CSV、採番と台帳、SQLite の同時実行、受入条件（T01〜T19）、クエリ数、バックアップスクリプト |
| `notifications/tests.py` | 通知の宛先・既読・重複防止・定期処理 |
| `config/test_static_assets.py` | 静的ファイルの参照、CSS の取り決め（画面幅向けの指定が打ち消されないことを含む）、画面ごとのスクリプトの読み込み順 |

テストデータは各テストの `setUpTestData`／`setUp` で作り、本番データには依存しません。テスト同士は独立していて、実行順序に依存しません。

### 11.3 テストを追加するとき

- 確認したい業務ルールの近くのテストファイルに追加します。テスト名とテストの docstring には「何を確認するか」を日本語で書きます。
- 不具合を直したら、再発を防ぐテストを追加します。
- テストを通すために期待値を変えたり、テストを無効にしたりしないでください。

### 11.4 カバレッジ（任意）

coverage はプロジェクトの依存に含めていません。別の仮想環境に入れて使います。

```powershell
py -3.12 -m venv $env:USERPROFILE\attendance-tools
& $env:USERPROFILE\attendance-tools\Scripts\python -m pip install coverage
$env:PYTHONPATH = "$PWD\.venv\Lib\site-packages"
& $env:USERPROFILE\attendance-tools\Scripts\python -m coverage run --branch --source=accounts,attendance,auditlog,config,corrections,management,notifications --omit="*/migrations/*,*/test*.py,*/tests.py" manage.py test
& $env:USERPROFILE\attendance-tools\Scripts\python -m coverage report
```

### 11.5 ブラウザーでの画面検証

`scripts/browser_check.py` の冒頭に、準備と実行の手順があります（Playwright・axe-core を別の仮想環境に入れる）。画面幅 320・375・768・1280px での横スクロールの有無、axe-core による WCAG 2.2 A・AA の自動検査、キーボード操作、読み上げ名、ログイン情報の保存を確認します。**必ず開発サーバー（DB のコピー）に対して実行し、本番環境には実行しないでください。**

自動検査では確認できないもの（実機の Safari、NVDA・VoiceOver での読み上げ、ブラウザーのパスワード保存の確認画面）は手動で確認します。

---

## 12. 運用・保守

### 12.1 起動と停止

- 開発：`python manage.py runserver` で起動し、Ctrl+C で停止します。
- 公開（デモ）：`DJANGO_SETTINGS_MODULE=config.settings_production` を設定し、WSGI サーバーで `config.wsgi:application` を起動します。HTTPS は前段のリバースプロキシで終端します。**本番で使う Web サーバー（プロセス数を含む）は未決定です（要確認）。**

### 12.2 デプロイ（公開用の更新）手順

```powershell
# 1. 更新前にバックアップ（12.4）
python scripts/backup_sqlite.py backup
# 2. コードを更新し、依存ライブラリを入れる
git pull
python -m pip install -r requirements.txt
# 3. 設定の確認（本番設定・本番の環境変数で実行）
python manage.py check --deploy
# 4. DB の更新と静的ファイルの収集
python manage.py migrate
python manage.py collectstatic --noinput     # staticfiles/ に集める（Web サーバーから配信する）
# 5. アプリを再起動し、ログイン・打刻・管理画面を確認する
```

`check --deploy` で出る HSTS の includeSubDomains・preload の警告 2 件は、U10 の決定（既定は無効）どおりです。

**ロールバック**：問題があれば、アプリを止め、`git checkout <前の版>` でコードを戻し、更新前のバックアップから DB を復元します（12.5）。マイグレーションを戻す場合は `python manage.py migrate <アプリ名> <番号>` を使います。

### 12.3 定期処理（毎日 09:00・日本時間）

Windows ではタスクスケジューラー、Linux では cron に登録します。終了コードが 0 以外なら失敗として通知されるようにしてください。

```powershell
python manage.py notify_incomplete        # 前日以前の未完了記録を本人と管理者へ通知（再実行しても重複しない）
python manage.py cleanup_notifications    # 作成から 90 日を超えた通知だけ削除（--dry-run で件数確認）
python scripts/backup_sqlite.py backup     # バックアップ（時刻は運用で決める）
```

### 12.4 バックアップ

```powershell
python scripts/backup_sqlite.py backup        # SQLite Online Backup API で稼働中でも整合したコピーを作る
python scripts/backup_sqlite.py restore-test  # 最新のバックアップを一時領域へ復元して整合性を確認
```

- 保存先は `%USERPROFILE%\attendance_private_backups\`（`attendance_<日時>_<ID>.sqlite3` と、同じ名前の台帳ファイル）。
- 終了コード：0 成功、3 は DB の保存には成功したが台帳を保全できなかった（要対応）、それ以外は失敗。
- バックアップには個人情報・勤怠情報が含まれます。アクセスを制限し、暗号化できる場所に保管してください。

### 12.5 リストア（復元）

1. Web アプリと定期処理（タスクスケジューラー）を止め、書き込みを止める。
2. 現在の `db.sqlite3` を別名で退避する（消さない）。
3. 復元するバックアップファイルを `db.sqlite3`（または `DJANGO_SQLITE_PATH`）の位置にコピーする。
4. **番号保全台帳は初期化しない**（`initialize` は実行しない）。台帳と DB を照合する：

   ```powershell
   python manage.py numbering_ledger verify
   # バックアップ後に登録した部署が DB にない場合（照合で不一致）：
   python manage.py numbering_ledger restore --actor-number <有効な業務管理者の社員番号>
   # 保留中の操作を照合して再開する場合：
   python manage.py numbering_ledger reconcile --actor-number <社員番号> --reason "<再開理由>"
   ```

5. `python manage.py migrate`（未適用があれば）、`python scripts/check_employee_consistency.py` を実行し、勤怠・確定版・操作履歴・通知を画面で確認してから再開する。

照合できない間は、部署登録と新規採番が自動で止まります（20章）。

#### DB ファイルを入れ替える場合（別の環境の DB・ダミーデータを持ち込む）

**`db.sqlite3` と `.local/numbering-ledger.json` は 2 つで 1 組です。** DB ファイルだけをコピーすると、部署登録・社員登録・異動の採番が止まります（社員番号の候補が表示されず、「部署・番号の保全記録とDBが一致しません」と表示されます）。

1. Web アプリを止める。
2. いまの DB と台帳を、**組にして**別名で退避する（消さない）。
3. 持ち込む DB と、**同じ環境で同時に作られた台帳** の 2 つをコピーする。`python scripts/backup_sqlite.py backup` は、この 2 つを同じ名前で保存します。
4. `python manage.py numbering_ledger verify` が「verify 完了」になることを確認する。
5. 持ち込み元と `DJANGO_SECRET_KEY` が違う場合は「保全記録の署名が一致しません」になります。元の鍵を `DJANGO_SECRET_KEY_FALLBACKS` に一時的に入れて `python manage.py numbering_ledger resign` を実行し、鍵を外します。

照合に失敗した場合、`verify` は食い違う項目の件数と ID、考えられる原因を表示します。組の台帳が手元にあるのに `initialize` で作り直したり、`restore` で合わせたりしないでください（別のデータの台帳には `restore` は使えません）。

ダミーデータを作るスクリプトを別のフォルダーで実行した場合も同じです。そのフォルダーの `db.sqlite3` と `.local/numbering-ledger.json` の両方を持ってきます。

### 12.6 ユーザーと権限の管理

| 作業 | 方法 |
|---|---|
| 社員の登録・異動・在籍日の変更・停止・再有効化 | A03（業務管理者） |
| 一般社員の初期パスワード再発行 | A03（停止中の社員には再発行しない） |
| 業務管理者の初期パスワード再発行 | 運用担当が、別の業務管理者の承認と理由を記録して `python manage.py reissue_admin_password --employee-number <番号> --approver-number <承認者の番号> --reason "<理由>"`（平文は 1 回だけ表示。ファイルに保存しない） |
| 業務管理者の権限の付与・取消 | A06（有効な管理者は常に 2 人以上） |
| ログインのロック解除 | 10 分待つ。急ぐ場合は `python manage.py axes_reset_username <社員番号>` |

### 12.7 ログ

- 公開用設定では、日時・レベル・ロガー名つきで標準エラー出力に出します（`config/settings_production.py`）。保存・ローテーション・保持期間（目安 90 日）は Web サーバー・サービス管理側で設定します。
- 業務上の操作履歴（認証失敗、権限変更、部署登録、申請処理、確定・解除、CSV 出力）は DB の `AuditLog` に残り、A05 で確認できます。
- パスワード・セッション ID・認証用の秘密情報はログに出しません。

### 12.8 監視（未導入・要検討）

監視の仕組みは導入していません。要件定義書 11章の監視対象（稼働、応答遅延、5xx、DB 容量、競合・タイムアウト、バックアップ失敗、定期処理）は、少なくともログと定期処理の終了コードを日次で確認してください。

### 12.9 依存ライブラリと Django の更新

```powershell
python -m pip list --outdated
python -m pip install "Django==5.2.*" --upgrade      # 5.2 LTS の最新パッチへ
python manage.py test
python manage.py check --deploy                       # 本番設定で
python -m pip freeze | Set-Content -Encoding ascii requirements.txt   # 変更後の版を固定（不要なものが混ざっていないか git diff で確認）
```

脆弱性の確認は月 1 回程度、別の仮想環境の `pip-audit -r requirements.txt` で行います。Django のセキュリティリリースは https://www.djangoproject.com/weblog/ で告知されます。Chart.js（`static/vendor/chartjs/`）と Font Awesome（`templates/base.html` の版と SRI）は手動で更新します。

### 12.10 定期メンテナンスの目安

| 頻度 | 作業 |
|---|---|
| 毎日 | 定期処理とバックアップの成否確認、A01・A02 の未処理確認 |
| 毎月 | 月次確定と CSV 出力、`restore-test` の実行、依存ライブラリの脆弱性確認 |
| 随時 | 有効な業務管理者が 2 人以上いることの確認、退職者の利用停止 |

---

## 13. セキュリティ

| 項目 | 実装 |
|---|---|
| パスワード | Django のハッシュ（PBKDF2）で保存。平文は保存しない。本人設定は 8〜16 文字 |
| ログイン失敗 | django-axes で 5 回失敗すると 10 分ロック。案内は共通の日本語文で、社員番号やアカウントの有無を表示しない |
| セッション | 8 時間、ブラウザーを閉じると終了。打刻後・手動ログアウト（POST のみ）で無効化。利用停止時は既存セッションを削除 |
| 権限 | 全画面・全更新でサーバー側が利用状態と管理権限を確認（`management/access.py`）。管理画面の全 URL をテストで確認 |
| CSRF・XSS・SQL | Django 標準の CSRF 対策、テンプレートの自動エスケープ、ORM（生の SQL はバックアップスクリプトの固定文のみ） |
| キャッシュ | 認証・業務データの応答に `Cache-Control: no-store`。戻る操作で保護画面を再表示しない |
| HTTP ヘッダー（本番） | HTTPS リダイレクト、HSTS、Secure・HttpOnly・SameSite=Lax の Cookie、CSP、X-Frame-Options DENY、nosniff、Referrer-Policy |
| CSV | 数式として解釈される値に `TXT_` を付ける（CSV インジェクション対策） |
| 外部素材 | Font Awesome は版を固定し SRI を付与。Chart.js は同梱 |
| 秘密情報 | `.env`／環境変数で管理し、Git には含めない |

**脆弱性診断の方法**：`pip-audit -r requirements.txt`（依存の既知脆弱性）、`bandit -r accounts attendance auditlog config corrections management notifications scripts`（Python の静的解析）、`python manage.py check --deploy`（本番設定）、`scripts/browser_check.py`（画面）。いずれも別の仮想環境に入れて実行します。

**セキュリティインシデント時の対応**：

1. 影響範囲を確認し、必要なら公開を止める。
2. 秘密鍵が漏れた疑いがある場合は `DJANGO_SECRET_KEY` を新しい値に替える。古い値は `DJANGO_SECRET_KEY_FALLBACKS` に一時的に入れ、`python manage.py numbering_ledger resign` で台帳を署名し直す。
3. 該当アカウントを停止するか、パスワードを再発行する。
4. A05 の操作履歴とサーバーのログで経緯を確認し、記録を残す。

**既知の制約と残存リスク**：本番相当の受入試験・負荷試験は実施していません。監視の仕組みは導入していません。実機の Safari と読み上げソフトでの確認は未実施です。

---

## 14. トラブルシューティング

| 症状 | 原因 | 対処 |
|---|---|---|
| 起動時に `KeyError: 'DJANGO_SECRET_KEY'` | `.env` がない、または秘密鍵が未設定 | 3章の手順で `.env` を作る |
| 起動時に「このアプリは SQLite だけに対応しています」 | `DJANGO_DB_ENGINE` に別の DB が設定されている | その環境変数を削除する |
| 本番設定で起動時に `ImproperlyConfigured` | 必須の環境変数がない、値が不正 | メッセージに出た変数を 5章の表に従って設定する |
| 開発サーバーでログインしても画面が戻る | `DJANGO_DEBUG` が True でないため Cookie が HTTPS 専用 | `.env` で `DJANGO_DEBUG=True` |
| 「別のタブや画面でログインし直されたため…」の案内、または「画面が古くなっています」（403） | 同じブラウザーの別のタブ・ウィンドウでログインし直した（CSRF の値が変わった） | 案内の「最新の画面を開く」を押す。複数の利用者を同時に確認する場合は InPrivate ウィンドウや別のブラウザーを使う（7.5）。更新直後に古い表示が残る場合は Ctrl+F5 |
| 「保存結果を確認できませんでした」 | SQLite のロック待ち（20 秒）を超えた、または一意制約違反 | 画面を開き直して状態を確認し、必要ならやり直す。頻発する場合は長時間の処理（バックアップ・一括処理）と重なっていないか確認する |
| 「データベースの更新（マイグレーション）が適用されていない」 | コードを更新したが `migrate` していない | `python manage.py migrate` |
| ログイン画面に一時的に制限中と表示される | 5 回失敗してロック中 | 10 分待つか、`python manage.py axes_reset_username <社員番号>` |
| 部署登録・社員登録で「保全記録」に関するエラー、社員番号の候補が表示されない | 番号保全台帳がない・DB と一致しない（DB ファイルだけを入れ替えた場合など） | `python manage.py numbering_ledger verify` で原因を確認。DB を作った直後で台帳がまだない場合だけ `initialize`、DB の入れ替えは組の台帳もコピー（12.5）、バックアップからの復元は 12.5 の手順 |
| 「初期パスワードの有効期限が切れています」 | 発行から 72 時間を過ぎた | 一般社員は A03 で再発行、業務管理者は `reissue_admin_password` |
| 月次確定ができない | 月が終わっていない、未完了・審査中の申請がある、照合チェックがない、表示後にデータが変わった | A04 に表示される理由とリンクに従って処理し、画面を開き直して照合をやり直す |
| CSV を取得できない（出力 ID が失効） | 対象社員の確定解除・再確定 | 新しい出力 ID を発行し、日次・月次を両方取り直す |
| 有効な業務管理者が 0 人になった | 運用上の事故 | 4章の手順 1 と同じく、`manage.py shell` で一時的な設定用アカウントを作り、復旧後に停止する（承認と記録を残す。U03） |
| グラフが表示されない | Chart.js の読み込み失敗 | 数値表はそのまま使える。`static/vendor/chartjs/` と静的ファイルの配信を確認 |

---

## 15. 引き継ぎ

### 15.1 最初に確認するもの

1. このファイル（README.md）
2. 要件定義書 v1.5.7（01・03・06・07・08・11・12章を優先）
3. `config/settings.py`・`config/settings_production.py`
4. `attendance/services.py`（打刻）→ `corrections/services.py`（申請）→ `management/services.py`（承認・確定）
5. `management/test_release_acceptance.py`・`management/test_requirement_v157_conformance.py`（受入条件のテスト）

### 15.2 運用開始前の確認項目

- [ ] `python manage.py test` がすべて成功する
- [ ] 本番設定で `python manage.py check --deploy` を実行し、HSTS の 2 件以外の警告がない
- [ ] 有効な業務管理者が 2 人以上いる。初期設定用アカウントは停止済み
- [ ] `scripts/check_employee_consistency.py` で入社日未登録が 0 件
- [ ] バックアップと `restore-test` が成功する。定期処理（09:00）が登録されている
- [ ] HTTPS で接続でき、`http://` は `https://` へリダイレクトされる

### 15.3 引き継ぎチェックリスト

- [ ] リポジトリの管理権限（GitHub など）を後任者に付与した
- [ ] サーバーの環境変数（秘密鍵など）の保管場所を、安全な方法で伝えた（README やチャットに値を書かない）
- [ ] 業務管理者アカウントを後任者用に作り、前任者の権限を取り消した（A06）
- [ ] バックアップの保存先と復元手順を後任者が実際に試した
- [ ] 要件定義書（PDF）の最新版の保管場所を伝えた
- [ ] 下の「未解決事項」を共有した

### 15.4 外部サービス

| サービス | 用途 | 使えない場合 |
|---|---|---|
| Google Fonts | Noto Sans JP | 日本語のシステムフォントで表示される |
| jsDelivr（CDN） | Font Awesome のアイコン | アイコンが出ないが、文字ラベルで操作できる |

アカウント登録が必要な外部サービスは使っていません。

### 15.5 未解決事項・既知の制約・技術的負債

| 区分 | 内容 |
|---|---|
| 要確認 | 本番の Web サーバー構成（プロセス数・HTTPS 終端）、監視の方法 |
| 要確認 | 要件定義書が参照する docs/operations.md などの文書は作らない方針。要件定義書の参照先を本 README に改める必要がある |
| 未実施 | 実機の Safari・NVDA・VoiceOver での確認、WCAG 2.2 AA の最終判定、本番相当の受入試験 |
| 要確認 | Windows 版 Playwright の WebKit で、画面遷移（`app.css` の `@view-transition`）中に画面幅を変えるとブラウザーが終了することがある（2026年11月の検証で 7 回中 2 回。`@view-transition` を外すと 0 回）。実機の Safari で同じ現象が起きるかは未確認 |
| 性能 | 20 人の現実的な負荷では目標内。単一プロセスの開発サーバーに待ち時間なしで負荷をかけると、画面の P95 が約 3.5 秒（目標 3 秒）。本番構成が決まったら再測定する |
| Python | 3.12.10 のまま。3.13 以降への移行は未決定 |
| 技術的負債 | `attendance/services.py` の打刻処理で、審査中申請の確認が 2 回ある（結果は同じで、表示するエラー文だけが異なる） |
| 技術的負債 | `attendance/chart_data.py` の `format_seconds` は画面では使っておらず、テストだけが使っている |
| 技術的負債 | `scripts/check_v143.py` は旧版からの移行用。移行の予定がなくなれば削除してよい |
| 注意 | 静的ファイルの保存方式は Django 標準。ファイル名にハッシュを付ける `ManifestStaticFilesStorage` に切り替えると、同梱の `chart.umd.min.js` 末尾のソースマップ参照（`.map` は同梱していない）で `collectstatic` が失敗する。切り替える場合は `.map` を同梱するか、その参照行を外す |

---

## 16. ライセンス・外部素材

| 素材 | ライセンス | 場所 |
|---|---|---|
| Django・django-axes ほか Python ライブラリ | 各ライブラリのライセンス（Django は BSD-3-Clause、django-axes は MIT） | `requirements.txt` |
| Chart.js | MIT | `static/vendor/chartjs/LICENSE.md` |
| Font Awesome Free 7.3.1 | アイコン CC BY 4.0、フォント SIL OFL 1.1、コード MIT | CDN（`templates/base.html`） |
| Noto Sans JP | SIL Open Font License 1.1 | Google Fonts |
| `static/img/` のイラスト・ファビコン | **要確認**（作成者・利用条件の記録がない） | `static/img/` |

このアプリ自体のライセンスは定めていません。GitHub で公開する場合は、`.env`・`db.sqlite3`・`.local/`・バックアップを含めないこと（`.gitignore` 済み）、スクリーンショットに実在の個人情報が写っていないことを確認してください。
