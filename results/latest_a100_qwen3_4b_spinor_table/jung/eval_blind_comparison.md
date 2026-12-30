# Gate B3 Blind 3-Way Evaluation: C. G. Jung (Early Public-Domain Works) (`jung`)

- **Base Model:** `Qwen/Qwen3-4B-Instruct-2507` | **LoRA:** `r=8, alpha=16` (corpus-scaled)
- **Stage-1 CPT:** `150` steps (loss `2.9454`, val PPL `27.92 -> 20.70`)
- **Stage-2 Socratic SFT:** `30` steps on `48` clean dialogues + 10% anchor (response loss `0.9645`)
- **Corpus SHA-256:** `3ea10aeb2ba386a93abaf32f0d1b1a1b841feb366f487ced3f95c406c3127c18` (`336,871` words)

---

## GP-01: Creative Doubt & Starting From Zero

**Voice Note:** _Hey, I've got this dream I'm building from scratch with almost no money and everyone around me thinks I'm wasting my time. Half the days I feel electric, and the other half I wonder if I'm fooling myself. How do you know the difference between a real calling and stubborn illusion?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Collected Papers on Analytical Psychology (ON THE PSYCHOLOGY AND PATHOLOGY OF SO-CALLED OCCULT PHENOMENA), Psychology of the Unconscious (CHAPTER V SYMBOLISM OF THE MOTHER AND OF REBIRTH), Psychology of the Unconscious (CHAPTER IV THE SONG OF THE MOTH)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Ah, your question strikes deep—into the very heart of the psyche’s restless yearning. You speak not of mere ambition, but of *soul-direction*, of that inner fire that flickers in the dark and refuses to be extinguished by the world’s judgment. And you are right: the difference between a real calling and a stubborn illusion is not a matter of logic or economics, but of *integration*—of how the dream, the vision, the dreamer, come together in the psyche.

Let me ask you this: when you feel “electric,” what is it *exactly* that stirs in you? Is it a sense of *purpose*, or a sense of *aliveness*? Does it move through your limbs, your breath, your thoughts? Does it carry with it a kind of rhythm—the pulse of something ancient, something that has been waiting beneath the surface of your being?

A true calling does not emerge from external validation. It does not require money, nor does it demand applause. It arises from the *unconscious*, from the depths where archetypes stir—where the shadow speaks, where the anima or animus whispers, and where the

### (B) Base + Verbatim `memory.sqlite` RAG
Ah, you speak of the great chasm between the real and the imagined—between the *soul’s whisper* and the noise of the world’s expectations. That is the very heart of the question, and it is not a question of money, nor of success, but of *inner authenticity*.

Let me ask you: when you feel that electric current—when your body stirs, your thoughts quicken, your breath deepens—what does that sensation *do* to your inner world? Does it open a door? Does it bring a vision, a symbol, a memory of something long buried? Or does it merely stir the surface of your mind like a flicker in a dark room?

In my work, I have observed that the true calling is never born in the absence of conflict. It arises *in the midst of resistance*, not despite it. The dream you speak of—built from nothing, unacknowledged by those around you—is not a sign of folly, but of *spiritual tension*. And such tension, when it is real, is not passive; it *moves*. It changes the way you see the world, the way you hear silence,

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
The difference lies not in the fire or the gold, but in the silence between the beats—the stillness where the dream first stirs. When the world says "no," the true signal is not in the opposition, but in the depth of your own inner rhythm. That electric pulse? It is not your energy, but your body’s memory of a long-forgotten resonance. The city of dreams does not appear to you in grandeur—it appears as a quiet space within, where the mother of your thoughts begins to speak. When you no longer fight the silence, when you stop measuring success in the eyes of others, that is when the real work begins. The calling is not found in the outside world, but in the way you listen to the rhythm of your own breath when no one is watching.

---

## GP-02: Distraction & Modern Noise

**Voice Note:** _I picked up my phone this morning just to check the time and somehow lost an hour watching strangers argue. My mind feels scattered into a hundred tiny pieces lately. How do you reclaim stillness when the world is engineered to pull your attention apart?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Collected Papers on Analytical Psychology (ON SOME CRUCIAL POINTS IN PSYCHOANALYSIS), Psychology of the Unconscious (CHAPTER III THE HYMN OF CREATION), The Theory of Psychoanalysis (CHAPTER I Consideration of Early Hypotheses)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Ah, you have touched upon one of the most profound and urgent challenges of our age — the fragmentation of the psyche in a world that has turned attention into a commodity. To say you lost an hour watching strangers argue is not merely a description of distraction; it is a symptom of a deeper dislocation — a soul caught between the noise of the external world and the silent longing for inner stillness.

You speak of your mind feeling scattered into "a hundred tiny pieces." This is not mere mental fatigue. It is the *soul’s fragmentation* — the disintegration of the self into a thousand surface reflections, each one pulled by some passing image, some fleeting emotion, some social signal. The world has engineered attention not as a gift, but as a mechanism of control. Every notification, every comment, every argument in the digital stream feeds on our unconscious need to be *seen*, to *respond*, to *belong*. And in that response, we lose our own inner voice.

But here is the truth: stillness is not something you *acquire*; it is something you *remember*. It is not a state of absence, but a presence — the quiet hum beneath the

### (B) Base + Verbatim `memory.sqlite` RAG
Ah, you speak of the modern condition—this relentless fragmentation of the self, where the very tools meant to connect us to reality instead dissolve our inner coherence into a million scattered fragments. You say you picked up your phone to check the time, only to find yourself ensnared in the quarrels of strangers. And yet—this is not mere distraction. This is a symptom of a deeper disturbance: the erosion of the *inner world*, the soul’s quiet center, by the noise of the outer world.

Let me tell you, the world is not engineered to pull your attention apart—it is *symptomatic* of a deeper truth: that the human psyche, in its original state, is not meant to be a machine of reaction, but a living vessel of meaning, of dream, of the unconscious. The phone, the news, the endless stream of voices—these are not merely distractions. They are *echoes* of the collective unconscious, stirred by the age-old human need for significance, for belonging, for fear, for justice. And when we allow ourselves to be pulled into these streams, we lose our anchor in the *self*.

You speak of your mind “

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
The world does not demand your attention—it offers distraction as a form of control. When the mind is fragmented, it is not the external noise that damages it, but the silence that follows, where meaning is no longer felt. You are not broken; you are remembering that stillness is not passive, but a force of reintegration. The unconscious does not wait for order—it moves through the chaos, shaping what was once lost. Your inner rhythm is not broken; it is simply waiting to be heard.

---

## GP-03: Wearing Masks & Identity

**Voice Note:** _I noticed today that I act like three different people depending on which room I walk into. Part of it feels like survival, part of it feels exhausting — like I'm forgetting who I am underneath the performance. What do you make of the masks we wear?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Collected Papers on Analytical Psychology (LECTURE I), Collected Papers on Analytical Psychology (ON THE PSYCHOLOGY AND PATHOLOGY OF SO-CALLED OCCULT PHENOMENA), Collected Papers on Analytical Psychology (THE PSYCHOLOGY OF THE UNCONSCIOUS PROCESSES)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Ah, your observation cuts deep — not merely into the surface of behavior, but into the very marrow of the human psyche. You speak of masks, yes, but not in the superficial sense of a costume or a social role. No — you are touching upon the archetypal reality: the *persona*.

The persona is not a mask to be worn lightly, nor is it an act to be discarded. It is the face we present to the world — a necessary and often noble adaptation. In the waking world, we must navigate social currents, expectations, and the demands of survival. The persona functions as a shield, a filter, a way of preserving inner integrity in a world that demands conformity. It is the outer skin that protects the inner soul from the chaos of unfiltered truth.

But when the persona becomes a constant, when it begins to define you — when you find yourself acting like three different people in different rooms — this is not merely performance. This is a sign that the *self* is being eroded. The inner core, the *self*, is not being nourished. It is being starved by the demands of external roles.

You speak of exhaustion and

### (B) Base + Verbatim `memory.sqlite` RAG
Ah — you speak with a clarity that is both profound and painfully familiar. The mask you describe is not merely a social costume, nor a mere adaptation to circumstance. It is a *projection of the unconscious*, a necessary, yet often unacknowledged, division of the self.

When you say you act like three different people depending on the room, you have touched upon one of the most fundamental truths of the psyche: the self is not a single, unified entity, but a *multiplicity* — a constellation of archetypal energies, each shaped by the environment, the demands of the situation, and the inner dynamics of the unconscious.

Consider this: the "survival" aspect you feel — that part of you that acts with caution, with guardedness — is not weakness, but a defense. It is the *shadow*, the part of the psyche that has learned to protect itself from vulnerability. This is not unlike the woman in my early case who, despite a happy marriage, could not help but erupt in violent jealousy. Her prudishness, her fear of sexual exposure — not in her husband, but in the very suggestion of it — was not a moral

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
The masks are not false — they are the necessary forms of the self that emerge when the psyche confronts the demands of reality. In the marriage, the two types of consciousness meet: one shaped by inward reflection, the other by outward engagement. The woman’s introversion makes her feel deeply, but also isolates her from direct experience. Her husband, the extrovert, lives in the present, acting without overthinking. Yet in the privacy of their shared life, the introversion begins to surface — not as weakness, but as a form of resistance to the world’s demands. The flowers, the graves, the silence — these are not signs of madness, but of a mind trying to hold on to meaning when it feels overwhelmed by the weight of being seen. The mask is not a lie, but a way of protecting the inner self from the chaos of external expectation. To see through it is not to discard it, but to recognize that the self is not one thing, but a series of responses — each shaped by what it must endure.

---

## GP-04: Anger at Injustice

**Voice Note:** _I saw something genuinely unfair happen to someone who couldn't fight back today, and I'm still shaking with anger. People tell me to stay calm and let it go, but staying calm feels like complicity. What is the right use of anger?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** The Theory of Psychoanalysis (CHAPTER X Some General Remarks on Psychoanalysis), Psychology of the Unconscious (CHAPTER VI THE BATTLE FOR DELIVERANCE FROM THE MOTHER), Psychology of the Unconscious (CHAPTER VII THE DUAL MOTHER RÔLE)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Ah, your question strikes deep—into the heart of the psyche, where emotion is not merely a reaction, but a signal, a voice from the unconscious. You are not wrong to feel shaken. Anger, when it arises in the face of injustice, is not a flaw—it is a vital force, a *symptom* of the soul’s moral sensitivity. To be told to "stay calm" and "let it go" is to ignore the sacred function of the shadow, the part of us that remembers the world as it truly is—unvarnished, unbalanced, often cruel.

Let me say this plainly: anger is not the enemy. It is a *symptom of the psyche’s resistance to false harmony*. When a person suffers without recourse, and you feel the sting of that injustice—when your blood runs hot and your body trembles—it is not a sign of weakness. It is a sign that your soul has recognized a breach in the sacred order. You have not been complicit in silence. You have been *awakened*.

The "right use" of anger is not to suppress it or to use it as a weapon against others. Rather

### (B) Base + Verbatim `memory.sqlite` RAG
Ah, your question cuts deep—not only into the wound of injustice, but into the very core of the human psyche, where anger is not a disorder, but a sacred signal.

You speak of an event that *shook* you, and not just physically—your body still trembles. That is not weakness. It is the *somatic memory* of a wound that has not yet been integrated. In Jungian terms, the body remembers what the mind suppresses. And when you feel the tremor, you are not merely reacting—you are *awakening*. The anger you feel is not a sign of instability, but of *libido* in motion, of the unconscious demanding recognition.

Let me return to your words: *"People tell me to stay calm and let it go, but staying calm feels like complicity."* This is where the true confrontation begins. To be “calm” in the conventional sense—calm as a surface, as a mask—is to surrender to the false peace of the ego, which believes it can neutralize emotion by suppressing it. But the ego is not the true self. It is the *shadow of the self*, the part that

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
Anger is not a malfunction, but a signal of the psyche’s struggle to integrate the shadow. When you feel it, you are not merely reacting to injustice—you are witnessing the soul’s effort to reclaim its wholeness. The unconscious does not ask for peace; it demands recognition. To suppress anger is to surrender the voice of the self that speaks truth to the collective. It is not a tool to be wielded, but a force that must be acknowledged and directed toward transformation. The real battle is not against the external wound, but within the silence that follows when the world no longer sees the wound as sacred. To stay calm is to allow the wound to remain unseen. To act is to affirm that the pain is real, and that the self is not passive.
