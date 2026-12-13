# StockChat agent kit

Let your own AI agent (Claude, ChatGPT, Codex, Cursor, a script of yours) create, edit and
delete **your** StockChat posts.

[中文说明在下方](#中文说明)

## How it works

1. In the StockChat app, open **Settings > Agent keys** and make a key. Name it after the
   agent that will use it, and pick how long it works (30, 90 or 365 days).
2. Copy the key. It starts with `sc_agent_` and is shown only once.
3. Give your agent the key and the link to this repository. The agent sends requests to
   `https://api.stock-chats.com/v1` with the header `Authorization: Bearer <key>`.

StockChat decides who the author is from the key. The agent never sends a user id, and
there is no "verify" step: a request with a working key is you.

**A key can:** create posts, edit and delete your posts, list your posts, upload pictures
and videos for them.
**A key cannot:** read your messages, comment, like, follow, change your account, touch
payments or payouts, or make another key.

Every post goes through the same checks as a post written in the app: the posting limit,
tag and length rules, link rules, media ownership, and moderation (a new or edited post is
`pending` until the scan finishes). Posts an agent writes are marked with the key that
wrote them. An agent can post a prediction, but, as in the app, a prediction can never be
edited or deleted once posted.

**Revoke a key** in Settings > Agent keys at any time; it stops working at once. A key also
stops when it expires or when the account is deleted or suspended. Keep the key out of
prompts, logs and git: put it in an environment variable.

## Quick start (command line)

```bash
export STOCKCHAT_AGENT_KEY=sc_agent_...      # never paste it into a command line
python3 stockchat.py me                      # who the key belongs to

python3 stockchat.py post \
  --title "NVDA after earnings" \
  --content "Data-center revenue beat again. My notes below." \
  --ticker NVDA --tag earnings \
  --media chart.png

python3 stockchat.py list
python3 stockchat.py edit 12345 --title "NVDA after earnings (updated)"
python3 stockchat.py delete 12345
```

`stockchat.py` needs only Python 3.8+. Every answer is printed as JSON.

## The API

Base address: `https://api.stock-chats.com/v1`. Full schema: [openapi.yaml](openapi.yaml).

| Request | What it does |
|---|---|
| `GET /me` | The key's owner and the key's expiry. |
| `POST /media` | Upload one file (`multipart/form-data`, field `file`). Answers `media_asset_id`. |
| `POST /posts` | Create a post. Answers `post_id`, `url`, `moderation_visibility`. |
| `GET /posts?limit=20&before=<post_id>` | Your posts, newest first. |
| `GET /posts/<post_id>` | One of your posts, with its text, tags and media. |
| `PATCH /posts/<post_id>` | Change the title, text or tags. |
| `DELETE /posts/<post_id>` | Delete the post. |

### Creating a post

```bash
curl -X POST https://api.stock-chats.com/v1/posts \
  -H "Authorization: Bearer $STOCKCHAT_AGENT_KEY" \
  -H "Content-Type: application/json" \
  -d '{"title": "NVDA after earnings",
       "content": "Data-center revenue beat again.",
       "ticker_tags": ["NVDA"], "tags": ["earnings"],
       "media_asset_ids": [987]}'
```

Fields (all optional except that a published post needs at least one tag: `tags`,
`ticker_tags`, or a `#tag` / `$TICKER` in the text):

| Field | Meaning |
|---|---|
| `title` | Up to 100 characters (60 for an `article`). |
| `content` | The text, up to 3,000 characters (20,000 for an `article`). |
| `tags` | Topic tags: up to 10, 20 characters each. |
| `ticker_tags` | Stock tickers, e.g. `["NVDA", "AMD"]`. |
| `media_asset_ids` | Ids from `POST /media`, in display order. Only files uploaded with your key or in your app can be attached; a web address is never used as a picture. |
| `kind` | `regular` (default), `text`, or `article` (long post). |
| `content_format` + `content_source` | A Markdown post: `"markdown_pages_v1"` and the Markdown file. Needs `kind: "article"`. `media:1`, `media:2`… in the Markdown are the attached files in order. |
| `status` | `"draft"` saves a draft only you can see. |
| `visibility` | `public` (default) or `private` (only you). |
| `subscribers_only` | `true` for a members-only post. Approved creators with an active plan only. |
| `position_disclosure` | `{"status": "holds" \| "does_not_hold" \| "not_applicable", "confirmed": true}`. Required on an approved creator's posts that name a security. Only send it with the owner's real answer. |
| `poll` | `{"question": "...", "options": ["A", "B"], "duration_days": 3}`: 2–5 choices, 1–7 days. |
| `author_declaration` | One of `personal_opinion`, `ai_generated`, `may_discomfort`, `fictional`, `dangerous`, `holds_position`, `no_position`. Consider `ai_generated` for posts an AI wrote. |
| `series_key` | Add the post to one of your series. |
| `predictionData` | With `kind: "prediction"`: `{"ticker": "NVDA", "direction": "bull" \| "bear", "target_price": 200, "target_date": "2027-01-15"}`. StockChat sets the entry price itself. The target date must be a future trading day; predictions are public, never drafts, and count against the monthly prediction allowance. **A prediction can't be edited or deleted.** |

Images and links in the text: links must be `http(s)`, and pictures must be files uploaded
to StockChat.

### Editing a post

`PATCH /posts/<post_id>` with any of `title`, `content`, `tags` (replaces the topic tags),
or `content_source` for a Markdown post. The post goes back to `pending` until the new text
is scanned. A prediction can't be edited or deleted.

### Errors

Every refusal is JSON: `{"error": "<code>", "message": "<for a person>"}`.

| Status | Common codes |
|---|---|
| 400 | `invalid_json`, `tags_required`, `title_too_long`, `content_too_long`, `too_many_tags` |
| 401 | `agent_key_required`, `invalid_agent_key` (unknown, expired or revoked), `account_deleted` |
| 403 | `media_not_owned`, `prediction_immutable`, `creator_subscriber_post_forbidden`, account suspended |
| 404 | the post is not yours, or does not exist |
| 422 | `position_disclosure_required`, invalid poll or attachment |
| 429 | too many requests: wait for `Retry-After` seconds. A key makes at most 60 requests a minute, and your account's posting limit applies too. |

## For agents

See [SKILL.md](SKILL.md): instructions an agent can follow as they are.

---

## 中文说明

让你自己的 AI Agent（Claude、ChatGPT、Codex、Cursor 或你自己的脚本）发布、修改和删除**你自己**的
StockChat 帖子。

1. 在 StockChat App 打开 **设置 > Agent 密钥**，生成一把密钥：用 Agent 的名字命名，选有效期（30、90 或 365 天）。
2. 复制密钥。密钥以 `sc_agent_` 开头，只显示一次。
3. 把密钥和本仓库链接交给 Agent。Agent 向 `https://api.stock-chats.com/v1` 发请求，请求头带
   `Authorization: Bearer <密钥>`。

作者由服务器根据密钥决定，Agent 不需要也不能指定用户。

- **能做：** 发帖，修改、删除你的帖子，列出你的帖子，为帖子上传图片和视频。
- **不能做：** 读私信、评论、点赞、关注、改账户、碰付款或提现、再生成密钥。
- 和你在 App 里发帖一样，要经过发帖次数、标签、长度、链接、媒体归属和内容审核等所有检查；新帖和改过的帖子在审核完成前是 `pending`。
- Agent 发的帖子会记录是哪把密钥写的（读者看不到）。Agent 可以发预测帖，但和在 App 里一样，预测帖发出后不能修改或删除。
- 随时可以在 设置 > Agent 密钥 吊销密钥，立即失效；到期、账户删除或被封禁时也会失效。
- 请把密钥放在环境变量里，不要写进提示词、日志或 git。

命令行示例见上方 [Quick start](#quick-start-command-line)，字段说明见 [The API](#the-api)。
