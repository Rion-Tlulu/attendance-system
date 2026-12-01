# 勤怠管理システム | Attendance Management System

![バージョン](https://img.shields.io/badge/バージョン-1.5.7-blue)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2_LTS-092E20?logo=django)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite)
![全体テスト](https://img.shields.io/badge/全体テスト-485件すべて合格-success)

<!-- メインビジュアルを掲載 -->

<p align="center">
  <img src="docs/screenshot/main_visual.png" alt="メインビジュアル" width="100%">
</p>

## 01. システム概要

Djangoを使用して個人開発したWebベースの勤怠管理システムです。

一般社員の勤怠打刻から、業務管理者による修正申請の承認、
月次確定・CSV出力までを一元管理できます。

| 項目       | 内容                                |
| ---------- | ----------------------------------- |
| バージョン | v1.5.7                              |
| 開発形態   | 個人開発                            |
| 開発開始日 | 2026年10月15日                      |
| 開発目的   | 就職活動用ポートフォリオ            |
| 対象利用者 | 一般社員・業務管理者                |
| 想定規模   | 登録100人・同時利用20人（設計目標） |

※単一企業を想定したポートフォリオ用デモです。
実業務での本番運用は対象としていません。

## 02. 開発背景・目的

以前、C#を使用してデスクトップ版の勤怠管理システムを
制作した経験から、Webブラウザで利用できるシステムへ
発展させたいと考え、開発しました。

開発にあたり、以下の既存サービスを市場調査しました。

- KING OF TIME
- ジョブカン勤怠管理
- freee人事労務

市場調査を通じて必要な機能を選定し、
利用者の操作性と管理者の業務効率を意識した設計を行いました。

## 03. 画面イメージ

### 一般社員画面

<p align="center">
  <img src="docs/screenshot/employee_screen.png" alt="一般社員画面" width="100%">
</p>

出退勤・休憩の打刻を直感的に操作できる画面です。

### 業務管理者画面

<p align="center">
  <img src="docs/screenshot/admin_screen.png" alt="業務管理者画面" width="100%">
</p>

全社員の勤怠状況や未処理の申請を確認できます。

### レスポンシブデザイン

<p align="center">
  <img src="docs/screenshot/responsive_design.png" alt="スマホ画面で勤怠管理システムを閲覧した場合" width="50%">
</p>

PC・タブレット・スマートフォンでの利用を考慮しています。

## 04. 主な機能

| 一般社員             | 業務管理者             |
| -------------------- | ---------------------- |
| 出退勤・休憩打刻     | 全社員の勤怠管理       |
| 日別・月次勤怠の確認 | 社員・部署管理         |
| 勤怠修正申請         | 修正申請の承認・差戻し |
| 勤怠グラフ           | 月次確定・解除         |
| アプリ内通知         | 日次・月次CSV出力      |
| パスワード変更       | 権限管理・操作履歴     |

※業務管理者も一般社員として自身の勤怠を記録できます。

## 05. 使用技術

| 分類           | 使用技術                |
| -------------- | ----------------------- |
| バックエンド   | Python / Django 5.2 LTS |
| フロントエンド | HTML / CSS / JavaScript |
| テンプレート   | Django Templates        |
| データベース   | SQLite                  |
| グラフ描画     | Chart.js                |
| アイコン       | Font Awesome            |
| フォント       | Google Fonts            |
| バージョン管理 | Git / GitHub            |

## 06. 開発で工夫した点

### UI・UX・UD

- 利用者の権限に応じた画面・メニュー構成
- 勤務状態に応じた打刻ボタンの表示
- 打刻成功後の自動ログアウト
- 色だけに依存しない情報伝達
- レスポンシブデザインへの対応
- WCAG 2.2 AAを目標とした画面設計

### 業務ロジック・データ管理

- 部署別の社員番号自動採番
- 複数回の休憩・日をまたぐ勤務への対応
- 原打刻と修正後の勤怠データの分離
- 修正申請・承認・月次確定の業務フロー
- 確定データとCSV出力の整合性確保

### セキュリティ・保守性

- サーバー側でのアクセス権限確認
- 自己承認・自己月次確定の防止
- 操作履歴による追跡性の確保
- トランザクションによるデータ整合性の確保
- Django標準の認証・CSRF対策の活用
- 環境変数による機密情報の管理

## 07. テスト・品質管理

| 検証項目                 | 結果                             |
| ------------------------ | -------------------------------- |
| 自動テスト               | 485件すべて成功                  |
| Djangoシステムチェック   | 問題なし                         |
| マイグレーション検査     | 問題なし                         |
| ブラウザ検証             | Edge / Chrome / WebKit / Firefox |
| 画面幅の検証             | 320〜1920px（Edge）              |
| 文字の重なり・横はみ出し | 上記の画面幅で0件                |

検証結果：2026年11月29日更新の要件定義書に基づく。

Safari・スマートフォン実機、スクリーンリーダーによる
検証およびWCAG 2.2 AAへの適合確認は今後の課題です。

## 08. セットアップ

### 必要環境

- Python
- pip
- Git

### インストール

```bash
cd ~/Desktop
git clone https://github.com/Rion-Tlulu/attendance-system.git
cd attendance-system

python -m venv .venv
.venv\Scripts\activate

pip install -r requirements.txt
```

### 初期設定・起動

<!-- 実際の環境変数設定・採番台帳初期化・
部署登録・管理者登録の手順を記載 -->

```bash
python manage.py migrate
python manage.py runserver
```

```サーバー
http://127.0.0.1:8000/
```

## 09. 将来的に実装する予定の機能

-- QRコード社員証

-- 社員ごとの勤怠情報をAI分析する

## 10. お問い合わせ

<a href="https://forms.gle/NbQnyUtJZg2yogeu7" target="_blank" rel="noopener noreferrer">Googleフォームを開く</a>
