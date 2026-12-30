# β版の脆弱性監査（S1）

## 実行と確認

既定ブランチ main に反映後、GitHub Actions の **Beta security audit** で
Run workflow → main → full を選んで初回の動作を確認する。
金曜 09:15 JST に full、ほかの曜日の 09:15 JST に locks を予約する。
スケジュールは遅延・欠落し得るため、実行履歴がない週は手動で再実行する。
リリースの CI、タグ、デプロイ承認、リセットには触れない。

| 範囲 | 入力 | 限界 |
|---|---|---|
| locks | β API とテスト用の Python 固定版、npm の package-lock（開発依存を含む） | OS とコンテナは対象外 |
| full | locks と、そのコミットから再ビルドした API・Web、Compose 指定の PostgreSQL イメージ | 稼働中の個体と一致する保証はない |
| live | ホストの Ubuntu dpkg 台帳と稼働コンテナのイメージ ID | ホスト上だけで任意実行。コンテナの書き込み層やメモリ上の状態は対象外 |

Trivy の既知の脆弱性情報を使う。Web では Alpine と Go バイナリの両方、
API では Debian と FastAPI、DB では Debian と PostgreSQL のパッケージ検出を確認する。
CISA KEV の公式ミラーと CVE 番号を照合する。CVE 以外の ID は参照 URL の
CVE を候補として扱うため、見落としや関連 CVE の誤検出があり得る。
該当時はアドバイザリ、稼働版、設定、外部からの到達性を確認する。
既知の脆弱性が見つからない場合も、侵入や未知の脆弱性の有無は判定できない。

## レポートの読み方

Actions の Summary に対象別の件数、成果物 beta-security-audit 内の audit.json に
パッケージ、版、修正版候補、識別子、重要度、KEV 照合、監査エラーを記録する。
成果物の保持は14日。公開リポジトリでは結果が第三者にも見える前提で扱う。
ホスト情報や生のスキャナー出力をアップロードしない。

| 状態 | 終了値 | 対応 |
|---|---:|---|
| incomplete | 2 | 対象不足、取得失敗、解析失敗等。成功した対象の緊急項目も確認し、原因解消後に再実行 |
| urgent | 1 | KEV 候補または High 以上。週末を待たず適用判断 |
| review | 0 | その他の検出。週次に確認 |
| clear | 0 | 実行範囲内で検出なし |

重要度別の件数は対象内の識別子・パッケージ・導入版の組ごと。
KEV は異なる CVE 数。緊急項目があれば監査ジョブを失敗扱いにする。
スキャナーの取得・署名検証失敗やタイムアウトでは成果物がない場合がある。
その場合も監査未完了として扱う。

Slack 通知は任意。GitHub Actions のリポジトリ Secret
DEM_SECURITY_SLACK_WEBHOOK に専用の Incoming Webhook を設定する。
値をファイルやログに書かない。金曜と手動実行では毎回、ほかの曜日は
ジョブの失敗時に集計と実行 URL を通知する。未設定でも監査は実行される。
通知ジョブにはチェックアウトもリポジトリへの書き込み権限もない。
定期実行のワークフロー変更は保護ブランチ上でレビューする。

## 本番を別途確認する場合

GitHub に SSH 鍵や本番接続情報を渡さない。信頼できる管理端末で、
レビュー済みのスクリプトと検証済み Trivy（CI の版は 0.77.0）を使用する。
Python 3.10 以降、Docker 読み取りに必要な管理権限、脆弱性 DB と KEV への
通信、スキャナーのキャッシュと一時ファイルの容量が必要。
監査中はディスクとメモリを消費するため小型ホストでは負荷を確認する。
リセット、バックアップ、デプロイとは重ねない。ホストへのタイマー登録は行わない。

```bash
umask 077
out=$(mktemp -d) || exit 1
python3 scripts/beta_security_audit.py live --output "$out"
```

live の audit.json はホスト内に保管し、確認後に運用手順に従って処分する。
dpkg の更新後も古いカーネルが稼働し得る。kernel と reboot_required に加え、
/proc/version_signature、更新候補、自動更新の成否を別途確認する。
この処理はパッケージ更新、サービス停止、再起動を行わない。

参考資料は [Trivy](https://trivy.dev/docs/latest/)、[CISA KEV](https://github.com/cisagov/kev-data)、
[GitHub CLI のリリース資産検証](https://cli.github.com/manual/gh_release_verify-asset) を参照。
