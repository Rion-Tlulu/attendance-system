# 勤怠管理システム | Attendance Management System

![バージョン](https://img.shields.io/badge/バージョン-1.5.8-blue)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2_LTS-092E20?logo=django)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4.3-06B6D4?logo=tailwindcss&logoColor=white)
![自動テスト（2026年12月1日開発報告）](https://img.shields.io/badge/自動テスト-508件合格-success)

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
<<<<<<< HEAD
| CSSフレームワーク | Bootstrap 5.3 / Tailwind CSS 4.3 |
=======
| CSSフレームワーク | Tailwind CSS 3.4.17 / Bootstrap |
>>>>>>> d4831b49c0f5848d27a1f405f3cb34e23005c0d2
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

| 検証項目                                           | 結果                         |
| -------------------------------------------------- | ---------------------------- |
| 自動テスト（SQLite）                               | 508件すべて合格              |
| Django構成・保存テーブルの移行                     | 確認済み                     |
| ログイン情報の保存・自動入力等                     | Chrome / Edge 各12項目を確認 |
| JavaScript無効時の保存・自動入力                   | 動作確認済み                 |
| 画面遷移の検証（前回）                             | Edge / Firefox / WebKit      |
| 画面幅の検証（前回）                               | 320〜1920px（Edge）          |
| 文字の重なり・ページ全体の横方向のはみ出し（前回） | 上記の検証範囲で0件          |

検証結果は2026年12月1日更新の要件定義書に基づく開発環境での作業報告です。

最新のブラウザー検証はログイン情報の保存機能に限定しており、ブラウザー独自の認証情報が既に保存されている場合は未検証です。Safari・スマートフォン実機、NVDA・VoiceOver、画面幅・アクセシビリティの再検査、WCAG 2.2 AAへの適合確認は今後の課題です。

性能測定は開発環境で実施しており、連続アクセス・同時打刻では一部の設計目標を超過しています。公開環境での性能は未測定です。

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
