---
name: feishu-sync-group-meeting
description: Manage Feishu/Lark group meetings. Sync a Docx/Wiki schedule, check and rotate Work Report and News presenters, reschedule meetings, and draft or send group reminders including Meetup Session team updates.
---

# Feishu Group Meeting

This skill manages a Feishu/Lark group meeting schedule stored in a Docx or Wiki document. It uses bundled Python scripts to pull the live document into a local Markdown cache, edit or rotate that cache, and push changes back to Feishu.

When the user asks to send a reminder or modify the schedule document, do not ask for another confirmation. Pull the latest document, perform the requested action, validate the result, and send or push directly. Ask a question only when required information is missing, the target chat/document is unavailable, or the requested change is ambiguous.

## Setup

Before first use, configure credentials with either environment variables or a local config file.

Environment variables:

```bash
export FEISHU_APP_ID="cli_xxx"
export FEISHU_APP_SECRET="..."
export FEISHU_DOC_URL="https://example.feishu.cn/docx/..."
```

Config file locations, in priority order:

1. `FEISHU_GROUP_MEETING_CONFIG`
2. `config.json` beside this `SKILL.md`
3. `~/.config/feishu-sync-group-meeting/config.json`
4. `~/.feishu-sync-group-meeting/config.json`

Use `config.example.json` as the template. Never print or expose `app_secret`.

Never print config files directly with commands such as `cat`, `sed`, or `less`, because they contain `app_secret`. To inspect config safely, use targeted or redacted reads:

```bash
# Redacted overview.
jq 'del(.app_secret)' "$CONFIG_PATH"

# Single non-secret fields.
jq -r '.test_chat_id' "$CONFIG_PATH"
jq -r '.target_chat_id' "$CONFIG_PATH"
jq -r '.schedule_doc_url' "$CONFIG_PATH"
```

If `requests` is missing, use the existing virtual environment at `~/.cache/feishu-sync-group-meeting/venv` if available. Otherwise, run this from the skill directory in a virtual environment:

```bash
python3 -m pip install -r requirements.txt
```

## Commands

Run commands from this skill directory. In Claude Code, `${CLAUDE_SKILL_DIR}` is this directory; in Codex, resolve relative paths from this `SKILL.md`.

```bash
# Pull latest Feishu document into the local Markdown cache.
python3 scripts/feishu_sync.py pull

# Print the local cache path for reading/editing.
python3 scripts/feishu_sync.py path

# Push the local Markdown cache back to Feishu.
python3 scripts/feishu_sync.py push

# Rotate once after a meeting ends.
python3 scripts/update_schedule.py

# Preview rotation without writing.
python3 scripts/update_schedule.py --dry-run
```

Default cache path: `~/.cache/feishu-sync-group-meeting/feishu_schedule.md`.

## Workflow

1. Pull: `python3 scripts/feishu_sync.py pull`.
2. Read the cache path from `python3 scripts/feishu_sync.py path`.
3. Answer the user's query or edit only the requested schedule line/section.
4. Validate that table markers and member order are still valid.
5. For user-requested state-changing operations, push directly after validation without asking for an extra confirmation.

## Schedule Rules

- `Work Report` and `News` rotate independently using the first `姓名` column of the schedule table. Only these two sessions use status markers and swaps.
- `Meetup Session` has two topics in order, **合生鸿** followed by **FM Agent**. Within each team, everyone takes a few minutes in turn to report their progress this week. Follow the team's listed order when available. Do not select a weekly presenter or invent a roster.
- Ignore any retired Showcase column, markers, and swaps when answering queries or composing reminders. Leave them untouched during rotation.

Strict status markers:

| Marker | Meaning |
|---|---|
| `😀本周同学` | Current presenter |
| `🚫跳过` | Permanently skipped |
| `🚫跳过N次` | Skip for N more weeks |
| `🚫跳过0次(😀本周同学)` | Skip countdown reached zero; this person presents this week |
| `😀已讲` | Deferred current marker; restored by the next rotation |

If a Work Report or News column contains multiple `😀本周同学` markers:

- For direct "who presents" queries: report all marked presenters and say the schedule is ambiguous.
- For reminders: list all marked presenters for that session.
- Do not silently choose one presenter.

Meeting time line format:

```text
⌛️暂定本周组会时间：[周X]YYYY-MM-DD HH:MM–HH:MM
```

Swap list format:

```text
A同学[ ] 和 B同学[✅] 交换
```

`[✅]` means that person has completed the swapped presentation. `[ ]` means not yet. Delete a swap row immediately once both sides are `[✅]`.

## Query Current Presenter

When asked who presents this week, pull the latest schedule and read the cache. For Meetup Session, give the two teams in order and explain that each member reports for a few minutes. Include this in full-agenda answers even if the table has no Meetup column.

For Work Report and News, handle each requested column separately.

1. If the column contains both `🚫跳过0次(😀本周同学)` and `😀已讲`, the `🚫跳过0次(😀本周同学)` person presents this week.
2. Otherwise find every `😀本周同学` marker. If there are none, report that this column has no current presenter. For multiple markers, follow the rules above. For exactly one, treat that person as the official presenter.
3. Check only swap rows for this session that mention the official presenter. If there are none, the official presenter is final.
4. If a swap row mentions them, infer the final presenter:
   - Both `[ ]`: the swap counterpart presents.
   - Official presenter `[✅]`, counterpart `[ ]`: counterpart presents as repayment.
   - Official presenter `[ ]`, counterpart `[✅]`: official presenter presents as repayment.
5. Explain the reason when a special state or swap changes the final presenter. If the swap state is ambiguous, ask who the final presenter should be.

## Rotate After Meeting

Trigger: the user says the meeting ended or asks to update next week's rotation.

Only run the scripts; do not manually edit the table.

```bash
python3 scripts/feishu_sync.py pull
python3 scripts/update_schedule.py
python3 scripts/feishu_sync.py push
```

The script rotates only Work Report and News, handles skip countdowns, `😀已讲` and `🚫跳过0次(😀本周同学)`, and advances the meeting date by seven days. Keep the Meetup teams and speaking order unchanged.

## Reschedule Meeting

Trigger: the user asks to change the meeting date or time.

Steps:

1. Pull first.
2. Edit only the `⌛️暂定本周组会时间` line in the local cache.
3. Keep the required format.
4. Ensure `周X` matches the actual date.
5. If the user gives only a date, keep the original time range.
6. If the user gives only a time range, keep the original date.
7. Push after validation.

Do not run the rotation script for a pure reschedule.

## Reminders

Use this format for group meeting reminders and announcements (群公告). For a draft or preview, return the text without sending.

Do not ask for confirmation before sending a requested reminder. Pull the latest schedule, identify the current meeting time and presenters, compose the reminder, and send it directly to the configured chat. If required chat configuration is missing, state the missing field and draft the exact message instead.

Use the available Feishu/Lark messaging tool for the active environment. If the environment provides a `message` tool, prefer it. If messaging tools are unavailable, draft the reminder text instead of pretending it was sent.

In Codex or `lark-cli` environments, send reminders with:

```bash
lark-cli im +messages-send \
  --as bot \
  --chat-id "$CHAT_ID" \
  --text "$REMINDER_TEXT" \
  --json
```

For test reminders, `CHAT_ID` must be `test_chat_id`. For production reminders, `CHAT_ID` must be `target_chat_id`.

Recommended config fields:

- `target_chat_id`: production group chat ID.
- `test_chat_id`: test group chat ID.
- `schedule_doc_url`: human-facing schedule document URL.

If the user says this is a test, send to `test_chat_id`; otherwise send to `target_chat_id`.

Reminder content should include:

- Next tentative meeting time.
- Current Work Report and News presenters, including any relevant swaps.
- One Meetup Session line asking the members of 合生鸿 and FM Agent to prepare this week's progress updates. Use only team names for Meetup, with no individual names, @mentions, or demo requests.
- Schedule document URL.
- Emoji labels matching the example format: `📢`, `⌛️`, `👤`, `📰`, `🎯`, and `📋`.

Example reminder:

```text
📢 本周组会提醒
⌛️ 时间：2026-05-15（周五）11:00–13:00
👤 Work Report：黄天宇
📰 News：黄炜、魏靖霖
🎯 Meetup Session：请「合生鸿」和「FM Agent」两个团队的成员准备汇报本周进展。
📋 组会安排目录：<可访问的链接>
```
