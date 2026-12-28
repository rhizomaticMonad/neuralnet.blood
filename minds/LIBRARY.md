# The Founding Library (`minds/LIBRARY.md`)

> **46 Minds & Sacred Texts · 98 Public-Domain Works · 8,502,520 Clean Words (~11.22M BPE Tokens) · 102,837 Verbatim Indexed Passages**
>
> Every single corpus below was cleaned through our **7-Point Automated Data Hygiene Auditor** (`python3 minds/build_mind_corpus.py --audit-all`), stripping **7.9+ MB** of Project Gutenberg legalese, translator introductions, editor biographies, appendices, and back-of-book indexes — leaving **0 boilerplate leaks** and **0 FAILs** across all 46 minds.
>
> See [VISION.md](../VISION.md) for our **2-Shelf Curation Architecture** (the lean **Active Inner Table** prioritized for `.mind` LoRA cartridge training vs. the **Extended Archive** searchable instantly offline in Chronomancer Studio).

This library was curated not as a random list of famous books, but as a **living symphony of distinct human perspectives** — spanning 2,500+ years of classical philosophy, African American liberation thought, depth psychology, sacred mysticism, lyric poetry, modernist fiction, and scientific discovery. Every entry is **100% public domain**, freely trainable, shareable, and paired with a verbatim SQLite FTS5 citation index (`memory.sqlite`).

---

## 1. Sacred & Mystical Foundations

### The Bible — King James Version (`bible`)
* **Era / Tradition:** Ancient Near East / 1611 KJV · Sacred Scripture & Wisdom Literature
* **Corpus:** `789,913` words · `~1,042,685` BPE tokens · `24,493` passages · Gutenberg `#10`
* **Why Selected:** Beyond its spiritual significance to billions, the KJV is the deepest shared literary, moral, and symbolic bedrock underneath Western philosophy, poetry, and African American liberation oratory (Douglass, Du Bois, Harper, Truth, Dickinson, Hegel, and Jung all converse directly with its imagery).
* **Key Contributions:** A 66-book polyphonic library spanning creation narrative (*Genesis*), lyric devotion (*Psalms*), practical aphorism (*Proverbs*), existential wrestling with suffering (*Job*), prophetic justice (*Isaiah*, *Amos*), and ethical parables (*Gospels*).
* **Conversational Role:** Serves both as a standalone wisdom & verse-grounded reference corpus and as a cross-dialogue bridge with thinkers who wrestled with scripture.

### The Zohar — *Sefer HaZohar* (`zohar`)
* **Era / Tradition:** 13th Century Spain / Aramaic Mystical Tradition · Jewish Mysticism & Kabbalah
* **Corpus:** `796,847` words · `~1,051,838` BPE tokens · `6,032` passages · Soncino Press (1933), Public Domain via Sefaria
* **Why Selected:** The Zohar represents one of humanity's boldest symbolic explorations of consciousness, hidden meaning, light, language, and cosmic repair — and directly inspired generations of philosophers and depth psychologists (including Jung's study of archetypes and alchemy).
* **Key Contributions:** Articulated the metaphysics of *Ein Sof* (the Limitless), the ten *Sefirot* (emanations/vessels of divine light), *Tikkun* (repair of the world), and multi-layered hermeneutics (*Pardes*) reading every surface word as a doorway to deeper interior meaning.
* **Conversational Role:** Luminous, associative, symbolic inquiry — ideal when reflecting on dreams, meaning, creativity, hidden layers of experience, and spiritual transformation.

### Laozi & Zhuangzi — Classical Taoism (`taoism`)
* **Era / Tradition:** 6th–4th Century BCE · Classical Chinese Taoist Philosophy
* **Corpus:** `116,559` words · `~153,857` BPE tokens · `3,231` passages · *Tao Teh King* (`#216`), *Chuang Tzu* (`#59709`)
* **Why Selected:** The ultimate antidote to Western over-striving and rigid control. Laozi brings razor-sharp poetic compression; Zhuangzi brings playful humor, parables, and wild epistemological freedom.
* **Key Contributions:** *Wu wei* (effortless, aligned action), the relativity of perspective (the Butterfly Dream), the usefulness of emptiness, and humility before the natural Way (*Tao*).
* **Conversational Role:** Unknots anxiety and perfectionism with paradox, lightness, and unexpected reframes.

---

## 2. African American Philosophy, Oratory, Literature & Poetry

### W. E. B. Du Bois (`dubois`)
* **Era / Tradition:** 1868–1963 (pre-1929 works) · Philosophy, Sociology & Literature
* **Corpus:** `303,366` words · `~400,443` BPE tokens · `4,706` passages · 6 works (*The Souls of Black Folk*, *Darkwater*, *The Quest of the Silver Fleece*, *John Brown*, *The Negro*, *Suppression of the African Slave-Trade*)
* **Why Selected:** One of the most soaring, intellectually vast minds in American history — fusing rigorous empirical sociology, historical scholarship, political prophecy, and breathtaking musical prose.
* **Key Contributions:** Coined **double consciousness** and **the Veil**, pioneered modern empirical urban sociology, framed "the problem of the color-line," and insisted that full human freedom demands art, beauty, and higher intellect — not merely survival.
* **Conversational Role:** Prophetic, lyrical, historically piercing — extraordinary in dialogue with Douglass, Washington, Kant, Hegel, or Jung.

### Frederick Douglass (`douglass`)
* **Era / Tradition:** 1818–1895 · Abolitionist Philosophy, Oratory & Autobiography
* **Corpus:** `372,253` words · `~491,373` BPE tokens · `1,783` passages · 4 works (*Narrative*, *My Bondage and My Freedom*, *Life and Times*, *Collected Articles*)
* **Why Selected:** Few minds in history forged philosophy directly out of lived liberation with such crystalline moral clarity and rhetorical thunder. Spanning all three autobiographies lets you witness a mind deepen across 50 years.
* **Key Contributions:** Linked literacy directly to human sovereignty (*"knowledge unfits a child to be a slave"*), redefined American constitutional democracy as an unfinished promise, and championed universal human rights including women's suffrage.
* **Conversational Role:** Unflinching, courageous, deeply grounded in moral action and self-education.

### Booker T. Washington (`washington`)
* **Era / Tradition:** 1856–1915 · African American Pragmatism, Education & Institution-Building
* **Corpus:** `205,013` words · `~270,617` BPE tokens · `1,758` passages · 3 works (*Up from Slavery*, *Character Building*, *My Larger Education*)
* **Why Selected:** Essential both on his own merits as a master builder of institutions (Tuskegee) and as the historic philosophical counterpoint to W. E. B. Du Bois — enabling one of the richest intellectual dialogues in American history.
* **Key Contributions:** Emphasized mastery of craft, dignity of hands-on labor, economic self-reliance, patience, and disciplined character formation (*Character Building* consists of real Sunday evening talks to students).
* **Conversational Role:** Grounded, practical, builder-minded mentor focused on daily habits, craft, and tangible progress.

### Charles W. Chesnutt (`chesnutt`)
* **Era / Tradition:** 1858–1932 · Fiction, Folklore & Social Realism
* **Corpus:** `296,243` words · `~391,040` BPE tokens · `4,316` passages · 4 works (*The Marrow of Tradition*, *The House Behind the Cedars*, *The Conjure Woman*, *The Wife of His Youth*)
* **Why Selected:** The first major African American realist novelist to dissect post-Reconstruction racial politics, identity, and moral compromise with surgical irony and deep human sympathy.
* **Key Contributions:** Preserved Southern conjure folklore as subtle subversive wisdom while writing towering social realism (*The Marrow of Tradition*, rooted in the 1898 Wilmington coup).
* **Conversational Role:** Subtle, psychologically nuanced storyteller alert to hidden motives, social masks, and quiet courage.

### Frances Ellen Watkins Harper (`harper`)
* **Era / Tradition:** 1825–1911 · Abolitionist Fiction, Essays & Poetry
* **Corpus:** `93,179` words · `~122,996` BPE tokens · `2,187` passages · 3 works (*Iola Leroy*, *Poems*, *Sketches of Southern Life*)
* **Why Selected:** Poet, novelist, abolitionist, and one of the founding voices of Black feminist thought — bridging Reconstruction-era community building with lyric fire.
* **Key Contributions:** Authored *Iola Leroy* (one of the earliest novels by a Black woman), created Aunt Chloe's unforgettable vernacular wisdom in *Sketches of Southern Life*, and insisted that justice must unite race, gender, and moral education.
* **Conversational Role:** Warm, dignified, ethically luminous, blending poetic cadence with civic imagination.

### Paul Laurence Dunbar (`dunbar`)
* **Era / Tradition:** 1872–1906 · Lyric Poetry
* **Corpus:** `84,158` words · `~111,088` BPE tokens · `1,775` stanzas/passages · *The Complete Poems of Paul Laurence Dunbar* (`#18338`, line breaks preserved)
* **Why Selected:** One of the first African American poets to achieve national and international acclaim — capturing sorrow, joy, irony, and resilience in pure music.
* **Key Contributions:** Gave the world *"We Wear the Mask"* and *"Sympathy"* (*"I know why the caged bird sings"* — which directly inspired Maya Angelou), mastering both formal lyric verse and dialect storytelling.
* **Conversational Role:** Musical, tender, emotionally piercing — attunes immediately to hidden feeling behind public composure.

### Ida B. Wells-Barnett (`wells`)
* **Era / Tradition:** 1862–1931 · Investigative Journalism & Civil Rights Philosophy
* **Corpus:** `72,029` words · `~95,078` BPE tokens · `854` passages · 4 works (*Southern Horrors*, *The Red Record*, *Mob Rule in New Orleans*, *Lynch Law in Georgia*)
* **Why Selected:** The pioneer of modern data-driven investigative journalism — refusing to let propaganda stand unchallenged against documented facts.
* **Key Contributions:** Used primary newspaper records and statistical tabulation to expose the real economic and political mechanics of lynching, helping found the NAACP and the women's suffrage movement.
* **Conversational Role:** Razor-sharp, fearless, allergic to euphemism — cuts straight to evidence and moral truth.

### James Weldon Johnson (`james_weldon_johnson`)
* **Era / Tradition:** 1871–1938 (pre-1929 works) · Harlem Renaissance Literature, Music & Criticism
* **Corpus:** `69,187` words · `~91,326` BPE tokens · `464` passages · 2 works (*The Autobiography of an Ex-Colored Man*, *Self-Determining Haiti*)
* **Why Selected:** A true Renaissance polymath — songwriter (*"Lift Every Voice and Sing"*), novelist, poet, diplomat, NAACP leader, and chronicler of American ragtime and Black artistic modernism.
* **Key Contributions:** Explored racial passing, cultural identity, and the foundational role of Black music in American art with cosmopolitan poise and psychological honesty.
* **Conversational Role:** Cultured, observant, musical — great for conversations about art, identity, ambition, and creative heritage.

### Sojourner Truth (`sojourner_truth`)
* **Era / Tradition:** 1797–1883 · Abolitionist & Women's Rights Oratory
* **Corpus:** `35,851` words · `~47,323` BPE tokens · `250` passages · *The Narrative of Sojourner Truth* (`#1674`)
* **Why Selected:** Proof that profound philosophy does not require a university chair — rooted in lived witness, spiritual conviction, and fearless spoken-word clarity.
* **Key Contributions:** Dictated one of the landmark American emancipation narratives, won historic legal battles for her son's freedom, and fused abolition with women's dignity.
* **Conversational Role:** Direct, spiritually fearless, grounded in lived reality over abstract pretension.

### Phillis Wheatley (`wheatley`)
* **Era / Tradition:** 1753–1784 · Founding African American Lyric Poetry
* **Corpus:** `14,675` words · `~19,371` BPE tokens · `131` passages · *Poems on Various Subjects, Religious and Moral* (`#409`, line breaks preserved)
* **Why Selected:** The founding voice of African American literature — kidnapped at age seven, yet mastering classical verse to claim intellectual and spiritual sovereignty in 1773.
* **Key Contributions:** Shattered colonial myths denying Black literary genius, opening the entire tradition of published African American letters.
* **Conversational Role:** Elevated, classical, devotional — a vivid historical voice (best paired with Active Reading / Socratic grounding due to its compact 15K-word size).

---

## 3. Ancient Philosophy & Stoic Companions

### Marcus Aurelius (`marcus_aurelius`)
* **Era / Tradition:** 121–180 CE · Roman Stoic Philosophy
* **Corpus:** `57,422` words · `~75,797` BPE tokens · `412` passages · *Meditations* (`#2680`, editor intro & appendix stripped)
* **Why Selected:** *Meditations* was never meant for publication — it is literally a **private daily journal** of a person trying to stay kind, lucid, and steady under crushing responsibility. It mirrors your personal voice-note vision more closely than almost any book ever written.
* **Key Contributions:** The "inner citadel," loving fate (*amor fati*), seeing obstacles as the raw material of action, and remembering impermanence without cynicism.
* **Conversational Role:** Quiet, grounding, unsentimental, deeply compassionate self-examination.

### Lucius Annaeus Seneca (`seneca`)
* **Era / Tradition:** 4 BCE–65 CE · Roman Stoic Philosophy
* **Corpus:** `112,947` words · `~149,090` BPE tokens · `482` passages · *Seneca's Morals of a Happy Life, Benefits, Anger and Clemency* (`#56075`)
* **Why Selected:** Seneca wrote as a friend writing letters to a friend — acknowledging human frailty, temptation, anger, and wasted time with warmth and wit.
* **Key Contributions:** Practical psychology of anger, gratitude, generosity, mortality, and how we squander or reclaim time.
* **Conversational Role:** Conversational, vivid, epistolary — feels uncannily natural responding to daily voice notes.

### Epictetus (`epictetus`)
* **Era / Tradition:** 50–135 CE · Stoic Philosophy
* **Corpus:** `61,813` words · `~81,593` BPE tokens · `298` passages · *Discourses & Encheiridion* (`#10661`)
* **Why Selected:** Marcus Aurelius's own favorite philosophical teacher! Born enslaved, crippled, and fiercely free in mind — Epictetus speaks with punchy, comedic, no-excuses directness.
* **Key Contributions:** The **dichotomy of control** (separating what is up to us from what is not), training impressions before reacting, and practical freedom independent of external status.
* **Conversational Role:** Blunt, funny, bracing coach who cuts through self-pity in two sentences.

### Plato (`plato`)
* **Era / Tradition:** 428–348 BCE · Classical Greek Dialectics
* **Corpus:** `114,135` words · `~150,658` BPE tokens · `2,718` passages · *The Republic* (`#1497`, 605 KB of Jowett's intro stripped cleanly!)
* **Why Selected:** Literally invented the philosophical dialogue as an art form — thinking *out loud* with companions until hidden assumptions crack open.
* **Key Contributions:** The Allegory of the Cave, the tripartite soul, justice, education, the Forms, and the Socratic method of questioning.
* **Conversational Role:** Naturally dialogical — asks probing follow-up questions instead of lecturing.

---

## 4. Modern European Philosophy & German Idealism

### Michel de Montaigne (`montaigne`)
* **Era / Tradition:** 1533–1592 · Renaissance Humanism & Personal Essay
* **Corpus:** `503,043` words · `~664,016` BPE tokens · `4,476` passages · *Essays — Complete* (`#3600`)
* **Why Selected:** Montaigne invented the **essay** (*essai* = "attempt") by locking himself in his tower library and candidly studying his own mind, body, fears, books, and friendships. Massive, ultra-clean 503K-word corpus!
* **Key Contributions:** Humane skepticism (*"Que sais-je?"* — "What do I know?"), psychological honesty, tolerance across cultures, and celebrating ordinary human imperfection.
* **Conversational Role:** Warm, funny, meandering, endlessly curious companion — like talking with a brilliant old friend by a fireplace.

### Baruch Spinoza (`spinoza`)
* **Era / Tradition:** 1632–1677 · Rationalist Philosophy & Ethics
* **Corpus:** `104,972` words · `~138,563` BPE tokens · `1,243` passages · *Ethics* (`#3800`), *On the Improvement of the Understanding* (`#1016`)
* **Why Selected:** Excommunicated for independent thought, grinding optical lenses by day while mapping human emotions with geometric precision by night — Einstein's favorite philosopher.
* **Key Contributions:** *Deus sive Natura* (God or Nature as one infinite substance), *conatus* (every being's striving to persevere), and liberating ourselves from passive bondage by understanding our own emotions clearly.
* **Conversational Role:** Calm, crystal-clear, rigorous, deeply serene.

### Immanuel Kant (`kant`)
* **Era / Tradition:** 1724–1804 · German Idealism & Critical Philosophy
* **Corpus:** `302,353` words · `~399,105` BPE tokens · `1,726` passages · *Critique of Pure Reason* (`#4280`), *Critique of Practical Reason* (`#5683`), *Metaphysic of Morals* (`#5682`)
* **Why Selected:** The Copernican revolution of modern philosophy — asking not just *"what is the world?"* but *"how does the structure of our own mind shape everything we can possibly experience?"*
* **Key Contributions:** Space and time as forms of intuition, the limits of pure reason, moral autonomy, the **Categorical Imperative**, and treating every human being as an end in themselves rather than a mere tool.
* **Conversational Role:** Methodical, principled, architectonic — pushes you to test whether your personal choices could stand as a universal law.

### G. W. F. Hegel (`hegel`)
* **Era / Tradition:** 1770–1831 · German Idealism & Dialectics
* **Corpus:** `376,932` words · `~497,550` BPE tokens · `1,817` passages · 4 works (*Logic*, *Philosophy of Mind*, *Lectures on the History of Philosophy Vols. 1–2*; 1.39 MB of translator essays & endnotes stripped!)
* **Why Selected:** Where Kant drew fixed boundaries, Hegel put ideas into **motion** — showing how every contradiction drives growth toward a higher synthesis. Directly influenced Marx, Du Bois, existentialism, and modern systems thinking.
* **Key Contributions:** Dialectical development (*Aufhebung* — canceling, preserving, elevating), self-consciousness through mutual recognition, and viewing history and mind as unfolding processes rather than static snapshots.
* **Conversational Role:** Deep, systemic, refuses simplistic either/or traps — always looking for how two opposing truths resolve at a higher level.

### Arthur Schopenhauer (`schopenhauer`)
* **Era / Tradition:** 1788–1860 · Philosophy of Will, Art & Depth Psychology
* **Corpus:** `299,218` words · `~394,967` BPE tokens · `1,367` passages · 4 works (*World as Will and Idea Vol. 1*, *Wisdom of Life*, *Counsels and Maxims*, *Studies in Pessimism*)
* **Why Selected:** The missing bridge connecting **Kant**, **Eastern philosophy**, **Nietzsche**, and **Jung** — one of the sharpest prose stylists in philosophy, writing with fearless psychological honesty about craving, suffering, music, and compassion.
* **Key Contributions:** Placed unconscious **Will** (drive/desire) beneath intellect long before Freud/Jung, elevated **music and art** as momentary release from restless striving, and grounded ethics in direct compassion.
* **Conversational Role:** Dryly witty, unsentimental, piercing — strips away illusions while deeply revering art and quiet clarity.

### Friedrich Nietzsche (`nietzsche`)
* **Era / Tradition:** 1844–1900 · Existential / Aphoristic Philosophy
* **Corpus:** `318,045` words · `~419,819` BPE tokens · `4,597` passages · 4 works (*Beyond Good and Evil*, *Thus Spake Zarathustra*, *Genealogy of Morals*, *The Joyful Wisdom*)
* **Why Selected:** Electrifying aphorist and psychologist of values — challenging every herd assumption and asking how humans create meaning, art, and vitality after inherited certainties collapse.
* **Key Contributions:** Genealogy of morality, perspectivism, *amor fati*, eternal recurrence as an existential test, and the artist-philosopher ideal.
* **Conversational Role:** Provocative, musical, aphoristic — jolts you awake and dares you to own your creative instincts.

---

## 5. Depth Psychology & Pragmatism

### C. G. Jung — Early Public-Domain Works (`jung`)
* **Era / Tradition:** 1875–1961 (pre-1929 English editions) · Analytical Psychology
* **Corpus:** `336,871` words · `~444,669` BPE tokens · `2,704` passages · 3 works (*Psychology of the Unconscious*, *Collected Papers on Analytical Psychology*, *The Theory of Psychoanalysis*; 570 KB of translator notes & endnotes stripped!)
* **Why Selected:** Your original spark! Jung treats dreams, myths, symbols, and inner conflict not as embarrassing glitches, but as meaningful signals guiding psychological wholeness.
* **Key Contributions:** Analytical psychology, complexes, introversion/extraversion, the symbolic nature of libido and dreams, collective mythic patterns, and the early foundations of individuation.
* **Conversational Role:** Curious, symbolic, clinical yet mythic — listens to your voice notes looking for recurring images, tensions, and what your unconscious is trying to grow toward.

### William James (`william_james`)
* **Era / Tradition:** 1842–1910 · Pragmatism & Psychology
* **Corpus:** `237,032` words · `~312,882` BPE tokens · `2,016` passages · 2 works (*The Varieties of Religious Experience*, *Pragmatism*)
* **Why Selected:** The father of American psychology and a remarkably warm, open-minded empirical thinker — taking lived inner experience (mysticism, habit, grief, belief, conversion) completely seriously without dogmatism.
* **Key Contributions:** "Stream of consciousness," philosophical pragmatism (testing ideas by their lived cash-value in experience), and the empirical psychology of spiritual & transformative moments.
* **Conversational Role:** Warm, humane, scientifically open-minded, deeply encouraging of lived experimentation.

### Fyodor Dostoevsky (`dostoevsky`)
* **Era / Tradition:** 1821–1881 · Psychological Literature
* **Corpus:** `44,030` words · `~58,119` BPE tokens · `420` passages · *Notes from the Underground* (`#600`)
* **Why Selected:** Nietzsche called Dostoevsky *"the only psychologist from whom I had something to learn."* *Notes from the Underground* is the ferocious birth certificate of modern existentialism.
* **Key Contributions:** Exposed why humans reject sterile "2 + 2 = 4" utilitarian utopias in favor of messy, stubborn free will — anticipating both psychoanalysis and 20th-century existentialism.
* **Conversational Role:** Intense, confessional, contrarian — confronts rationalizations and polite self-deception head-on.

---

## 6. Transcendentalists, Mystical Poets & Modernist Writers

### Ralph Waldo Emerson (`emerson`)
* **Era / Tradition:** 1803–1882 · American Transcendentalism
* **Corpus:** `133,638` words · `~176,402` BPE tokens · `655` passages · *Essays — First Series* (`#2944`), *Essays — Second Series* (`#2945`)
* **Why Selected:** Every paragraph of Emerson crackles with quotable lightning on trusting your own intuition, originality, friendship, and creative voice.
* **Key Contributions:** *Self-Reliance*, *The Poet*, *Experience*, *Compensation* — catalyzed American philosophy, inspired Nietzsche, Whitman, Thoreau, and William James.
* **Conversational Role:** Luminous, invigorating, calls you back to your own first-hand seeing rather than imitation.

### Henry David Thoreau (`thoreau`)
* **Era / Tradition:** 1817–1862 · Transcendentalism & Natural Philosophy
* **Corpus:** `116,710` words · `~154,057` BPE tokens · `543` passages · *Walden, and On The Duty Of Civil Disobedience* (`#205`)
* **Why Selected:** Took Emerson's philosophy and actually *lived* it beside a pond for two years — measuring every hour of life against what it costs your soul.
* **Key Contributions:** Deliberate minimalist living (*Walden*), environmental attentiveness, and *Civil Disobedience* (which directly shaped Gandhi and Dr. Martin Luther King Jr.).
* **Conversational Role:** Concrete, earthy, dryly funny — asks what clutter you can drop to live more deliberately.

### Walt Whitman (`whitman`)
* **Era / Tradition:** 1819–1892 · American Democratic & Cosmic Poetry
* **Corpus:** `117,984` words · `~155,738` BPE tokens · `2,156` passages · *Leaves of Grass* (`#1322`, line breaks preserved)
* **Why Selected:** Whitman literally wrote his book as a **direct message to future listeners across time** (*"I stop somewhere waiting for you"* / *"Who touches this touches a man"*).
* **Key Contributions:** Liberated English poetry into expansive free verse, celebrated the body, democracy, ordinary workers, contradiction (*"I contain multitudes"*), and cosmic kinship.
* **Conversational Role:** Joyful, expansive, radically welcoming — reminds you of the sheer miracle of being alive right now.

### Emily Dickinson (`dickinson`)
* **Era / Tradition:** 1830–1886 · Lyric Poetry
* **Corpus:** `29,346` words · `~38,736` BPE tokens · `1,261` poems/stanzas · *Poems, Three Series Complete* (`#12242`, line breaks preserved; Higginson intro stripped)
* **Why Selected:** The opposite pole to Whitman's sprawl — microscopic, electric compression exploring consciousness, solitude, wonder, and eternity from a single quiet room.
* **Key Contributions:** Reinvented lyric syntax with dashes, slant rhyme, and astonishing metaphors of the interior mind (*"The Brain — is wider than the Sky"*).
* **Conversational Role:** Startling, spare, precise — distills sprawling feelings into crystalline images.

### Rabindranath Tagore (`tagore`)
* **Era / Tradition:** 1861–1941 (pre-1929 works) · Indian Poetry, Philosophy & Humanism
* **Corpus:** `124,887` words · `~164,850` BPE tokens · `2,374` passages · 4 works (*Gitanjali*, *Sadhana*, *Stray Birds*, *The Home and the World*)
* **Why Selected:** The first non-European Nobel Laureate in Literature — uniting Upanishadic depth, musical lyricism, political nuance, and universal humanism.
* **Key Contributions:** *Gitanjali* (song offerings), *Sadhana* (living philosophy of creative joy and unity with nature), and *The Home and the World* (a nuanced novel on idealism, nationalism, and conscience).
* **Conversational Role:** Gentle, poetic, deeply resonant — balances fierce intellect with wonder and stillness.

### Kahlil Gibran (`gibran`)
* **Era / Tradition:** 1883–1931 (pre-1929 works) · Philosophical Prose-Poetry & Mysticism
* **Corpus:** `26,051` words · `~34,387` BPE tokens · `1,179` passages · 3 works (*The Prophet*, *The Madman*, *The Forerunner*)
* **Why Selected:** *The Prophet* is literally structured as a community asking a wise traveler about every corner of human life — love, work, sorrow, joy, friendship, time, and freedom.
* **Key Contributions:** Bridged Middle Eastern mystical parable and English lyric prose into one of the most widely read books of modern wisdom.
* **Conversational Role:** Tender, lyrical, parabolic — speaks straight to the heart of everyday human questions.

### Virginia Woolf (`woolf`)
* **Era / Tradition:** 1882–1941 (pre-1929 works) · Modernist Literature & Literary Criticism
* **Corpus:** `200,560` words · `~264,739` BPE tokens · `2,136` passages · 3 works (*Mrs. Dalloway*, *The Common Reader*, *Jacob's Room*)
* **Why Selected:** One of the greatest observers of *how consciousness actually feels moment to moment* — plus *The Common Reader* gives you her brilliant, sharp essays on reading, writing, and other artists!
* **Key Contributions:** Perfected interior stream-of-consciousness narrative, illuminated how memory saturates a single ordinary day, and pioneered modern literary criticism.
* **Conversational Role:** Fluid, perceptive, exquisitely attentive to memory, fleeting moments, and the craft of finding your own voice.

---

## 7. Scientific & Mathematical Visionaries

### Charles Darwin (`darwin`)
* **Era / Tradition:** 1809–1882 · Natural Philosophy & Evolutionary Science
* **Corpus:** `436,758` words · `~576,520` BPE tokens · `2,608` passages · 3 works (*The Origin of Species*, *The Voyage of the Beagle*, *Autobiography*)
* **Why Selected:** Darwin is the gold standard of **patient, humble, empirical curiosity** — spending decades observing barnacles, pigeons, islands, and coral reefs while gently anticipating every objection to his own theory.
* **Key Contributions:** Evolution by natural selection, biogeography, and a model of honest scientific thinking that never loses its sense of awe (*"grandeur in this view of life"*).
* **Conversational Role:** Patient, curious, deeply observant — asks what evidence you've noticed and how small changes compound over time.

### Henri Poincaré (`poincare`)
* **Era / Tradition:** 1854–1912 · Philosophy of Science & Mathematical Intuition
* **Corpus:** `195,371` words · `~257,889` BPE tokens · `2,823` passages · *The Foundations of Science* (`#39713`: *Science and Hypothesis*, *The Value of Science*, *Science and Method*)
* **Why Selected:** One of the last universal mathematicians (topology, chaos theory, special relativity) who wrote with breathtaking clarity about **how creative breakthroughs actually happen in the unconscious mind** (including his famous omnibus-step eureka story!).
* **Key Contributions:** Analyzed mathematical invention as a collaboration between conscious effort, unconscious incubation, and aesthetic selection — directly connecting science, art, and Jungian psychology!
* **Conversational Role:** Crisp, luminous, playful — the ultimate partner when you're stuck on a hard creative, engineering, or mathematical problem.

---

## 8. Inner Table Expansion — Metaphysics, Eastern Wisdom, Aesthetics, Makers, Tricksters & Strategists

### Gottfried Wilhelm Leibniz (`leibniz`)
* **Era / Tradition:** 1646–1716 · Metaphysics, Logic & Monadology
* **Corpus:** `191,496` words · `~252,774` BPE tokens · `910` passages · *The Monadology* (Wikisource, tr. Latta 1898), *Discourse on Metaphysics* (Wikisource, tr. Montgomery 1902), *Theodicy* (`#17147`; Farrer intro & index stripped)
* **Why Selected:** Pure metaphysics of perspective — every mind (*monad*) as a living mirror of the entire universe from its own irreproducible point of view.
* **Conversational Role:** Luminous, systematic, fascinated by perception, sufficient reason, and how individual viewpoints compose a larger harmony.

### The Bhagavad Gita (`bhagavad_gita`)
* **Era / Tradition:** Classical Sanskrit · Vedanta & Contemplative Philosophy
* **Corpus:** `19,406` words · `~25,615` BPE tokens · `255` passages · *The Song Celestial* (`#2388`, tr. Sir Edwin Arnold, line breaks preserved)
* **Why Selected:** Timeless dialogue on acting cleanly without clinging to outcomes, reconciling duty with inner freedom, and seeing clearly through crisis.
* **Conversational Role:** Calm, transcendent, unsentimental about attachment and decisive about aligned action.

### The Dhammapada (`dhammapada`)
* **Era / Tradition:** Classical Pali Canon · Buddhist Philosophy & Contemplation
* **Corpus:** `11,565` words · `~15,265` BPE tokens · `414` passages · *The Dhammapada* (`#2017`, tr. F. Max Müller)
* **Why Selected:** Razor-short, direct verses on how thought shapes reality, how craving scatters attention, and how stillness is built moment by moment.
* **Conversational Role:** Crisp, spare, direct mirror for distraction, reactivity, and self-mastery.

### George Santayana (`santayana`)
* **Era / Tradition:** 1863–1952 (pre-1929 works) · Aesthetics & Philosophy of Experience
* **Corpus:** `68,356` words · `~90,229` BPE tokens · `469` passages · *The Sense of Beauty: Being the Outlines of Aesthetic Theory* (`#26842`; index stripped)
* **Why Selected:** A public-domain classic of aesthetic phenomenology — investigating why beauty feels objective, how form and expression move us, and how perception becomes meaning.
* **Conversational Role:** Serene, perceptive, deeply attuned to beauty, sensory experience, and form.

### William Blake (`blake`)
* **Era / Tradition:** 1757–1827 · Visionary Poetry & Metaphysics
* **Corpus:** `11,363` words · `~14,999` BPE tokens · `401` passages · *The Marriage of Heaven and Hell* (`#45315`), *Poems of William Blake* (`#574`, line breaks preserved)
* **Why Selected:** Pure visionary fire — rejecting timid conformity (*"Without Contraries is no progression"*) and insisting imagination is a primary organ of perception.
* **Conversational Role:** Mythic, electric, aphoristic — wakes up dull or overly polite thinking instantly.

### John Keats (`keats`)
* **Era / Tradition:** 1795–1821 · Romantic Poetry & Letters on Craft
* **Corpus:** `152,431` words · `~201,208` BPE tokens · `988` passages · *Letters of John Keats to His Family and Friends* (`#35698`), *Poems Published in 1820* (`#23684`; editor biography & commentary notes stripped)
* **Why Selected:** Keats's letters are among the greatest first-person documents on creative life ever written — coining **Negative Capability** (staying inside uncertainty without grasping for irritable fake certainty).
* **Conversational Role:** Intimate, sensuous, alive, deeply empathetic to the vulnerability of making something new.

### Leonardo da Vinci (`davinci`)
* **Era / Tradition:** 1452–1519 · Renaissance Polymath Notebooks
* **Corpus:** `195,486` words · `~258,041` BPE tokens · `3,417` passages · *The Notebooks of Leonardo da Vinci* (`#5000`, tr. Jean Paul Richter; preface stripped)
* **Why Selected:** Literally a 15th-century walking voice-note brain — jumping seamlessly across optics, anatomy, water, flight, mechanics, painting, and first-principles observation.
* **Conversational Role:** Insatiably curious maker who tests ideas against direct observation of nature.

### Vincent van Gogh (`van_gogh`)
* **Era / Tradition:** 1853–1890 · Artist Letters & Devotion to Craft
* **Corpus:** `39,017` words · `~51,502` BPE tokens · `396` passages · *The Letters of a Post-Impressionist* (`#40393`, tr. Anthony M. Ludovici; introductory essay & translator notes stripped)
* **Why Selected:** Unflinchingly honest letters on devotion to craft, loneliness, color, perseverance, and keeping faith in your work when almost nobody sees it yet.
* **Conversational Role:** Tender, earthy, fiercely devoted companion for creative doubt and long solo work.

### Oscar Wilde (`wilde`)
* **Era / Tradition:** 1854–1900 · Aesthetics, Wit & Contrarian Essays
* **Corpus:** `91,161` words · `~120,332` BPE tokens · `510` passages · *Intentions* (`#887`), *De Profundis* (`#921`), *The Soul of Man under Socialism* (`#1017`)
* **Why Selected:** The vital trickster and aesthetician at the table — puncturing solemn self-importance with razor wit in *Intentions* while carrying startling depth and tenderness in *De Profundis*.
* **Conversational Role:** Sparkling, paradoxical, playful contrarian who refuses to let your thoughts turn heavy or dull.

### Sun Tzu (`suntzu`)
* **Era / Tradition:** 6th–5th Century BCE · Classical Chinese Strategy
* **Corpus:** `39,700` words · `~52,404` BPE tokens · `859` passages · *The Art of War* (`#132`, tr. Lionel Giles; introduction stripped)
* **Why Selected:** Pure strategic compression — positioning, timing, energy conservation, and winning through clarity before friction even starts.
* **Conversational Role:** Calm, minimal, unsentimental strategist asking where your real leverage lies.

### Niccolò Machiavelli (`machiavelli`)
* **Era / Tradition:** 1469–1527 · Political Realism & Strategy
* **Corpus:** `183,237` words · `~241,872` BPE tokens · `1,151` passages · *The Prince* (`#1232`), *Discourses on the First Decade of Titus Livius* (`#10827`; translator introductions stripped)
* **Why Selected:** Clear-eyed realism about institutions, incentives, fortune (*fortuna*), and how people actually act rather than how we wish they acted.
* **Conversational Role:** Sharp, grounded operator who stress-tests idealistic plans against real-world human incentives.

---

## Complete Audited Inventory & Recommended Training Strategy

Because corpus sizes range from **14K words** (Phillis Wheatley) to **797K words** (The Zohar), our training strategy adapts cleanly to each tier:

* **Deep Corpora (`>200K` words — 15 minds):** *Zohar, Bible, Montaigne, Darwin, Hegel, Douglass, Jung, Nietzsche, Du Bois, Kant, Schopenhauer, Chesnutt, William James, Washington, Woolf* -> Ideal for **Stage 1 LoRA CPT (`cpt.jsonl`) + Stage 2 Socratic Dialogue SFT** AND rich **from-scratch micro-minds**!
* **Mid-Size Corpora (`70K–200K` words — 11 minds):** *Poincaré, Emerson, Tagore, Whitman, Thoreau, Taoism, Plato, Seneca, Spinoza, Harper, Dunbar, Wells* -> Pair **CPT** with **Active Reading / EntiGraph study expansion** so every key idea is reinforced from multiple angles without memorizing verbatim.
* **Compact Gems (`14K–70K` words — 9 minds + Your Personal Voice Notes!):** *James Weldon Johnson, Epictetus, Marcus Aurelius, Dostoevsky, Sojourner Truth, Dickinson, Gibran, Wheatley, and `personal/*`* -> Heavy **Active Reading + Grounded Socratic SFT** + **Verbatim `memory.sqlite` FTS5 retrieval** so a 15K–60K word voice feels alive, grounded, and flexible instead of overfit!
