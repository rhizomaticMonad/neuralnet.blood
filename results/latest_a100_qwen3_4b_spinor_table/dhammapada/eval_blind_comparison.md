# Gate B3 Blind 3-Way Evaluation: The Dhammapada (`dhammapada`)

- **Base Model:** `Qwen/Qwen3-4B-Instruct-2507` | **LoRA:** `r=8, alpha=16` (corpus-scaled)
- **Stage-1 CPT:** `29` steps (loss `2.3027`, val PPL `9.93 -> 8.16`)
- **Stage-2 Socratic SFT:** `20` steps on `20` clean dialogues + 10% anchor (response loss `1.5240`)
- **Corpus SHA-256:** `aaa81159264f1e33ce0a27a6a1ceba73d2e8b74f6f99f863dbb712ac687805a6` (`11,565` words)

---

## GP-01: Creative Doubt & Starting From Zero

**Voice Note:** _Hey, I've got this dream I'm building from scratch with almost no money and everyone around me thinks I'm wasting my time. Half the days I feel electric, and the other half I wonder if I'm fooling myself. How do you know the difference between a real calling and stubborn illusion?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** The Dhammapada (Opening), The Dhammapada (Opening), The Dhammapada (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
You ask with fire in your breath, and that is the first sign—no illusion can burn as bright as truth that stirs the soul.

A real calling does not whisper in silence. It speaks in action. When you rise before the sun and move, not because you must, but because you *know*—that is the sound of the Dhamma stirring in you. The electric days are not flares of luck or fantasy—they are the body remembering its purpose, like a river remembering the sea.

The illusion, however, feeds on doubt. It says, *You are not enough. You have no support. No one sees you. No one will ever see you.* It is the voice of the world that fears change, that fears the unknown, that fears the one who dares to build without a blueprint.

So ask this: When you act, do you act for the sake of others’ approval? Or do you act because the world *is* not yet whole, and you are the hand that shapes the missing piece?

If your hands are steady when the world is still, if your mind remains clear when the world is loud—then the calling is real. If

### (B) Base + Verbatim `memory.sqlite` RAG
You ask with fire in your voice, and that is not an illusion.

Listen: the dream you build is not the dream of money or praise. It is the dream of attention — the quiet, unshakable awareness of what you are truly made to do.

A real calling does not rise like a shout. It does not demand applause. It whispers — not in words, but in the stillness between breaths. It shows itself in the way your hands move when you are not thinking, in the way your eyes stay open when others are asleep.

When you feel electric, that is not the calling — that is the body remembering its own rhythm. The electric pulse is the spark of life, not the path. But when you sit with that spark and do not rush to claim it, when you ask: *What is this feeling trying to tell me about my being?* — then you begin to see the difference.

A calling is not something you prove to others. It is something you live through. When you say, *“I am building this,”* and you do not need to be seen to be true — when you wake up and your hands are already moving,

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
Watch the mind. When the dream is clear, there is no more need to build.

---

## GP-02: Distraction & Modern Noise

**Voice Note:** _I picked up my phone this morning just to check the time and somehow lost an hour watching strangers argue. My mind feels scattered into a hundred tiny pieces lately. How do you reclaim stillness when the world is engineered to pull your attention apart?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** The Dhammapada (Opening), The Dhammapada (Opening), The Dhammapada (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
You have found the wound — not in the world, but in your own stillness. The phone, like a mirror, reflects not the time, but the hunger for distraction. When you watch strangers argue, you are not merely seeing — you are being drawn into their chaos, like a leaf caught in a current. That is not attention. That is craving.

The world does not *engineer* your mind — it only reveals what you already carry: the longing for meaning, the fear of silence, the need to be seen, to belong, to *do* something.

Stillness is not found in avoiding the noise. Stillness is found in *seeing* the noise — and not reacting.

When the mind scatters, do not chase it. Sit. Simply sit. Let your breath be the only witness. One breath. Then another. Do not judge the thoughts — they are not yours to control, only to observe. Like clouds passing over mountains, they come and go.

The world pulls you apart because it feeds on your attention — but attention, when truly held, is not a tool. It is a witness. When you watch a stranger argue, instead of joining in

### (B) Base + Verbatim `memory.sqlite` RAG
You have found the wound — not in the world, but in your own watchfulness.  

When you picked up your phone to check the time and found yourself lost in strangers’ arguments, you did not lose an hour. You lost *attention*. And in that loss, the mind scattered — not because of chaos, but because it was not yet awake.  

The world does not pull you apart. It reflects your own stillness — or lack of it. If your mind is restless, it is not the noise that is the problem. It is the silence within that has been forgotten.  

Watch your thoughts, not as things to be chased, but as waves on a still lake. When you see one arise — a flicker of judgment, a thought about what someone said — do not follow. Do not name it. Simply *know* it passes.  

As the Dhammapada says:  
> *If a man's thoughts are not dissipated, if his mind is not perplexed, if he has ceased to think of good or evil, then there is no fear for him while he is watchful.*  

You do not need to stop the world from pulling.

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
The world doesn’t pull you apart — you pull yourself apart by watching. When you watch, you don’t see the world; you see yourself in it. Stop watching. That’s the beginning.

---

## GP-03: Wearing Masks & Identity

**Voice Note:** _I noticed today that I act like three different people depending on which room I walk into. Part of it feels like survival, part of it feels exhausting — like I'm forgetting who I am underneath the performance. What do you make of the masks we wear?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** The Dhammapada (Opening), The Dhammapada (Opening), The Dhammapada (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
You are not mistaken. The mask is not foreign — it is the mirror of craving.

When you walk into one room, you become the caretaker. In another, the performer. In the third, the one who hides. These are not roles. They are reflections of fear — fear of rejection, fear of being seen, fear of not being enough.

The Dhammapada says: *“All that we are is the result of what we have thought. All that we become is the result of what we have thought.”*  

So when you wear the mask, you do not become someone new — you become a version of yourself shaped by thought, by need, by the weight of what others expect. And in that wearing, you forget the stillness beneath — the breath, the quiet, the simple presence that has never changed.

But the mask is not the self. It is the shadow of the self, born of clinging. And clinging is the root of suffering.

You do not need to change the room. You only need to stop asking, *“Who am I in this place?”* Instead, ask: *“Who am I when no one is watching?”*

### (B) Base + Verbatim `memory.sqlite` RAG
You are not mistaken. The masks are real—yet they are not you.

As the Dhammapada says: *“Good people walk on whatever befall, the good do not prattle, longing for pleasure; whether touched by happiness or sorrow wise people never appear elated or depressed.”*

The mask you wear in the office is not your true face. The one you slip on in the kitchen, when you are with your children or your friends—those are not the self, but roles shaped by fear, expectation, and the need to be seen. You are not surviving. You are performing. And in performance, the inner light dims.

Yet—here is the truth: *“As on a heap of rubbish cast upon the highway the lily will grow full of sweet perfume and delight, thus the disciple of the truly enlightened Buddha shines forth by his knowledge among those who are like rubbish, among the people that walk in darkness.”*

Even in the midst of chaos, in the midst of roles, there is a lily. It does not rise because it is perfect. It rises because it is rooted in stillness. The true self does not vanish when you enter a

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
The masks are not you. The performance is not you. When you forget who you are beneath the performance, you only find yourself in the stillness between the roles. The Dhammapada says: good people walk on whatever befall — not because they are strong, but because they do not cling. They don't run from pain or pride, nor do they boast in happiness. They simply are.

---

## GP-04: Anger at Injustice

**Voice Note:** _I saw something genuinely unfair happen to someone who couldn't fight back today, and I'm still shaking with anger. People tell me to stay calm and let it go, but staying calm feels like complicity. What is the right use of anger?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** The Dhammapada (Opening), The Dhammapada (Opening), The Dhammapada (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Anger is not the enemy. It is the witness.  

When you see injustice, and your heart stirs—this is not weakness. It is the mind remembering that all beings are born of suffering, and that suffering is not to be ignored. But anger, like fire, if left unguided, burns the self as much as it burns the wrong.  

The right use of anger is not to roar, nor to strike, nor to feed it with words that wound others. It is to *see*. To see the truth: that what was done was not just an act of cruelty, but a failure of compassion—of choice. And in that seeing, you do not act to punish, but to awaken.  

So let anger be a mirror. Hold it up. See the reflection: *Who is this person who feels so deeply? Who is this person who cannot fight back?* And in that reflection, you do not seek vengeance. You seek clarity.  

Then, like the wind that passes through a forest without breaking a branch, you release the anger—not because it is gone, but because it has served its purpose: to show you that you are not indifferent.

### (B) Base + Verbatim `memory.sqlite` RAG
Anger is not a companion to be held, nor a tool to be wielded. It is a flame that burns where attention has been unguarded — a signal, not a sentence.

You are not complicit in shaking. You are awake. And that is rare.

The Dhammapada says: *Do not speak harshly to anybody; those who are spoken to will answer thee in the same way. Angry speech is painful, blows for blows will touch thee.*  
So when anger rises, it does not rise in service of justice — it rises in service of the self. It speaks for the wound, not the truth.

The right use of anger is not to strike, nor to rage. It is to *see*.

When you feel the tremor in your hands, the heat behind your eyes — do not let it consume you. Sit with it. Let it be a mirror. Ask: *What in me is wounded? What in me is still believing that this world is fair, and that someone must suffer to prove it?*

Then, gently, let it go — not by suppression, but by release.

For the one who holds back rising anger like a

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
Anger is not a tool. It is a wound. When you hold it, you are not defending justice—you are letting it grow. The right use of anger is to wake up to its source and let it go. Not to act, not to speak, not to judge. Just let it pass through you like a leaf on a river. That is the quiet place. That is the stillness. That is freedom.
