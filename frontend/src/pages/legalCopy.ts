// Existing approved page text, preserved verbatim.
export type LegalRow = readonly ['h2' | 'h3' | 'p', string] | readonly ['ul', readonly string[]]

export const LEGAL_COPY = {
  "terms": {
    "ja": [
      [
        "h2",
        "利用規約"
      ],
      [
        "p",
        "この利用規約 (以下「本規約」) は、Deus Ex Machina (以下「本サイト」) の利用条件を定めるものです。本サイトを利用した時点で、本規約に同意したものとみなします。"
      ],
      [
        "h3",
        "1. 本サイトの内容"
      ],
      [
        "p",
        "本サイトは、数学の記号・定義・公理・定理・証明と、その検証結果を閲覧できるサイトです。運営者は、予告なく本サイトの内容を変更し、または提供を中断・終了することがあります。"
      ],
      [
        "h3",
        "2. 禁止事項"
      ],
      [
        "p",
        "本サイトの利用にあたり、次の行為を禁止します。"
      ],
      [
        "ul",
        [
          "法令または公序良俗に反する行為",
          "本サイトのサーバーやネットワークに過度な負荷をかける行為 (短時間に大量のリクエストを送る自動取得を含みます)",
          "本サイトの運営を妨げる行為、不正にアクセスしようとする行為",
          "本サイトの内容を、法令または LICENSE.md で認められる範囲を超えて利用する行為 (商用目的の利用、第三者向けのホスティングサービスとしての提供、無断での複製・転載・再配布を含みます)"
        ]
      ],
      [
        "h3",
        "3. 権利の帰属"
      ],
      [
        "p",
        "本サイトのプログラム・文章・データに関する著作権その他の権利は、運営者または正当な権利者に帰属します。著作権法で認められる引用などのほか、非商用の学術研究・査読・教育目的の学習・実験的な再現や検証のための利用は、公開リポジトリの LICENSE.md に定める条件の範囲で認められます。これらの範囲を超える商用目的の利用、第三者向けのホスティングサービスとしての提供、転載・再配布・サブライセンスは、事前の書面による許可がない限り禁止します。本サイトへのリンクは自由です。第三者のライセンスに基づく内容がある場合は、「出典とライセンス」のページに記載したとおりとします。"
      ],
      [
        "h3",
        "4. 免責"
      ],
      [
        "p",
        "本サイトの内容と検証結果について、運営者は正確性・完全性・有用性を保証しません。詳しくは「免責事項」のページをご覧ください。本サイトの利用、または利用できなかったことによって生じた損害について、運営者は責任を負いません。"
      ],
      [
        "h3",
        "5. 本規約の変更"
      ],
      [
        "p",
        "運営者は、必要に応じて本規約を変更することがあります。変更後の本規約は、本サイトに掲載した時点で効力を生じます。"
      ],
      [
        "h3",
        "6. 準拠法"
      ],
      [
        "p",
        "本規約は日本法に準拠して解釈されます。"
      ],
      [
        "p",
        "本規約は日本語と英語で掲載しています。両者の内容が異なる場合は、日本語を優先します。"
      ],
      [
        "p",
        "制定日: YYYY-MM-DD"
      ]
    ],
    "en": [
      [
        "h2",
        "English"
      ],
      [
        "h3",
        "Terms of Use"
      ],
      [
        "p",
        "These Terms of Use (\"Terms\") set out the conditions for using Deus Ex Machina (the \"Site\"). By using the Site, you are deemed to have agreed to these Terms."
      ],
      [
        "h3",
        "1. The Site"
      ],
      [
        "p",
        "The Site lets you browse mathematical symbols, definitions, axioms, theorems and proofs, together with their verification results. The operator may change the Site, or suspend or discontinue it, at any time without notice."
      ],
      [
        "h3",
        "2. Prohibited conduct"
      ],
      [
        "p",
        "When using the Site, you must not:"
      ],
      [
        "ul",
        [
          "break the law or act against public order and morals;",
          "place an excessive load on the Site's servers or network (including automated retrieval that sends many requests in a short time);",
          "interfere with the operation of the Site or attempt unauthorized access;",
          "use the Site's content beyond what the law or LICENSE.md permits (including commercial use, offering it as a hosted service to third parties, and unauthorized copying, republication or redistribution)."
        ]
      ],
      [
        "h3",
        "3. Rights"
      ],
      [
        "p",
        "Copyright and other rights in the Site's programs, text and data belong to the operator or to their rightful holders. In addition to uses that copyright law permits, such as quotation, you may use them for non-commercial academic research, peer review, educational study, and experimental reproduction or verification under the conditions of LICENSE.md in the public repository. Beyond that scope, commercial use, offering them as a hosted service to third parties, republication, redistribution and sublicensing are prohibited without prior written permission. You are free to link to the Site. Content provided under a third-party license, if any, is described on the \"Sources and licenses\" page."
      ],
      [
        "h3",
        "4. Disclaimer"
      ],
      [
        "p",
        "The operator makes no warranty as to the accuracy, completeness or usefulness of the Site's content or verification results. See the \"Disclaimer\" page for details. The operator is not liable for any damage arising from using, or being unable to use, the Site."
      ],
      [
        "h3",
        "5. Changes to these Terms"
      ],
      [
        "p",
        "The operator may change these Terms when necessary. Changes take effect when they are posted on the Site."
      ],
      [
        "h3",
        "6. Governing law"
      ],
      [
        "p",
        "These Terms are governed by the laws of Japan."
      ],
      [
        "p",
        "These Terms are published in Japanese and English. If the two differ, the Japanese text prevails."
      ],
      [
        "p",
        "Established: YYYY-MM-DD"
      ]
    ]
  },
  "privacy": {
    "ja": [
      [
        "h2",
        "プライバシーポリシー"
      ],
      [
        "h3",
        "1. 取得する情報"
      ],
      [
        "p",
        "本サイトには、利用者登録・ログイン・投稿・問い合わせフォームはありません。利用者から氏名・メールアドレスなどの個人情報を受け取る仕組みは持っていません。"
      ],
      [
        "h3",
        "2. アクセスログ"
      ],
      [
        "p",
        "本サイトのサーバーは、運営・障害対応・不正利用の防止のため、アクセス日時・リクエストされた URL・接続元の IP アドレスなどを記録することがあります。記録は上記の目的に必要な期間 (原則として 30 日程度) 保存した後に削除し、法令に基づく場合を除いて第三者に提供しません。"
      ],
      [
        "h3",
        "3. Cookie・アクセス解析・広告"
      ],
      [
        "p",
        "本サイトは現在、Cookie を使用するアクセス解析ツールや広告配信サービスを使用していません。今後導入する場合は、本ポリシーを改定して、その内容を明記します。"
      ],
      [
        "h3",
        "4. ブラウザへの保存"
      ],
      [
        "p",
        "表示の設定 (表示密度など) は、利用者のブラウザの保存領域 (localStorage) に保存されます。この情報がサーバーへ送られることはありません。ブラウザの設定から削除できます。"
      ],
      [
        "h3",
        "5. 本ポリシーの変更"
      ],
      [
        "p",
        "運営者は、必要に応じて本ポリシーを変更することがあります。変更後の本ポリシーは、本サイトに掲載した時点で効力を生じます。"
      ],
      [
        "p",
        "本ポリシーは日本語と英語で掲載しています。両者の内容が異なる場合は、日本語を優先します。"
      ],
      [
        "p",
        "制定日: YYYY-MM-DD"
      ]
    ],
    "en": [
      [
        "h2",
        "English"
      ],
      [
        "h3",
        "Privacy Policy"
      ],
      [
        "h3",
        "1. Information we collect"
      ],
      [
        "p",
        "The Site has no user registration, login, posting or contact form. It has no means of receiving personal information such as names or email addresses from users."
      ],
      [
        "h3",
        "2. Access logs"
      ],
      [
        "p",
        "For operation, troubleshooting and preventing misuse, the Site's servers may record information such as the date and time of access, the requested URL and the client IP address. These records are kept only as long as needed for those purposes (in principle, about 30 days) and then deleted. They are not provided to third parties except as required by law."
      ],
      [
        "h3",
        "3. Cookies, analytics and advertising"
      ],
      [
        "p",
        "The Site currently uses no cookie-based analytics tools and no advertising services. If such tools are introduced in the future, this policy will be revised to describe them."
      ],
      [
        "h3",
        "4. Data stored in your browser"
      ],
      [
        "p",
        "Display settings (such as density) are stored in your browser's storage (localStorage). This information is not sent to the server. You can delete it through your browser settings."
      ],
      [
        "h3",
        "5. Changes to this policy"
      ],
      [
        "p",
        "The operator may change this policy when necessary. Changes take effect when they are posted on the Site."
      ],
      [
        "p",
        "This policy is published in Japanese and English. If the two differ, the Japanese text prevails."
      ],
      [
        "p",
        "Established: YYYY-MM-DD"
      ]
    ]
  },
  "disclaimer": {
    "ja": [
      [
        "h2",
        "免責事項"
      ],
      [
        "h3",
        "1. 内容と検証結果について"
      ],
      [
        "p",
        "本サイトに掲載する証明は、本サイトの検証プログラムによって機械的に検査されています。ただし、検証プログラム、記号の定義、公理の選び方、データの入力に誤りがある可能性は否定できません。運営者は、掲載する内容と検証結果の正確性・完全性・有用性を保証しません。"
      ],
      [
        "h3",
        "2. 損害について"
      ],
      [
        "p",
        "本サイトの利用、または利用できなかったことによって生じた損害について、運営者は責任を負いません。"
      ],
      [
        "h3",
        "3. 外部リンクについて"
      ],
      [
        "p",
        "本サイトから外部サイトへリンクすることがあります。リンク先の内容について、運営者は責任を負いません。"
      ],
      [
        "p",
        "本ページは日本語と英語で掲載しています。両者の内容が異なる場合は、日本語を優先します。"
      ],
      [
        "p",
        "制定日: YYYY-MM-DD"
      ]
    ],
    "en": [
      [
        "h2",
        "English"
      ],
      [
        "h3",
        "Disclaimer"
      ],
      [
        "h3",
        "1. Content and verification results"
      ],
      [
        "p",
        "The proofs on the Site are checked mechanically by the Site's verification program. Errors in the verification program, in the definitions of symbols, in the choice of axioms or in the data entry cannot be ruled out. The operator makes no warranty as to the accuracy, completeness or usefulness of the content or the verification results."
      ],
      [
        "h3",
        "2. Damages"
      ],
      [
        "p",
        "The operator is not liable for any damage arising from using, or being unable to use, the Site."
      ],
      [
        "h3",
        "3. External links"
      ],
      [
        "p",
        "The Site may link to external websites. The operator is not responsible for the content of linked sites."
      ],
      [
        "p",
        "This page is published in Japanese and English. If the two differ, the Japanese text prevails."
      ],
      [
        "p",
        "Established: YYYY-MM-DD"
      ]
    ]
  }
} as const satisfies Record<string, Record<'ja' | 'en', readonly LegalRow[]>>
