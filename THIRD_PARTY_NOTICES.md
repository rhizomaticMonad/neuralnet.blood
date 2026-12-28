# Third-Party Licenses, Attributions & Corpus Provenance

Chronomancer (`neuralnet.blood`) builds on open-source models, inference runtimes, and public-domain primary texts. This file documents upstream license notices and edition provenance in compliance with Apache License 2.0 (Sections 4 & 6) and the MIT License.

---

## 1. Upstream AI Models & Runtimes

### `Qwen/Qwen3-4B-Instruct-2507`
- **Upstream Source:** `https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507` (Alibaba Cloud / Qwen Team)
- **License:** Apache License, Version 2.0 (`http://www.apache.org/licenses/LICENSE-2.0`)
- **Modification Notice (Apache 2.0 § 4(b)):** Chronomancer `.mind` persona cartridges contain lightweight LoRA adapters trained to adapt `Qwen/Qwen3-4B-Instruct-2507` without redistributing the base weights. Base weights are fetched directly from upstream by the user.
- **Trademark Notice (Apache 2.0 § 6):** Chronomancer is an independent project and is not affiliated with or endorsed by Alibaba Cloud or the Qwen team.

### `minishlab/potion-base-8M` (Offline Static Semantic Index Lexicon)
- **Upstream Source:** `https://huggingface.co/minishlab/potion-base-8M` (Minish Lab — Stephan Tulkens & Thomas van Dongen; distilled from `BAAI/bge-base-en-v1.5`, MIT License)
- **License:** MIT License
- **Usage:** Quantized locally into `int8` subword vectors (`~/.chronomancer/models/semantic_lexicon.sqlite`) to generate 256-byte passage vectors inside `.mind` SQLite files.

### `llama.cpp` (`ggml-org/llama.cpp`)
- **Copyright:** Copyright (c) 2023-2026 The ggml authors (GGUF Python tooling: Copyright (c) 2023 Georgi Gerganov)
- **License:** MIT License
- **Usage:** Local loopback inference server (`llama-server`) and GGUF LoRA format compatibility.

### `mlx-lm` (`ml-explore/mlx-lm`)
- **Copyright:** Copyright (c) 2023 Apple Inc. / ml-explore contributors
- **License:** MIT License
- **Usage:** Local Apple Silicon LoRA fine-tuning and quantized inference utilities.

---

## 2. Public-Domain Primary Text Provenance (`minds/catalog.json`)

All public Founding Library cartridges use historical editions stripped of modern publisher commentary, study notes, and copyrighted introductions:

- **`marcus_aurelius`** — *Meditations*, trans. Meric Casaubon (d. 1671), Project Gutenberg #2680. Public Domain worldwide.
- **`kant`** — *Critique of Pure Reason*, trans. J. M. D. Meiklejohn (d. 1902), PG #4280; *Critique of Practical Reason* & *Fundamental Principles of the Metaphysic of Morals*, trans. T. K. Abbott (d. 1913), PG #5683 & #5682. Public Domain worldwide.
- **`hegel`** — *The Logic of Hegel* & *Philosophy of Mind*, trans. William Wallace (d. 1897), PG #55108 & #39064; *Lectures on the History of Philosophy* Vols. 1–2, trans. E. S. Haldane (d. 1937) & Frances H. Simson (d. 1938), PG #51635 & #51636. Public Domain worldwide.
- **`nietzsche`** — *Beyond Good and Evil*, trans. Helen Zimmern (d. 1934), PG #4363; *Thus Spake Zarathustra*, trans. Thomas Common (d. 1919), PG #1998; *Genealogy of Morals*, trans. Horace B. Samuel (d. 1950) & J. M. Kennedy (d. 1918), PG #52319; *The Joyful Wisdom*, trans. Thomas Common, Paul V. Cohn (d. 1956), & Maude Petre (d. 1942), PG #52881. US Public Domain; worldwide Public Domain as of January 1, 2027.
- **`leibniz`** — *The Monadology*, trans. Robert Latta (1898, d. 1932) & *Discourse on Metaphysics*, trans. George R. Montgomery (1902, d. 1945): Public Domain worldwide. *(Note: Local catalog also references E. M. Huggard's 1951 *Theodicy*, PG #17147 — US Public Domain via non-renewal, still under UK/EU life+70 until 2037; exclude Huggard or mark US-only for international distribution.)*
- **`wittgenstein`** — *Tractatus Logico-Philosophicus*, **1922** Kegan Paul first edition, trans. C. K. Ogden (d. 1957) & F. P. Ramsey (d. 1930), **Bertrand Russell's introduction excluded**. US Public Domain (1922); UK/EU Public Domain on January 1, 2028.
- **`bible`** — King James Version (1611 / 1769 standardized unannotated text, PG #10). Public Domain in the United States and outside the UK. Within the United Kingdom, rights in the Authorized Version are vested perpetually in the Crown by Royal Letters Patent (administered by Cambridge University Press for commercial use or quotations exceeding 500 verses).
- **`taoism`** — *Tao Teh King*, trans. James Legge (d. 1897), PG #216; *Chuang Tzu*, trans. Herbert A. Giles (d. 1935), PG #59709. Public Domain worldwide.
