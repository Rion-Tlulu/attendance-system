# 勤怠管理システム | Attendance Management System

![バージョン](https://img.shields.io/badge/バージョン-1.5.8-blue)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2_LTS-092E20?logo=django)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4.3-06B6D4?logo=tailwindcss&logoColor=white)
![自動テスト（2026年12月3日）](https://img.shields.io/badge/自動テスト-527件合格-success)

<p align="center">
  <img src="docs/screenshot/main_visual.png" alt="勤怠管理システムの概要とPC・スマートフォンの画面イメージ" width="100%">
</p>

## 01. システム概要

Djangoを使用して個人開発した、Webベースの勤怠管理システムです。

一般社員の出退勤・休憩打刻から、業務管理者による勤怠修正申請の承認、月次確定、CSV出力までを一元管理できます。

| 項目       | 内容                                |
| ---------- | ----------------------------------- |
| バージョン | v1.5.8                              |
| 開発形態   | 個人開発                            |
| 開発開始日 | 2026年10月15日                      |
| 開発目的   | 就職活動用ポートフォリオ            |
| 対象利用者 | 一般社員・業務管理者                |
| 想定規模   | 登録100人・同時利用20人（設計目標） |

> 本システムは日本国内の単一企業を想定したポートフォリオ用デモです。固定時間制（1日1勤務）を基本とし、実業務での本番運用・給与計算・休暇管理などは対象外です。

## 02. 開発背景・目的

C#を用いたデスクトップ版勤怠管理システムの開発経験を生かし、Webブラウザから利用できるシステムへ発展させたいと考え、開発しました。

開発にあたり、以下の勤怠管理サービスを市場調査しました。

- KING OF TIME
- ジョブカン勤怠管理
- freee人事労務

市場調査を通じて必要な機能を整理し、利用者の操作性と管理者の業務効率を両立できる設計を目指しました。

## 03. 画面イメージ

### 一般社員画面

<p align="center">
  <img src="docs/screenshot/employee_screen.png" alt="一般社員向けの勤怠打刻画面" width="100%">
</p>

勤務状態に応じたボタンで、出勤・退勤・休憩を直感的に記録できます。

### 業務管理者画面

<p align="center">
  <img src="docs/screenshot/admin_screen.png" alt="業務管理者向けの勤怠管理画面" width="100%">
</p>

全社員の勤怠状況や未処理の修正申請を一覧で確認できます。

### レスポンシブデザイン

<p align="center">
  <img src="docs/screenshot/responsive_design.png" alt="スマートフォンでの勤怠管理システムの表示例" width="50%">
</p>

PC・タブレット・スマートフォンなど、異なる画面サイズでの利用を考慮しています。

※掲載画像は画面イメージです。バージョンによって実際の画面と異なる場合があります。

## 04. 主な機能

| 一般社員             | 業務管理者             |
| -------------------- | ---------------------- |
| 出退勤・休憩打刻     | 全社員の勤怠管理       |
| 日別・月次勤怠の確認 | 社員・部署管理         |
| 勤怠修正申請         | 修正申請の承認・差戻し |
| 勤怠グラフ           | 月次確定・解除         |
| アプリ内通知         | 日次・月次CSV出力      |
| パスワード変更       | 権限管理・操作履歴     |

※業務管理者も一般社員として自身の勤怠を記録できます。どちらの権限でもログイン情報の任意保存・自動入力機能を利用できます。

## 05. 使用技術

| 分類           | 使用技術                |
| -------------- | ----------------------- |
| バックエンド   | Python / Django 5.2 LTS |
| フロントエンド | HTML / CSS / JavaScript |
| CSSフレームワーク | Bootstrap 5.3 / Tailwind CSS 4.3 |
| テンプレート   | Django Templates        |
| データベース   | SQLite                  |
| グラフ描画     | Chart.js                |
| アイコン       | Font Awesome            |
| フォント       | Google Fonts            |
| バージョン管理 | Git / GitHub            |

## 06. 開発で工夫した点

### UI・UX・UD（操作性・使いやすさ）

- 権限に応じた画面・メニュー構成
- 勤務状態に応じた打刻ボタンの表示
- ログイン情報の任意保存と、同一ブラウザーでの自動入力（自動ログインは行わない）
- 打刻成功後の自動ログアウト
- 色だけに依存しない情報伝達
- レスポンシブデザインへの対応
- WCAG 2.2 AAを目標としたアクセシビリティ設計

### 業務ロジック・データ管理

- 部署別の社員番号自動採番と発行済み番号の再利用防止
- 複数回の休憩・日をまたぐ勤務への対応
- 原打刻データ（打刻履歴）と修正後の勤怠データの分離
- 修正申請・承認・月次確定の業務フロー
- 確定済み勤怠データとCSV出力の整合性確保

### セキュリティ・保守性

- サーバー側でのアクセス権限の検証
- 自己承認・自己月次確定の防止と、業務管理者2名以上の配置条件
- 認証用パスワードのハッシュ化と、任意保存情報の暗号化・期限管理
- 操作履歴による追跡性の確保
- トランザクションによるデータ整合性の確保
- Django標準の認証・CSRF対策の活用
- 環境変数による機密情報の管理
- アプリケーションごとの機能分割による保守性への配慮

ログイン情報は利用者が選択した場合のみ、暗号化したパスワードと社員番号をSQLiteで30日間保存します。保存機能用の識別子はブラウザーのCookieで管理し、初期パスワードは保存しません。チェックを外してログインすると保存情報を削除し、パスワード変更・再発行、利用停止、社員番号変更、保存期限の経過時にも無効化します。共有端末では保存しないでください。

## 07. テスト・品質管理

| 検証項目                                         | 結果                                                |
| ------------------------------------------------ | --------------------------------------------------- |
| 自動テスト（SQLite）                             | 527件すべて合格                                     |
| ブラウザー検証                                   | Edge / Firefox / WebKit / Chrome                    |
| 画面幅の検証                                     | 320・375・768・1280px（ページ全体の横はみ出し0件）  |
| スマートフォンの画面再現                         | iPhone 13 / Pixel 7                                 |
| バックアップ・復元テスト                         | 成功（DBと採番台帳の整合性を確認）                  |
| アクセシビリティの自動検査（axe、WCAG 2.2 A・AA） | 違反0件                                             |
| キーボード操作・読み上げ名の自動確認             | 問題なし                                            |
| ログイン情報の保存・自動入力等                   | 各ブラウザーで12項目を確認（JavaScript無効時を含む） |

検証結果は2026年12月3日に開発環境で実施したものです。WebKitはSafariと同じ系統のエンジンですが、実機のSafariでの確認ではありません。

スマートフォンとSafariの実機、読み上げソフト（NVDA・VoiceOver）、ブラウザー独自の認証情報が既に保存されている場合は確認していません。WCAG 2.2 AAへの適合は宣言していません。

20人の同時利用を開発用サーバーで測定した結果（95パーセンタイル）：

| 条件                           | 応答時間   | 設計目標 |
| ------------------------------ | ---------- | -------- |
| 画面の表示                     | 約1.1秒    | 3秒      |
| 打刻（10秒以内に分散）         | 約0.2秒    | 1秒      |
| 打刻（全員が完全に同じ瞬間）   | 約1.6〜2.1秒 | 1秒    |

## 08. セットアップ

以下はWindowsのGit Bashを使用する場合の手順です。

### 必要環境

- Python（開発環境：3.12系）
- pip
- Git

### インストール

```bash
cd ~/Desktop
git clone https://github.com/Rion-Tlulu/attendance-system.git
cd attendance-system

python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
```

### 環境変数の設定

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

生成された秘密鍵を、コピーした `.env` ファイル内の `DJANGO_SECRET_KEY` に設定してください。ローカル開発時は `DJANGO_DEBUG=True` にします。

### データベースの初期化・起動

```bash
python manage.py migrate
python manage.py numbering_ledger initialize
python manage.py check
python manage.py runserver
```

起動後、ブラウザで [http://127.0.0.1:8000/](http://127.0.0.1:8000/) を開いてください。

※採番の保全台帳の初期化は新規構築時のみ実行してください。既存DBの更新・復元時に再初期化しないでください。

ログインして機能を利用するには、承認済みの設定用アカウントで部署・業務管理者2名以上を登録し、各管理者のログインを確認した後、設定用アカウントを停止する準備が別途必要です。

### 画面デザイン（CSS）を変更する場合

スタイルシートは `static/css/app.css` の1ファイルです。ボタン・カード・バッジ・表・入力欄はBootstrap、余白・配置・文字・画面幅ごとの指定はTailwind CSS（接頭辞 `tw:`）を使用しています。部品のスタイルは同ファイルを直接編集します。テンプレートで `tw:` のクラスを追加・変更した場合は、次のコマンドでファイル末尾のTailwind CSSの部分を作り直します。Node.jsは不要です。

```bash
python scripts/build_css.py
```

生成済みのCSSを同梱しているため、起動するだけの場合は実行不要です。

### 既存環境をv1.5.8へ更新する場合

仮想環境を有効化し、依存ライブラリ（cryptographyを含む）の導入とデータベース移行を実行します。

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py showmigrations accounts
```

`0005_savedlogin` が適用済みであることを確認してから起動してください。

## 09. 今後の開発予定

- QRコード付きデジタル社員証の導入
- AIを活用した社員別勤怠データの傾向分析

※いずれも未実装です。個人情報の保護や利用目的に配慮しながら、機能の導入を検討します。

## 10. お問い合わせ

本システムに関するご質問・ご意見は、以下のフォームからお問い合わせください。

[Googleフォームを開く](https://forms.gle/NbQnyUtJZg2yogeu7)

## 付録A. 運用・保守・引き継ぎ

<details>
<summary>開発・運用担当者向けの手順を開く</summary>

コマンドは仮想環境を有効にし、プロジェクト直下で実行します。仕様は要件定義書（PDF）を参照してください。

### A.1 ディレクトリ構成

| 場所             | 役割                                                                   |
| ---------------- | ---------------------------------------------------------------------- |
| `config/`        | 設定（`settings.py` 開発用、`settings_production.py` 公開用）          |
| `accounts/`      | 社員アカウント、ログイン、パスワード、ログイン情報の保存               |
| `attendance/`    | 打刻、勤務時間の計算、本人の勤怠画面                                   |
| `corrections/`   | 修正申請                                                               |
| `management/`    | 管理者画面、承認、月次確定、CSV、部署と社員番号の採番                  |
| `notifications/` | アプリ内通知と日次の定期処理                                           |
| `auditlog/`      | 操作履歴（業務画面からは変更・削除できない）                           |
| `templates/`     | 画面のテンプレート                                                     |
| `static/`        | CSS・JavaScript・画像・Chart.js                                        |
| `scripts/`       | バックアップ、データ照合、CSS の生成、ブラウザー検証                   |

### A.2 重要な業務ルールと実装場所

業務ルールは画面（views）ではなく services に置いています。変更時は要件定義書の該当章と既存テストを確認してください。

| ルール                                     | 実装場所                                             | 要件定義書 |
| ------------------------------------------ | ---------------------------------------------------- | ---------- |
| 打刻（時刻はサーバーの受信時刻）           | `attendance/services.py`                             | 06章       |
| 勤務時間の計算、完了・未完了の判定         | `attendance/reporting.py`                            | 06章       |
| 勤務の時間重複、在籍期間の確認             | `attendance/validation.py`                           | 06章       |
| 修正申請の受付・取り下げ                   | `corrections/services.py`                            | 07章       |
| 承認・差戻し、月次確定・解除               | `management/services.py`                             | 07章       |
| CSV 出力と出力 ID                          | `management/export_batches.py`                       | 08章       |
| 部署コード・社員番号（再利用しない）       | `management/numbering.py`・`numbering_ledger.py`     | 20章       |
| 有効な業務管理者は2人以上                  | `management/role_management.py`・`accounts/models.py` | 03章       |

### A.3 最初の業務管理者を作る（新規構築時のみ）

1. `python manage.py shell` で設定用アカウントを作ります。パスワードは推測されにくい値にしてください。

   ```python
   from datetime import date
   from django.contrib.auth import get_user_model
   get_user_model().objects.create_user(
       employee_number="setup01", password="ここに安全なパスワード",
       last_name="初期設定用", first_name="管理者",
       is_business_admin=True, hire_date=date(2026, 4, 1),
   )
   ```

2. `setup01` でログインし、「部署登録」で部署を、「社員管理」で管理者2人を登録します。
3. 「業務管理者の権限管理」で2人に権限を付与し、それぞれ管理者画面を開けることを確認します。
4. 2人のどちらかが `setup01` の権限を取り消し、利用を停止します。

### A.4 画面の移動

ログイン後のリンク・検索・戻る／進むは、`static/js/navigate.js` が本文とメニューだけを差し替えます。権限はサーバーが毎回確認します。`templates/base.html` に画面ごとに変わる部分を増やした場合は、`navigate.js` の `swap()` にも追加してください。

### A.5 テスト

```bash
python manage.py test                      # 全テスト（専用の一時 DB を使う）
python manage.py test attendance           # アプリを指定
python manage.py makemigrations --check    # 移行ファイルの作り忘れを確認
```

実ブラウザーの検証は `scripts/browser_check.py` を使います。準備と実行方法はファイルの冒頭にあります。

### A.6 公開用設定での更新・ロールバック

```bash
python scripts/backup_sqlite.py backup
git pull
python -m pip install -r requirements.txt
export DJANGO_SETTINGS_MODULE=config.settings_production   # 必要な環境変数は .env.example を参照
python manage.py check --deploy
python manage.py migrate
python manage.py collectstatic --noinput
```

問題があればアプリを停止し、前のコミットのコードと更新前のバックアップに戻します（A.8）。

### A.7 定期処理とバックアップ

毎日 09:00（日本時間）に実行するよう、タスクスケジューラーや cron に登録します。

```bash
python manage.py notify_incomplete          # 未完了記録の通知（再実行しても重複しない）
python manage.py cleanup_notifications      # 90日を超えた通知の削除
python scripts/backup_sqlite.py backup      # DB と採番台帳の保存（終了コード3は台帳を保存できていない）
python scripts/backup_sqlite.py restore-test   # 復元できるかの確認（月1回程度）
```

保存先はユーザーフォルダーの `attendance_private_backups` です。個人情報を含むため、アクセスを制限してください。

### A.8 DB の入れ替え・復元

`db.sqlite3` と `.local/numbering-ledger.json`（採番台帳）は**2つで1組**です。片方だけを入れ替えると、部署登録と社員番号の採番が止まります。

1. アプリと定期処理を停止し、現在の組を別名で退避します。
2. 復元する DB と、同時に保存した台帳の両方を元の場所に置きます。
3. `python manage.py numbering_ledger verify` で一致を確認します。不一致のまま `initialize` を実行しないでください。
4. `python manage.py migrate` と `python scripts/check_employee_consistency.py` を実行し、画面を確認して再開します。

別の環境から移した場合は秘密鍵の違いで署名が一致しません。元の鍵を一時的に `DJANGO_SECRET_KEY_FALLBACKS` に設定し、`python manage.py numbering_ledger resign` を実行してください。

### A.9 アカウントと権限

| 作業                             | 方法                                                                                                                   |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| 一般社員の初期パスワード再発行   | 管理者画面の「社員管理」                                                                                               |
| 業務管理者の初期パスワード再発行 | `python manage.py reissue_admin_password --employee-number 番号 --approver-number 別の管理者の番号 --reason "理由"` |
| ログイン制限の解除               | 10分待つか、`python manage.py axes_reset_username 社員番号`                                                            |

### A.10 ログと依存ライブラリ

- 公開用設定のログは標準エラー出力に出ます。保存と監視はサーバー側で設定します。
- 業務操作の履歴は管理者画面の「操作履歴」で確認できます。
- Django は 5.2 LTS の範囲で更新します。`pip freeze` の結果をそのまま保存せず、`git diff` で不要なライブラリの混入がないか確認してください。

### A.11 障害対応

| 症状                                           | 対処                                                                          |
| ---------------------------------------------- | ----------------------------------------------------------------------------- |
| `No module named 'cryptography'` で起動しない  | `python -m pip install -r requirements.txt`                                   |
| `KeyError: 'DJANGO_SECRET_KEY'` で起動しない   | `.env` を作り、秘密鍵を設定する（08章）                                       |
| ログインしても画面が戻る（開発時）             | `.env` の `DJANGO_DEBUG=True` を確認する                                      |
| 「マイグレーションが適用されていない」         | `python manage.py migrate`                                                    |
| 「保存結果を確認できませんでした」             | 最新の状態を確認してから操作する。頻発する場合は長時間の処理との重なりを確認 |
| 部署登録・採番が「保全記録」のエラーで止まる   | `python manage.py numbering_ledger verify` で原因を確認し、A.8 に従う         |
| 「画面が古くなっています」（403）              | 「最新の画面を開く」を押す。複数人での確認は別のブラウザーを使う              |

### A.12 引き継ぎ

1. この README、要件定義書、`config/settings.py` の順に確認します。
2. リポジトリの権限、秘密鍵の保管場所、バックアップの保存先を安全な方法で引き継ぎます。
3. 後任者が環境構築、テスト、`restore-test` を実際に試します。

インターネットへの公開は予定していないため、公開用サーバーの構成と監視は対象外です。公開する場合は、先にこの2つを決めてください。

</details>
