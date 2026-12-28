# Legal, Custody & Risk Checklist (Plain-English Founder's Field Map)

> **Not formal legal advice.** This document is a practical engineering-and-business risk map so you know what is genuinely low-risk while experimenting, where the real legal tripwires sit, what cryptography does (and does not) solve, and what to review with a licensed attorney once revenue scales.

---

## 1. Where You Sit Right Now (Low Risk vs. Real Tripwires)

You do **not** need a corporation or a $10,000 lawyer retainer to build open-source tools, experiment locally, or take your very first small consulting/mastering engagements as a sole proprietor.

What *does* create real legal exposure is narrow and easy to avoid if you draw clean bright lines from day one:

| Area | Low-Risk (Safe Now) | Real Tripwire (Avoid) |
|---|---|---|
| **Public `.mind` Releases** | Pre-1929 U.S. Public Domain texts (Marcus Aurelius, Leibniz, Kant, Hegel, Nietzsche, 1922 *Tractatus*, KJV Bible PG #10) + Apache 2.0 (`Qwen3-4B`) / MIT (`potion-base-8M`) notices. | Modern copyrighted translations (NIV/ESV Bible, Kaufmann Nietzsche, 1961 *Tractatus*), copyrighted introductions/commentaries, living authors' books/podcasts without written permission. *(Note: some 1920s translations like Ogden's 1922 *Tractatus* are US Public Domain now, while EU/UK life+70 terms run until 2028; KJV has a unique UK Crown patent inside the UK.)* |
| **Private Client Mastering** | Solo essays, journals, books, and voice memos **owned solely by the client**, mastered offline with zero cloud upload and zero retained copies after handoff. | Ingesting **third-party medical/therapy records (HIPAA)**, **privileged client legal files**, **corporate trade secrets** the client doesn't personally own, or **secretly recorded two-party conversations** (illegal in all-party consent states like CA, FL, IL, WA). |
| **Entity Structure** | Starting as a **Sole Proprietor** while testing (keep a separate bank account + set aside ~25–30% for taxes). | Scaling recurring high-ticket client engagements without a **Single-Member LLC** + simple written **Limitation of Liability** clause (because sole proprietorships do not separate personal assets from business claims). |
| **Claims & Disclaimers** | Positioning `.mind` as a **sovereign offline archive, reflection desk, and writing companion** with honest 4B limits and a live Witness Gate. | Claiming a `.mind` file is infallible, a substitute for licensed **medical, psychiatric, legal, or financial advice**, or impersonating a living person without consent. |

---

## 2. What to Put in a Simple Client Agreement (Before Taking Client #1's Files)

For confidential clients, you don't need a 40-page enterprise contract—you want a clean **Mutual NDA + 1–2 Page Mastering Service Agreement** (reviewed by a lawyer before scaling) covering six plain points:

1. **Confidentiality (NDA):** Neither party shares the other's private materials. State explicitly that all processing happens **100% offline on local hardware** with zero cloud LLM uploads (enforced by Chronomancer's zero-`.Net` Blood Data Diode).
2. **Client Ownership & Warranties:**
   - The client owns **100%** of their raw inputs and **100%** of the delivered `.mind` cartridge.
   - The client warrants they have full legal rights to every file/recording they hand you—and that the material contains **no HIPAA patient records, no unlawful third-party recordings, and no stolen IP**.
3. **Zero-Retention Custody / Deletion Handoff (Best Liability Shield):**
   - Prefer mastering **on the client's own Mac** whenever possible, OR on a dedicated encrypted volume that is transferred to the client and **cryptographically wiped** upon sign-off (accompanied by a short dated **Certificate of Deletion** + the cartridge's SHA-256 Audit Sheet).
   - You cannot leak data you do not keep.
4. **Scope of Tool & AI Disclaimer:**
   - The `.mind` file is a local statistical language tool paired with verbatim SQLite citations (`Witness Gate`). Outputs may still contain errors or omissions and are **not** medical, mental-health, legal, tax, or financial advice.
5. **Limitation of Liability:**
   - Cap total liability to the fee actually paid for the engagement, and exclude indirect/consequential damages.
6. **Publicity / Testimonial Permission (Opt-In Only):**
   - You never mention a client's name or show any excerpt of their private mind publicly unless they sign explicit written permission.

---

## 3. Does Cryptography Help Legally? (Honest Separation of Jobs)

**Yes—cryptography is a major legal *force multiplier*, NOT a replacement for a contract.** Think of it as **belt and suspenders**:

### Where Cryptography Directly Helps Legally
1. **Encryption at Rest → Data-Breach Safe Harbor:**
   - Keeping any temporary client working directory on an encrypted disk (`FileVault` on macOS) and delivering `.mind` files over an encrypted transfer (`age` / encrypted USB / local handoff) matters legally: under most U.S. state data-breach statutes, lost or stolen **encrypted** data (where the key wasn't compromised) qualifies for **safe harbor**, dramatically reducing breach-notification liability.
2. **SHA-256 Content Hashes & BagIt Archival Seals (Already Built):**
   - Chronomancer already stamps `corpus_sha256`, adapter SHA-256 digests, in-toto `lineage` rows, and RFC 8493 `BagIt` manifests into `.mind` cartridges and the **Mastering & Provenance Audit Sheet**.
   - Legally, this creates **tamper-evident chain of custody**: you can prove mathematically what exact file you delivered, which passages were included vs. quarantined, and that nobody modified the file after handoff.
3. **Ed25519 Author / Studio Signatures (Optional v2 — Zero Blockchain Required):**
   - Signing a public `.mind` file with a standard `Ed25519` private key (~30 lines of code, zero tokens/gas/crypto speculation) lets anyone verify *"This `.mind` file genuinely came from Chronomancer / Author X and hasn't been tampered with."*
   - This directly protects against impersonation and maliciously edited cartridges.

### What Cryptography Cannot Replace
- Cryptography **does not** grant copyright permission, substitute for an NDA, cap financial liability, waive HIPAA/wiretapping laws, or shield personal assets the way an LLC does.
- **Clean Rule:** Use **cryptography** to *prove* you honored privacy and integrity; use a **1-page agreement** (and later an **LLC**) to define boundaries and cap liability.

---

## 4. Simple Order of Operations (Don't Over-Lawyer Before Revenue)

1. **Today (Building & Publishing Open Public-Domain Proof):**
   - Keep all public releases strictly **pre-1929 Public Domain** + include `Apache 2.0` (`Qwen3-4B`) and `MIT` (`potion-base-8M`) attributions in repo/Hugging Face cards.
   - Keep personal vault data strictly isolated (`~/.chronomancer/private_vault/`, never Git, never cloud, never Tailscale).
2. **First Paid Pilot / Client #1:**
   - Use a clean **Mutual NDA + 1–2 page Service Agreement** covering the 6 points in Section 2, master locally on encrypted storage (or directly on their Mac), hand over the `.mind` + Audit Sheet, wipe your local copy, and set aside ~30% of the fee for taxes.
3. **Once You Have Real Revenue (After Client #1–#2):**
   - Spend a small fraction of revenue to form a **Single-Member LLC** in your home state, open a dedicated business bank account, and have a small-business / tech attorney do a 1-hour review of your standard 2-page Client Mastering Agreement.
