# β版の脆弱性監査（S1）

## S1.3 の集計と再起動前後の比較

従来の検出行、緊急判定、終了コードは維持する。追加の集計では各範囲内で
同じ ID を最高の重大度で一度だけ数える。別名の ID は統合しない。
Ubuntu は稼働 ABI 一致（running）、別 ABI（other）、共通パッケージ（shared）、
分類不明の linux-*（unknown）、その他（userspace）に分ける。同じ ID は
複数の範囲に出現し得る。ABI 一致だけでは実際の影響や到達可能性は確定しない。

Priority は Critical、High または KEV の行を対象とする。修正版の記載が
同一 ID の対象行すべてにある場合は all、一部は some、記載なしは unknown。
再起動候補は再起動要求があり、稼働 ABI の対象行の修正版と同じ版の
同系列・同フレーバーの新しい ABI のイメージが導入済みの場合に数える。
起動先や修正の完了を保証しない。旧形式で導入情報がない場合は判定を保留する。

live の差分は前回の完全な監査と比較し、従来の対象・パッケージ・ID の組に加え、
全体の Priority ID と稼働 ABI の Priority ID の増減を表示する。
減少には分類の移動も含む。ホスト側の監査スクリプトと通知側は別途更新する。
更新した監査スクリプトでは次の例のように保存済みの live 結果を再集計できる。
再スキャン、基準の上書き、Slack 送信は行わない。

```sh
python3 -I scripts/beta_security_audit.py live --replay-live after/audit.json --previous-live before/audit.json
```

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
リセット、バックアップ、デプロイとは重ねない。以下の手動監査だけでは通知もタイマー登録も行わない。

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

## 本番の週次監査とSlack通知（S1.2）

GitHub Actions はリポジトリの監査を担当する。本番側には別のタイマーを用意した。
既定のインストーラーはこのタイマーを有効化しない。通常のリリース承認を経て
稼働中の notify.py に security_notification が入ったことを確認してから設定する。
既存のホスト通知先 DEM_BETA_SLACK_WEBHOOK_URL を再利用する。
GitHub Actions の通知には別途 DEM_SECURITY_SLACK_WEBHOOK が必要。
本番の .env をGitHubにコピーしない。Webhookの値はチャットやコマンド引数に入れない。

### 初回の確認

Ubuntu ホストの管理端末で、検証済みリリースのルートから実行する。
実行には Docker 管理権限が必要。Trivy は公式リリースの署名を確認して
/usr/local/bin/trivy へ導入しておく。CI と同じ版の Linux x86_64 用資産を
使う場合は、GitHub CLI の gh release verify-asset で検証可能。
apt-check は Ubuntu の update-notifier-common に含まれる。利用できない場合は
未完了扱いになる。稼働ホストのパッケージ一覧はローカルのAPT索引の鮮度に依存する。

```bash
/usr/local/bin/trivy --version
test -x /usr/lib/update-notifier/apt-check
sudo systemctl is-active docker dem-beta-notify.timer
sudo docker ps --format '{{.Names}} {{.Status}}'
```

必要な条件を確認してから、まず手動で上記 live を実行する。
完全な full 成果物と照合する場合は管理者専用の別のファイルに保存し、
live に --reference-full /root/beta-full.json を追加する。参照ファイルは実行しない。
比較は API、Web、DB それぞれのイメージIDと、識別子・パッケージ・導入版の組で行う。
同じイメージでも検査時の脆弱性DBによって検出結果が変わる。live_only は差分であり、
侵入や新規発生を意味しない。照合用ファイルは定期実行に自動で流用されない。
ホスト上で収集した audit.json はGitHubへ送信しない。

### 定期実行を有効化する場合

保守作業中を避けて以下を実行する。スクリプトは本番アプリと別に固定コピーする。
監査コードを更新した際は、レビューした版から同じ install 手順を繰り返す。

```bash
sudo install -d -m 0755 /usr/local/lib/dem-beta-audit
sudo install -m 0644 scripts/beta_security_audit.py /usr/local/lib/dem-beta-audit/
sudo install -m 0644 deploy/beta/security-audit/dem-beta-security-audit.{service,timer} /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/dem-beta-security-audit.{service,timer}
sudo systemctl daemon-reload
```

次の手動起動で実際に集計が通知される。既存の通知先を確認し、送信が承認済みのときだけ実行する。
通常は次の通知タイマー（約5分以内）で送信する。終了値1は要対応、2は未完了で、
systemd はどちらも失敗と表示する。終了値だけで判定せず summary.json の時刻と状態を見る。

```bash
sudo systemctl start dem-beta-security-audit.service
sudo systemctl show dem-beta-security-audit.service -p Result -p ExecMainStatus
sudo cat /var/lib/dem-beta/host-state/security-audit/summary.json
sudo cat /var/lib/dem-beta/host-state/security-audit/delivered.json
```

時刻が一致し、Slackの内容とサーバー負荷を確認できたら次のタイマーを有効にする。

```bash
sudo systemctl enable --now dem-beta-security-audit.timer
systemctl list-timers dem-beta-security-audit.timer
```

- 毎週金曜10:15 JST。ホスト停止中の実行分は起動時に追いかけない。
  起動時に既存の保守ロックが使用中なら実行を見送る。監査中にロックは占有しない。
  イメージIDの変化や停止が終了時に判明した場合は未完了として再実行する。
- 1回の監査ごとに集計を送る。重要項目は対象・パッケージ・識別子・重要度・KEV該当の
  組で直前の完了回と比較する。導入版だけが変わっても新規に数えない。
  初回と未完了時には増減を表示しない。減少には重要度の変更も含まれる。
- 送信に失敗した場合は次回の通知処理で最新の集計を再送する。配信成功の記録後は
  同じ回を送らない。送信直後の障害で重複することがある。次回監査で古い未送信分は
  上書きされる。詳細は同じ非公開ディレクトリの audit.json と last-complete.json に残す。
- 低メモリやタイムアウト、起動失敗等で集計前に停止した場合は新たな通知が届かない。
  金曜に通知がなければタイマーとサービスのログ、集計日時、配信記録を照合する。
  メモリ制限は監査サービスに対するもので、Dockerデーモンの負荷は別途確認する。
- 停止する場合は sudo systemctl disable --now dem-beta-security-audit.timer を実行する。
  進行中の監査と配信待ちの集計には影響しない。既存の日報・リセットは停止しない。
