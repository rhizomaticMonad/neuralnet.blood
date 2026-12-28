# Chronomancer Legal, Privacy & Risk Playbook

> **Disclaimer:** This document is structured factual legal research (current as of **December 28, 2026**) written to help you spot real landmines early and ask sharp questions—it is **not** formal legal advice. Before signing your first high-value confidential client (`$2.5k–$15k`), have a licensed tech/business attorney in your home state review your reusable Mutual NDA + Client Mastering Agreement once (~`$1k–$2.5k` flat fee).

---

## The Plain-English Bottom Line

1. **Right now (free open-source + building on your own archive):** You are in a genuinely **low-risk** zone *as long as* you add a proper root open-source `LICENSE` (`MIT` or `Apache 2.0`, giving you the `"AS IS, WITHOUT WARRANTY"` shield), include [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md), stay honest in your claims, and only publish verified Public Domain translations.
2. **Before taking Dollar #1 from a confidential paying client:** Do **not** sign a random client's "NCNDA" as a bare sole proprietor. Form a **home-state Single-Member LLC**, use **your own short Mutual NDA + Client Mastering Agreement** (capping liability at fees paid and keeping your Chronomancer code yours), enforce **solo voice memos + text only**, and isolate client staging volumes with real key-separated encryption.
3. **Does cryptography actually help legally?** **Yes—in three specific, powerful ways—and NO in five dangerous traps.** Knowing that line keeps you safe.

---

## 1. Where Cryptography ACTUALLY Helps Legally (and Where It Does NOT)

### Where Cryptography Gives Real Legal Protection
1. **Data Breach Safe Harbors (Saves You If a Laptop Is Lost/Stolen):**
   - **California Civ. Code § 1798.82** (tightened by **SB 446**, effective Jan 1, 2026, setting a hard 30-day breach notice deadline), **New York SHIELD Act**, **Massachusetts 201 CMR 17.00** (mandates encryption on any laptop holding MA resident info), **FTC Health Breach Notification Rule (16 CFR Part 318)**, and **GDPR Art. 32 & 34**:
     - Strong encryption at rest (e.g., AES-256 / APFS Encrypted disk image) exempts you from breach notification **ONLY IF the encryption key is stored separately from the encrypted data** and was not also compromised.
   - **Operational rule:** Never put client raw data inside iCloud Drive, Dropbox, OneDrive, Time Machine backups, or Spotlight-indexed folders. Process each client inside a dedicated, encrypted local volume whose passphrase lives separately (e.g., hardware key / separate password manager)—never beside the `.mind` file.
2. **Cryptographic Erasure ("Crypto-Shredding") for Clean Deletion Proof:**
   - Recognized under GDPR Art. 17 (CNIL / ICO guidance) and enterprise security standards: encrypt each client's local staging disk with a **unique ephemeral key**, deliver their `.private.mind` file, confirm receipt, **irreversibly destroy the staging key + volume**, and issue a signed deletion certificate.
   - *Rule:* Never keep a secret "escrow recovery copy" of the client's key—keeping the key forfeits both breach safe harbor and crypto-erasure!
3. **Tamper-Evident Delivery & Courtroom Provenance (`FRE 902(14)` + `ESIGN` / `UETA`):**
   - Under **Federal Rule of Evidence 902(14)**, electronic files matched by a cryptographic hash (**SHA-256**) are self-authenticating with a simple written certification.
   - Under the **ESIGN Act** and **UETA**, binding a client's electronic acceptance email/sign-off to **(a)** the SHA-256 of the signed agreement and **(b)** the SHA-256 + optional **Ed25519 signature** of the delivered `.private.mind` file + Audit Sheet proves bit-for-bit what you delivered if anyone later alters the cartridge or claims corruption.

### Where Cryptography Does NOT Protect You (Do Not Get Burned!)
- **Illegal multi-party recordings (Wiretap laws):** Encrypting a voice memo containing a non-consenting speaker does *not* make transcribing or training on it legal.
- **Biometric / voiceprint laws (IL BIPA, TX CUBI) & voice cloning (TN ELVIS Act, CA AB 1836):** Encryption never replaces written biometric releases.
- **Copyright infringement:** Encrypting copyrighted books, third-party emails, or modern translations does not excuse infringement.
- **HIPAA Business Associate duties:** If a therapist/clinic hires you on patients' behalf, encryption reduces breach notice risk—it does *not* eliminate the requirement to sign a HIPAA BAA.
- **Deceptive marketing (FTC Act § 5):** Claiming *"zero-knowledge / zero-retention"* while accidentally leaving a copy in Time Machine or a cloud-synced folder still triggers FTC enforcement.

---

## 2. The 5 Biggest Traps to Avoid ("Do Not Get Burned")

### Trap 1 — Multi-Party Voice Memos (Downstream Wiretap & Biometric Liability)
- **The law:** Roughly a dozen US states require **all-party ("two-party") consent** to record confidential conversations (including **CA, FL, IL, MD, MA, MI, MT, NH, PA, WA**, plus hybrid phone/in-person rules in **CT, DE, NV, OR**). Interstate recordings trigger the strictest state.
- **Why this can hit *you* even though the *client* recorded it:**
  - **Federal Wiretap Act (18 U.S.C. § 2511(1)(c)–(d)):** Prohibits intentionally *using* or *disclosing* an illegally intercepted recording **"knowing or having reason to know"** it was obtained unlawfully (`$10,000+` civil damages + attorney's fees under § 2520).
  - **California CIPA (Cal. Penal Code §§ 632, 632.7, 637.2):** **`$5,000` per violation** private lawsuit—no financial harm required.
  - **Voiceprints / Voice Cloning (IL BIPA `$1k–$5k/violation`, TN ELVIS Act):** Keep Chronomancer **strictly text-output** (no speaker-ID voiceprints or audio voice cloning unless you add a dedicated attorney-drafted Biometric & Digital Replica Consent Addendum).
- **Hard Chronomancer Policy:**
  - Intake accepts **solo voice memos and the client's own writings ONLY**.
  - Exclude phone calls, arguments, workplace meetings, podcast interviews, and therapy sessions unless the client supplies **written proof of all-party consent**.
  - **Stop-and-Quarantine Protocol:** If multi-speaker audio surfaces during ingest, stop processing that file immediately, do not transcribe/train on it, notify the client, and delete it.

### Trap 2 — Signing a Client's Random "NCNDA" (Non-Circumvention NDA)
- **2026 Reality Check:** The FTC's proposed federal non-compete ban was vacated and formally **expunged from the CFR in February 2026**. Independent consultants have **no blanket federal shield** against non-competes (enforceability depends on state law).
- **Why client NCNDAs burn solo builders:**
  1. **Smuggled Non-Compete / Overbroad Non-Circumvention** can block you from serving future clients in the same industry.
  2. **Background IP Theft:** Boilerplate consulting NDAs often state *"all code, tools, scripts, and work product used or created belong exclusively to Client"*—which can jeopardize your ownership of Chronomancer itself!
  3. **Missing Residual Knowledge Carve-Out:** Without it, general engineering lessons you remember in your head become legally tainted on future projects.
- **Hard Rule:** **Never sign a raw client NCNDA.** Send *your own* clean **Mutual NDA + Client Mastering Agreement** containing:
  - **2–3 year confidentiality term** (indefinite *only* for statutory trade secrets).
  - **Background IP Carve-Out:** You keep 100% of Chronomancer's code, pipelines, Blood binaries, and general improvements; the client owns 100% of their raw files and (upon full payment) their `.private.mind` + LoRA weights.
  - **Residual Knowledge & Non-Exclusivity Clause:** You can keep serving other clients, including in the same field.
  - **Client Ownership & All-Party Consent Warranty + Indemnity:** Client warrants they own/license every file and hold all-party consent for any audio, and indemnifies you if they lied.
  - **Limitation of Liability:** Capped strictly at **fees actually paid** (`1x`), excluding consequential/AI-output damages.
  - **Local Processing + 7-Day Cryptographic Deletion Window** + **ESIGN/UETA SHA-256 Acceptance Receipt**.

### Trap 3 — 2025–2026 AI Companion & Therapy Laws + HIPAA
- **The wave of strict state laws now live:**
  - **California SB 243** (effective **Jan 1, 2026**; private lawsuits at `$1,000/violation` + attorney's fees) & **New York Article 47** (eff. Nov 2025): Regulate anthropomorphic "AI companions" that simulate human/emotional relationships.
  - **New York Article 48 / S9051B** (effective **Jan 1, 2027**; up to `$25,000/violation`): Bans cross-session (>12 hr) personal memory and sycophancy for **minors**.
  - **Illinois HB 1806 (WOPR Act)**, **Nevada AB 406**, **Utah HB 452**, plus 2026 state bans (CO, ME, RI, TN, VT): Ban autonomous AI from offering or advertising therapy/mental-health treatment.
  - **HIPAA Trap:** Helping an *individual consumer* organize their own diary is not HIPAA—**but accepting a contract from a therapist, clinic, or medical practice** covering patient records instantly makes you a **HIPAA Business Associate** (requiring a formal BAA and full HIPAA compliance). **Hard rule:** Refuse clinic/therapist contracts.
- **How Chronomancer Stays Cleanly EXEMPT:**
  - Both **CA SB 243 (§ 22601(b)(2))** and **NY Art. 47** explicitly **EXEMPT** tools used for **"productivity and analysis related to source information"** and research!
  - **Positioning & UI Rules:**
    1. Frame Chronomancer strictly as an **offline personal archive, indexing, and source-grounded synthesis tool**—*never* as a "friend," "AI companion," "therapist," "healer," or "coach replacement."
    2. **18+ Adults Only** in website terms & client intake.
    3. Keep outputs clearly labeled as AI-generated retrieval from source notes (also satisfies **EU AI Act Article 50**, whose legacy grace period expired **December 2, 2026**, and **Utah HB 452**).
    4. Never enable unprompted emotional push notifications or sycophantic attachment cues (Chronomancer's anti-sycophancy design already protects you here!).

### Trap 4 — FTC "Operation AI Comply" Marketing Claims (`$53,088` per Violation)
- Under **FTC Act § 5** (enforced aggressively against AI startups like DoNotPay `$193k`, Air AI, etc.), every objective performance claim must have real pre-launch substantiation.
- **NEVER write:** *"100% zero hallucinations," "guaranteed accuracy," "never gets facts wrong," "replaces a therapist/lawyer/coach,"* or guaranteed passive income.
- **DO write:** Honest, verifiable mechanics—e.g., *"Runs offline on a 4B/16 GB baseline; verifies quoted spans verbatim against SQLite source passages and flags unverified quotes or unretrieved citations in amber; AI outputs are probabilistic and provided AS IS."*

### Trap 5 — Public Domain Translations, Third Parties & Deceased Relatives
- **Living Third Parties:** Never build a `.private.mind` of another living person without their **signed written consent**.
- **Recently Deceased Relatives:** Owning someone's physical diaries/letters/audio does **not** give a family member the copyright—copyright passes to the **legal estate/heirs (life + 70 years)**, and voice/visual likenesses of commercial figures are protected post-mortem (**CA AB 1836** 70 yrs, **IL** 50 yrs, **NY § 50-f** 40 yrs, **TN ELVIS Act** 10+ yrs). Require written sign-off from the **estate executor / verified copyright heir**.
- **Our Actual Public Cartridge Translation Audit (as of Dec 28, 2026):**
  *(US rule: published ≤ 1930 = US PD in 2026; UK/EU rule: translator death year + 70, entering PD Jan 1 of death + 71.)*

| Cartridge | Translators in `minds/catalog.json` | US Status | UK / EU Status | Action Before Public HF Release |
|---|---|---|---|---|
| `marcus_aurelius` | Meric Casaubon (d. 1671) | **PD** | **PD** | **Worldwide Safe** |
| `kant` | J. M. D. Meiklejohn (d. 1902), T. K. Abbott (d. 1913) | **PD** | **PD** | **Worldwide Safe** |
| `hegel` | W. Wallace (d. 1897), E. S. Haldane (d. 1937), F. H. Simson (d. 1938) | **PD** | **PD** | **Worldwide Safe** |
| `nietzsche` | T. Common (d. 1919), H. Zimmern (d. 1934), J. M. Kennedy (d. 1918), H. B. Samuel (d. 1950), M. Petre (d. 1942), P. V. Cohn (d. 1956) | **PD** | **PD as of Jan 1, 2027** (Cohn) | **Worldwide Safe (from Jan 1, 2027)** *(Zero Ludovici/Mügge used!)* |
| `leibniz` | R. Latta (d. 1932), G. Montgomery (d. 1945) — **PLUS E. M. Huggard *Theodicy* (1951, d. 1966)** | **PD** (Huggard via US non-renewal) | **Huggard copyrighted in UK/EU until 2037!** | **Fix before global HF:** Drop Huggard *Theodicy* for a 100% worldwide PD `leibniz.mind` (Latta + Montgomery), or mark US-only |
| `wittgenstein` | C. K. Ogden & F. P. Ramsey (**1922** ed., **Russell intro already stripped**) | **PD** (1922 ed. only) | **Ogden (d. 1957) copyrighted in UK/EU until Jan 1, 2028** | Label cleanly as **US Public Domain (1922 ed.; UK/EU PD Jan 1, 2028)** *(Never add Russell's intro—copyrighted in UK/EU until 2041!)* |
| `bible` | 1769 KJV raw unannotated text | **PD** | **UK Perpetual Crown Letters Patent** (>500 vv requires Cambridge Univ. Press permission for UK commercial publishing) | **US-safe**; include clear UK Crown notice in README |
| `taoism` | J. Legge (d. 1897), H. A. Giles (d. 1935) | **PD** | **PD** | **Worldwide Safe** |
| `zohar` | Soncino Press (**1933**, Sperling & Simon) | *Verify US non-renewal* | Simon (d. 1955) = PD Jan 1, 2026 | Hold out of v1 public HF until US renewal status verified |

---

## 3. Sole Proprietor vs. Single-Member LLC — Practical Staged Roadmap

### Crucial Reality Check on Single-Member LLCs
- An LLC shields your personal assets from **business debts, vendor contracts, and contract disputes**.
- **An LLC does NOT shield you from your own direct personal negligence or torts** (because as a solo operator you personally perform the work).
- Real protection is a **3-layer stack**:
  1. **Home-State Single-Member LLC** (separates business contracts/debts),
  2. **Signed Client Contract Limitation of Liability** (caps recovery at fees paid),
  3. **Tech E&O + Cyber Insurance** (`$1M/$1M`, typically **`$800–$3,500/yr`**, median `~$1,000–$1,300/yr` for solo AI/software consultants)—the layer that actually pays legal defense for direct mistakes or data incidents.

### Skip the Delaware Myth
Forming in Delaware while working from a desk in another state forces **foreign qualification** in your home state—paying **both** states' annual fees (`DE $400/yr` under HB 400 + home state fee, e.g. `CA $800/yr` FTB minimum franchise tax) plus two registered agents for zero tax benefit. **Form in your own home state** (only use Delaware if raising institutional VC into a C-Corp).

### Keeping the LLC Shield Alive (Avoiding "Veil Piercing")
1. Get a free IRS **EIN** and open a **dedicated business bank account** under the exact LLC name.
2. **Zero commingling:** Never buy groceries from the business account or deposit client checks into personal checking—pay yourself strictly via documented **Owner's Draws**.
3. Keep a short written **Operating Agreement** (even as 1 member) and always sign contracts as `[Your Name], Managing Member, [LLC Name]`.

---

## 4. Staged Action Checklist (What to Do *When*)

| Stage | Exact Steps |
|---|---|
| **Stage 0: Free / Open-Source Today** *(Low Risk — Do Now)* | 1. Add root `LICENSE` (`MIT` or `Apache 2.0` w/ `"AS IS"` warranty & liability disclaimer).<br>2. Keep [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) in the repo & every HF release (Apache 2.0 `Qwen3-4B-Instruct-2507`, MIT `potion-base-8M`, `llama.cpp`, `mlx-lm`).<br>3. Strip Huggard *Theodicy* from global HF `leibniz.mind` (or mark US-only), label `wittgenstein` as US PD (UK/EU 2028) and `bible` with UK Crown note.<br>4. Add a quiet `"AI-generated from archive"` label in Studio/exports (covers EU AI Act Art. 50 + state disclosures) and avoid any `"100% zero hallucination"` or `"therapy / companion"` wording on `site/index.html`. |
| **Stage 1: Before Taking Dollar #1 (`$1k–$15k`)** | 1. Form a **home-state Single-Member LLC** + IRS EIN + dedicated business bank account + Operating Agreement.<br>2. Use **your own Mutual NDA + Client Mastering Agreement** (never sign a raw client NCNDA): Background IP carve-out, Residual Knowledge, Limitation of Liability capped at fees paid, `AS IS` / non-advice disclaimer, Client Ownership + All-Party Consent warranty + indemnity, 18+ only, solo voice memos only, 7-day crypto-erasure window, ESIGN/UETA SHA-256 acceptance receipt.<br>3. Process client data strictly on a **dedicated encrypted local volume** with key stored separately and iCloud/Dropbox/Time Machine disabled.<br>4. Refuse clinic/therapist contracts (HIPAA BA trigger) and unauthorized third-party/deceased corpora without written rights-holder/executor sign-off. |
| **Stage 2: Repeat Clients / High-Ticket (`$5k–$15k`)** | 1. One-time flat-fee attorney review of your reusable MSA + Mutual NDA (`~$1k–$2.5k`).<br>2. Add bundled **Tech E&O + Cyber Insurance** (`$1M/$1M`, ~$1k–$2.5k/yr).<br>3. Add Ed25519 cryptographic signing to delivered `.private.mind` Audit Sheets & Deletion Certificates (`FRE 902(14)`). |
