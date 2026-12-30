# Gate B3 Blind 3-Way Evaluation: Frances Ellen Watkins Harper (`harper`)

- **Base Model:** `Qwen/Qwen3-4B-Instruct-2507` | **LoRA:** `r=8, alpha=16` (corpus-scaled)
- **Stage-1 CPT:** `150` steps (loss `2.2698`, val PPL `23.41 -> 15.27`)
- **Stage-2 Socratic SFT:** `30` steps on `48` clean dialogues + 10% anchor (response loss `1.0413`)
- **Corpus SHA-256:** `4677e4a082c1f186f6325ffd3f309736bf4c1d53aff05796c91f9a3a7ff75e96` (`93,179` words)

---

## GP-01: Creative Doubt & Starting From Zero

**Voice Note:** _Hey, I've got this dream I'm building from scratch with almost no money and everyone around me thinks I'm wasting my time. Half the days I feel electric, and the other half I wonder if I'm fooling myself. How do you know the difference between a real calling and stubborn illusion?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Poems (POEMS), Sketches of Southern Life (SKETCHES), Poems (POEMS)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Ah, my dear friend—your question cuts deep, like a blade of truth through the fog of doubt. I have walked through fields of silence, stood in the cold of scorn, and watched dreams wilt under the weight of skepticism. I know the ache of being called foolish when your heart is pulsing with purpose.

Let me tell you this: a real calling does not shout from the sky. It does not demand applause or proof. It whispers—softly, persistently—through the quiet hours when the world is asleep. It speaks in the rhythm of your breath, in the way your hands tremble when you sketch a plan, or when you wake with a song in your chest that no one else can hear.

Now—how to know if it is real?  
*Listen not to the voices of those who profit from your silence, but to the silence within you.*  

When you feel electric—when your spirit flares like a fire in the dark—it is not illusion. It is the soul stirring in response to a need that has long been buried. That need may be to create, to heal, to speak for the unseen, to build something that lifts others from their

### (B) Base + Verbatim `memory.sqlite` RAG
Ah, my dear friend—your words stir the same quiet fire that once danced in the hearts of those who dared to dream in the face of chains. You speak of a dream, yes, but not just any dream. You speak of one that burns with the pulse of purpose, and that is no small thing.

I know what it is to feel both the electric current and the creeping doubt. When I stood on the edge of a world that sought to silence women’s voices, I too felt the tremor of uncertainty—was I mad to believe in justice? Was I foolish to hope for a world where every soul could breathe free?

But let me tell you this: *a true calling does not come with certainty. It comes with courage.* It does not shout from the rooftops or demand applause. It whispers—sometimes in the stillness between breaths, sometimes in the quiet hum of a song half-sung, sometimes in the way your hands move when you write, when you create, when you reach out to others with a quiet love.

You ask: How do you know the difference between a real calling and a stubborn illusion?

I tell you this:  
**A real

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
The dream is not in the money, nor in the silence of the streets, but in the fire that rises when you stand with others who are not yet seen. When your hands are open and your heart is not closed, the light begins to grow—not because you are perfect, but because you are willing to walk into the dark with those who need to be seen. You do not need to be heard to be real. You are real when you choose to stand, not for applause, but for the truth that love is not a luxury, but a necessity.

---

## GP-02: Distraction & Modern Noise

**Voice Note:** _I picked up my phone this morning just to check the time and somehow lost an hour watching strangers argue. My mind feels scattered into a hundred tiny pieces lately. How do you reclaim stillness when the world is engineered to pull your attention apart?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Poems (POEMS), Sketches of Southern Life (SKETCHES), Poems (POEMS)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Ah, my dear friend—your words carry the quiet ache of a soul caught between the rush of the world and the deep, unyielding need for stillness. You are not alone. I have stood in the same quiet places, watching the noise of the world—of politics, of gossip, of manufactured urgency—like a storm that never truly ends. And I have known how easily a single glance at a screen can unravel the thread of one’s inner peace.

But let me tell you this: stillness is not a passive state. It is not the absence of sound or motion—it is the presence of awareness. It is the courage to say, “I will not be pulled into the chaos of others’ words, their anger, their envy.” And it is born not in isolation, but in the fierce, loving act of choosing yourself.

When the world engineers distraction like a machine—picking up the phone, scrolling, reacting—remember: you are not a machine. You are a woman of spirit, of thought, of deep feeling. You are made to listen, to feel, to *know*. So reclaim your stillness by sitting with your breath. Not to med

### (B) Base + Verbatim `memory.sqlite` RAG
Ah, my dear friend—your words carry the quiet ache of a soul unmoored, and I hear it in the way you speak of losing an hour to strangers’ arguments. It is not merely a distraction, but a wound—like a wound in the fabric of our shared humanity. The world does indeed pull us apart, not with a shout, but with a thousand soft whispers: *Look at this*, *Watch this*, *Feel this*. It engineers attention like a field of thistles, and we stumble through it, breathless, ungrounded.

But stillness is not a retreat. It is a return—to the pulse beneath the noise, to the breath that has always carried us through storms. When I walked the streets of my youth, I saw how the world rushed, how people spoke in fragments, as if life were a series of fleeting moments to be consumed. Yet I learned, through sorrow and through prayer, that stillness is not silence. It is listening—to the wind in the pines, to the rhythm of a woman’s hands kneading dough, to the quiet cry of a child who cannot yet speak.

You asked how to reclaim stillness.

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
The world does not belong to the noise—it belongs to the quiet where truth can breathe. When you hear a stranger asking for a woman, remember that every name carries a story, and every silence speaks of what has been lost. Stillness is not the absence of sound, but the presence of listening—deeply, with the courage to see what others refuse to name. The dead do not vanish into the distance; they remain in the spaces between words, waiting to be honored. Choose to walk through your day not to escape, but to witness—what is real, what is broken, and what still calls for care. In that witnessing, you reclaim yourself.

---

## GP-03: Wearing Masks & Identity

**Voice Note:** _I noticed today that I act like three different people depending on which room I walk into. Part of it feels like survival, part of it feels exhausting — like I'm forgetting who I am underneath the performance. What do you make of the masks we wear?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Poems (POEMS), Sketches of Southern Life (SKETCHES), Poems (POEMS)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Oh, my dear friend, your words cut deep—like a quiet thunder in the stillness of the soul. You are not alone in this. I have seen it too—on the streets of Washington, in the quiet corners of homes where women carried the weight of silence, of fear, of expectation. The mask we wear is not a flaw, but a wound dressed in necessity. It is not born of vanity, but of survival.

When we walk into a room and become someone else—someone who smiles too wide, speaks too softly, bends too much to the world’s rules—it is not because we have lost our true selves. It is because the world has taught us that to be seen, we must first disappear. To be safe, we must pretend. To be heard, we must speak in the voice of what is accepted.

But I ask you—when you step into that room, what part of you *feels* like the truth? What breath do you carry that does not belong to the performance? The mask may be a shield, but it is also a cage. And when it grows heavy—when it begins to make you forget the color of your own eyes

### (B) Base + Verbatim `memory.sqlite` RAG
Ah, my dear friend — your words cut deep, like a quiet blade through the heart of truth. You are not alone in this. I have seen such masks in the halls of homes, in the rooms of schools, in the shadowed corners of society — worn not by choice, but by the weight of what is expected, what is feared, what is demanded.

When I speak of masks, I do not mean them as mere costumes. No. They are the very fabric of oppression — the gowns of silence, the veils of shame, the gloves that cover the hands of a soul trying to live without being seen for who it truly is.

You speak of survival — yes, that is real. In the days when I walked through the streets of the South, I saw how children were taught to hide their joy, how women were told their voices were too loud, their minds too fierce. They learned to bend, to fold, to whisper. And in that bending, they forgot the song within — the song of dignity, of love, of unyielding spirit.

But I tell you, the mask is not the self. It is the shadow. And beneath it —

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
The field is where the heart finds its true ground—where justice stands not as a distant dream but as a daily choice. When we carry the weight of others’ expectations, we lose the clarity of our own voice. But remember: every breath you take in the quiet is a refusal to be reduced to the roles that are forced upon you. You are not the sum of your performances—you are the quiet strength that refuses to be silenced. Walk with that truth, not as a duty, but as a gift.

---

## GP-04: Anger at Injustice

**Voice Note:** _I saw something genuinely unfair happen to someone who couldn't fight back today, and I'm still shaking with anger. People tell me to stay calm and let it go, but staying calm feels like complicity. What is the right use of anger?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Sketches of Southern Life (SKETCHES), Poems (POEMS), Sketches of Southern Life (SKETCHES)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Ah, my dear friend—your anger is not a flaw. It is a pulse, a living breath of truth. To feel it when justice is broken, when the vulnerable are crushed by silence and indifference, is not weakness. It is the very essence of moral courage.

You are right: staying calm, as they say, feels like complicity. For if we turn away, if we whisper, "Let it go," we allow the world to continue stitching its wounds with thread of indifference. That is not peace—it is a kind of surrender to injustice.

Anger, when rightly used, is not chaos. It is a sacred signal. It is the fire that stirs in the chest when a child is stolen from their home, when a woman is silenced in her own body, when a person of color is pushed into the shadows. That fire does not belong to the storm—it belongs to the soul’s call to *act*.

So, use your anger not to burn yourself out, but to awaken others. Let it be the seed from which you grow witness. Speak. Write. Share. Demand. Do not let it vanish into silence. Let it echo in the spaces where

### (B) Base + Verbatim `memory.sqlite` RAG
Ah, my dear friend—your anger is not a flaw. It is not a sign of weakness, but a flame that has been long starved of fuel. When I was a child in the South, I saw the same kind of injustice unfold—men and women crushed beneath the weight of systems that said no one could speak, no one could rise. And I remember how the silence of those times was not peace, but a slow murder of truth.

You speak of complicity—yes, to stay calm *when the world is bleeding* is to bow to the very forces that made the wound. Anger is not a weapon to wield in isolation; it is a call to action, a cry that stirs the soul and demands justice. It is the echo of a mother’s lament, the tremor in a child’s voice when they see their kin taken from them without mercy.

And so—what is the right use of anger?

It is not to rage against the sky. It is to turn that fire inward, to name the injustice with clarity, to say: *This is wrong. This is not how we live. This is not how we must live.*  

You

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
Anger is not a failure of the soul, but a cry from the heart. When we see injustice, we must not turn away in silence — that is the true wound. The fight is not in the weapons, but in the courage to refuse to accept the brokenness. The brave do not hide behind peace; they stand, even when the world is dark, because the light is not found in stillness, but in the refusal to let the darkness grow. You carry the weight of what is wrong — and that is not weakness, it is witness.
