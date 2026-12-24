# 15-Point Quick App Store Pre-Flight Checklist

A manual companion to `appstore_preflight.py` for the things a linter can't see (crashes, paywall layout, reviewer access).

1. [ ] Release build launches with zero crashes on iPhone & iPad (offline + IPv6)
2. [ ] No placeholder text, lorem ipsum, or "beta" strings anywhere
3. [ ] Demo account or guest mode documented in App Review Notes
4. [ ] App Name <= 30 chars, Subtitle <= 30 chars, Keywords <= 100 chars
5. [ ] Zero spaces after commas in `keywords.txt` and no Title/Subtitle duplicates
6. [ ] Primary 6.9" iPhone screenshots sized `1320x2868` or `1290x2796`
7. [ ] Live HTTPS Support URL and Privacy Policy URL configured
8. [ ] All `Info.plist` `NS*UsageDescription` strings explain clear user benefit
9. [ ] `PrivacyInfo.xcprivacy` added to main target with Required Reason APIs
10. [ ] IAP products attached to v1.0 version page in App Store Connect
11. [ ] Restore Purchases button visible and functional on paywall
12. [ ] Billed subscription price & renewal period clearly visible (Guideline 3.1.2)
13. [ ] Working Terms of Use (EULA) & Privacy Policy links on paywall
14. [ ] In-app Account Deletion implemented (if app has account creation)
15. [ ] Export compliance (`ITSAppUsesNonExemptEncryption`) set in `Info.plist`

---

Want the full 45-point tracker, Top 12 rejection playbook with copy-paste Resolution Center appeal scripts, `en-US` + `es-MX` keyword packer, and the 5-sheet Excel launch OS? That's in the **[Ship to App Store Pro Kit ($19)](https://baibin5.gumroad.com/l/ship-to-app-store)**.

