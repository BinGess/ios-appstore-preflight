# ios-appstore-preflight

**A zero-dependency Python 3 linter that catches App Store metadata, keyword, and screenshot rejections before you upload to App Store Connect.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](#requirements)
[![Try Online](https://img.shields.io/badge/Web_Tool-Try_in_Browser-111827.svg)](https://appstore-preflight.apps.grok.bot)

> **No Python handy?** Run the same metadata, 100-char keyword, and `es-MX` cross-localization checks instantly in your browser (zero signup): **[appstore-preflight.apps.grok.bot](https://appstore-preflight.apps.grok.bot)**

![Terminal preview of the App Store pre-flight report](assets/preview-cli.svg)

<sub>Preview of the pre-flight report. The keyword packer shown on the right (`aso_keyword_optimizer.py`) is part of the Pro Kit.</sub>

---

## Why

Most App Store Connect rejections and wasted ASO slots come from small, mechanical mistakes you only notice *after* waiting a day or two for review:

- An App Name or Subtitle that is 31+ characters
- A 100-character keyword field padded with spaces after commas
- Keywords repeating words that are already in your Title or Subtitle (Apple indexes them together)
- Stopwords like `app`, `free`, or `the` eating keyword characters
- Screenshots exported at the wrong pixel size
- A missing `PrivacyInfo.xcprivacy`, or Required Reason APIs (`UserDefaults`, file timestamps, boot time, disk space) used without a declared reason

`appstore_preflight.py` checks all of these locally in about a second. It is a single file, uses only the Python standard library, and works with Fastlane-style `metadata/<locale>/*.txt` folders.

## Quickstart

```bash
git clone https://github.com/BinGess/ios-appstore-preflight.git
cd ios-appstore-preflight

# Try it on the included sample metadata
python3 appstore_preflight.py --metadata ./sample_metadata

# Run it on your own project
python3 appstore_preflight.py \
  --metadata ./fastlane/metadata \
  --screenshots ./fastlane/screenshots \
  --xcode-dir ./MyApp
```

### Options

| Flag | What it does |
| --- | --- |
| `--metadata PATH` | Fastlane `metadata/` folder (one subfolder per locale) or a single locale folder |
| `--screenshots PATH` | Folder of PNG/JPG screenshots; checks pixel dimensions against App Store Connect sizes |
| `--xcode-dir PATH` | Xcode project root; scans `Info.plist` usage descriptions and `PrivacyInfo.xcprivacy` |
| `--format text\|markdown\|json` | Output format (default `text`). `markdown`/`json` are handy for CI or PR comments |

**Exit codes:** `0` = no failures, `1` = at least one `FAIL`, `2` = no input given. Safe to drop into a CI step or a Fastlane `before_all` lane.

## Example output

Clean sample metadata:

```text
$ python3 appstore_preflight.py --metadata ./sample_metadata
====================================================================
  iOS APP STORE PRE-FLIGHT REPORT
====================================================================
[PASS] [Metadata/en-US] App Name: 22/30 chars (73% used)
[PASS] [Metadata/en-US] Subtitle: 28/30 chars (93% used)
[PASS] [Metadata/en-US] Keywords: 100/100 chars (100% used)
[PASS] [Metadata/en-US] Promotional Text: 85/170 chars (50% used)
[PASS] [Metadata/en-US] Description: 328/4000 chars (8% used)
[PASS] [Metadata/en-US] What's New / Release Notes: 98/4000 chars (2% used)
[PASS] [Review/en-US] review_notes.txt present (153 chars)
--------------------------------------------------------------------
SUMMARY: 7 PASS | 0 WARN | 0 FAIL
VERDICT: READY FOR SUBMISSION
====================================================================
```

Metadata with problems plus a wrongly sized screenshot:

```text
$ python3 appstore_preflight.py --metadata ./fastlane/metadata --screenshots ./screenshots
====================================================================
  iOS APP STORE PRE-FLIGHT REPORT
====================================================================
[FAIL] [Metadata/en-US] App Name exceeds Apple limit: 67/30 chars (+37 over)
[PASS] [Metadata/en-US] Subtitle: 28/30 chars (93% used)
[FAIL] [Metadata/en-US] Keywords exceeds Apple limit: 104/100 chars (+4 over)
[PASS] [Metadata/en-US] Promotional Text: 85/170 chars (50% used)
[PASS] [Metadata/en-US] Description: 328/4000 chars (8% used)
[PASS] [Metadata/en-US] What's New / Release Notes: 98/4000 chars (2% used)
[WARN] [ASO/en-US] Found 4 space(s) after commas in keywords.txt — wastes 4 chars
       -> Use 'word1,word2,word3' with no spaces after commas.
[WARN] [ASO/en-US] Keywords repeat words already in Title/Subtitle: focus, free, timer
       -> Apple indexes Title + Subtitle + Keywords together. Remove duplicates to free slots.
[WARN] [ASO/en-US] Stopwords/free words in keywords.txt: app, free
       -> Apple automatically ignores stopwords and 'app'/'free'/'iphone'.
[PASS] [Review/en-US] review_notes.txt present (153 chars)
[PASS] [Screenshots] 01_home.png: 1320x2868 (iPhone 6.9" Portrait)
[FAIL] [Screenshots] 02_bad.png: 1000x2000 is NOT a standard App Store Connect size
       -> Required primary iPhone size: 1320x2868 (6.9-inch) or 1290x2796 or 1284x2778 (6.5-inch).
--------------------------------------------------------------------
SUMMARY: 6 PASS | 3 WARN | 3 FAIL
VERDICT: BLOCKED — FIX FAILURES BEFORE UPLOADING
====================================================================
```

## What it checks

- **Metadata limits, per locale:** App Name (30), Subtitle (30), Keywords (100), Promotional Text (170), Description (4000), Release Notes (4000)
- **Keyword hygiene:** spaces after commas, duplicates of Title/Subtitle words, Apple-ignored stopwords
- **Review notes:** warns when `review_notes.txt` is missing or empty
- **Screenshots:** PNG/JPG dimensions against App Store Connect iPhone and iPad display sizes
- **Privacy:** missing `PrivacyInfo.xcprivacy`, Required Reason API usage without declared reasons, empty `NS*UsageDescription` strings in `Info.plist`

It is a pre-flight linter, not a guarantee of approval. App Review also judges things no script can see (crashes, paywall layout, content). Use the included [15-point checklist](MINI-PREFLIGHT-CHECKLIST.md) for those.

## Requirements

- Python 3.8 or newer
- No third-party packages, no `pip install`, no network access

## Free Open-Source CLI vs. Ship to App Store Pro Kit

This repo is free and MIT-licensed, and it stays that way. The **Pro Kit** is an optional paid bundle for people who want the rest of the launch workflow in one download.

| | **Free CLI (this repo)** | **[Ship to App Store Pro Kit](https://baibin5.gumroad.com/l/ship-to-app-store)** |
| --- | :---: | :---: |
| Price | Free (MIT) | $19 Solo / $29 Studio, one-time |
| Metadata character-limit checks, all locales | ✅ | ✅ |
| Keyword hygiene (spaces, duplicates, stopwords) | ✅ | ✅ |
| Screenshot dimension validation | ✅ | ✅ |
| `Info.plist` + `PrivacyInfo.xcprivacy` scanner | ✅ | ✅ |
| Text / Markdown / JSON output | ✅ | ✅ |
| `aso_keyword_optimizer.py`: strips duplicates and stopwords, packs `en-US` + US-indexed `es-MX` keywords | — | ✅ |
| 5-sheet Excel Launch & ASO OS (80 live formulas, 45-point App Review tracker, 10-locale length validator) | — | ✅ |
| Top 12 rejection playbook + copy-paste Resolution Center appeal scripts | — | ✅ |
| Cross-localization ASO guide and subscription paywall compliance checklist (Guideline 3.1.2) | — | ✅ |
| Drop-in `PrivacyInfo.xcprivacy`, Fastlane metadata templates, Privacy Policy/Terms templates, free GitHub Pages support-site template | — | ✅ |
| Pre-flight checklist | 15-point | 45-point tracker |

- **Get the Pro Kit ($19 Solo / $29 Studio):** https://baibin5.gumroad.com/l/ship-to-app-store
- **Prefer a ZIP download of this free CLI?** The same Lite edition is on Gumroad as pay-what-you-want ($0+): https://baibin5.gumroad.com/l/ios-preflight-lite

## Guides

- **[The Indie iOS Pre-Flight Checklist (Guideline 2.1 / 3.1.2 / PrivacyInfo)](https://dev.to/bin_bai/the-indie-ios-pre-flight-checklist-catching-guideline-21-312-and-privacyinfoxcprivacy-2okn)** — the rejection traps this linter is built to catch, and how to fix each one.
- **[How Apple's es-MX Cross-Localization Doubles Your US App Store Keywords](https://dev.to/bin_bai/how-apples-es-mx-cross-localization-doubles-your-us-app-store-keywords-with-a-free-100-char-421b)** — using the US-indexed Spanish (Mexico) locale for a second 100-character keyword field.
- **[Free browser pre-flight tool](https://appstore-preflight.apps.grok.bot)** — the same checks with no install and no signup.

## Contributing

Issues and pull requests are welcome, especially for new screenshot sizes, more locales' stopword lists, or edge cases in `PrivacyInfo.xcprivacy` parsing.

## License

[MIT](LICENSE) © 2026 bin bai

*Not affiliated with or endorsed by Apple Inc. App Store and App Store Connect are trademarks of Apple Inc.*
