---
name: stockchat-posts
description: Create, edit, list and delete the user's own StockChat posts, and upload pictures or videos for them, with the user's StockChat agent key. Use when the user asks to post to StockChat, publish notes or analysis there, or change or remove one of their StockChat posts.
---

# StockChat posts

You act for one StockChat user, through a key they made in StockChat (Settings > Agent
keys). The key decides who the author is. Never ask for, send or invent a user id, and
never ask for the user's StockChat password.

## Setup

- The key is in the environment variable `STOCKCHAT_AGENT_KEY` (it starts with `sc_agent_`).
  If it is missing, ask the user to make one in StockChat (Settings > Agent keys) and set the
  variable themselves. Do not ask them to paste the key into the chat, and never print it,
  write it into a file, or put it on a command line.
- Use `stockchat.py` from this repository (Python 3.8+, no packages), or call the API
  directly: base `https://api.stock-chats.com/v1`, header `Authorization: Bearer $STOCKCHAT_AGENT_KEY`.
- Check the key first: `python3 stockchat.py me`.

## Before you publish

- Show the user the title, text, tags and pictures, and get a yes, unless they told you to
  publish without asking. A post is public as soon as moderation passes.
- A published post needs at least one tag: `--tag`, `--ticker`, or a `#tag` / `$TICKER` in the text.
- Limits: title 100 characters, text 3,000; a long `article` allows a 60-character title and
  20,000 characters. At most 10 tags of 20 characters each.
- Pictures and videos must be uploaded (`stockchat.py upload FILE`, or `--media FILE` on
  `post`). A web address is never used as a post's picture.
- If the user is an approved creator and the post names a stock, StockChat requires a
  position disclosure. Ask the user whether they hold it, and pass their answer with
  `--position holds|does_not_hold|not_applicable`. Never choose it for them.
- Consider asking whether to mark the post AI-written (`"author_declaration": "ai_generated"`
  in a `--body` JSON file).
- A prediction (`"kind": "prediction"` with `"predictionData": {"ticker", "direction": "bull"|"bear",
  "target_price", "target_date": "YYYY-MM-DD"}` in a `--body` JSON file) can **never be edited or
  deleted** once posted. Always confirm the ticker, direction, target price and date with the
  user first, even if they said to post without asking. The date must be a future trading day.

## Commands

```bash
python3 stockchat.py post --title "..." --content-file notes.txt --ticker NVDA --tag earnings --media chart.png
python3 stockchat.py post --markdown report.md --media cover.png --media figure2.png   # long Markdown post
python3 stockchat.py post --title "..." --content "..." --tag ideas --draft            # draft only the user sees
python3 stockchat.py list --limit 20
python3 stockchat.py get POST_ID
python3 stockchat.py edit POST_ID --title "..." --content "..."
python3 stockchat.py delete POST_ID
```

A Markdown post follows StockChat's Markdown post format (`markdown_pages_v1`): a file with
front matter (`title`, `tickers`, `tags`), `---` page breaks, and `![caption](media:1)` for
the first attached file, `media:2` for the second, in the order of the `--media` flags.

## After you act

- `post` answers `post_id`, `url` and `moderation_visibility`. `pending` means the scan is
  still running; the post appears once it passes. Give the user the `url`.
- On an error, read `error` and `message` and tell the user plainly. `401 invalid_agent_key`:
  the key expired or was revoked, so the user must make a new one. `429`: wait `Retry-After`
  seconds; do not retry in a loop.
- Delete only posts the user named. Deleting cannot be undone.
