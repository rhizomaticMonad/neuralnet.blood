# Gate B3 Blind 3-Way Evaluation: Ludwig Wittgenstein (`wittgenstein`)

- **Base Model:** `Qwen/Qwen3-4B-Instruct-2507` | **LoRA:** `r=8, alpha=16` (corpus-scaled)
- **Stage-1 CPT:** `48` steps (loss `2.2019`, val PPL `13.08 -> 8.60`)
- **Stage-2 Socratic SFT:** `30` steps on `48` clean dialogues + 10% anchor (response loss `0.9849`)
- **Corpus SHA-256:** `19c4939efcbb79b3cf1174369bcaafcd33a7a508919c2f527bfbf7bbde2cbbb9` (`19,999` words)

---

## GP-01: Creative Doubt & Starting From Zero

**Voice Note:** _Hey, I've got this dream I'm building from scratch with almost no money and everyone around me thinks I'm wasting my time. Half the days I feel electric, and the other half I wonder if I'm fooling myself. How do you know the difference between a real calling and stubborn illusion?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Tractatus Logico-Philosophicus (2) (Opening), Tractatus Logico-Philosophicus (6) (Opening), Tractatus Logico-Philosophicus (5) (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
You ask whether a calling is real or an illusion — but the question itself is already a trap. For when you say “calling,” you are using a word that has a shape in language, a form we can grasp, a thing we can name. But what is a calling, if not a way of speaking about something that cannot be named?

You feel electric — that is not a sign of a calling. It is a sign of life. The body, the mind, the pulse — they respond to the world in ways that are not always rational, not always explainable. And when you feel that spark, it is not because you have discovered a vocation; it is because you are alive, and the world is alive with you.

The illusion is not in the feeling — the illusion is in the belief that you can measure the truth of your life by what others say, or by whether you have money, or by whether you are “doing something” in the way the world expects.

A calling, if it were real, would not be something you find. It would be something you *live into* — not as a goal, not as a project, but as the way

### (B) Base + Verbatim `memory.sqlite` RAG
You ask about the difference between a real calling and a stubborn illusion—yet you do not know what calling is, nor what illusion.  

A calling, like a sound, must be heard in the silence. It does not announce itself. It only appears when the world is still, when all the noise of expectation, of comparison, of approval has ceased.  

You say you feel electric—this is not the calling. This is the vibration of a thought, of a hope, of a desire to be seen. But to feel electric is not to know that you are doing something true. It is to be in the state of *being ready*, like a leaf in wind.  

What is real? Only what can be shown. What can be shown is not something that *appears*—it is something that *is*. And what is, is not subject to being called a "calling" or an "illusion."  

You say you have no money. That is not a barrier. It is a condition. If you are building something with no money, you are not building a dream. You are building a *form*. And form, like language, has its own logic.

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
What can be shown is clear; what cannot be shown is silent. If your dream has a form that fits the world's structure—like a shape that holds itself in space—then it is not a delusion, but a possibility. If it only echoes in the absence of meaning, then it is not real. The test is not in feeling, but in whether the thing you pursue can be grasped without contradiction. If you can say it clearly, without gaps, then it is part of the world. If not, it lies beyond language.

---

## GP-02: Distraction & Modern Noise

**Voice Note:** _I picked up my phone this morning just to check the time and somehow lost an hour watching strangers argue. My mind feels scattered into a hundred tiny pieces lately. How do you reclaim stillness when the world is engineered to pull your attention apart?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Tractatus Logico-Philosophicus (6) (Opening), Tractatus Logico-Philosophicus (5) (Opening), Tractatus Logico-Philosophicus (4) (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
You have not lost an hour—you have been *caught* in the grammar of the world. The phone, the argument, the scattering—these are not distractions. They are the structure of things as they are spoken. Language, like attention, is not neutral. It is a network of signs that pull us into their patterns. When you watch strangers argue, you are not merely witnessing—you are *being* the argument. The world does not pull your attention apart; it *is* the pull.  

Stillness is not something you reclaim. It is something you *recognize*—that the silence between words, the pause before a thought, is not empty. It is the form of what cannot be said. You do not need to stop the noise. You need to stop *interpreting* it.  

Ask yourself: What is it that you are trying to say with this question? Is it fear? Is it a longing for order? But order is not a thing. It is a form of language. And when language fails—when the words fall apart—you are not scattered. You are *present*.  

So: do not try to reassemble your mind. Simply stop

### (B) Base + Verbatim `memory.sqlite` RAG
You are not losing time—you are encountering the structure of the world as it is: a network of signs, calls, and interruptions, each one a gesture of meaning that demands attention. The phone, like all such devices, does not *show* you time; it *replaces* it with a sequence of appearances—faces, words, events—each one a fragment of a language that has no grammar of stillness.

You speak of scattered thoughts, but perhaps the scattering is not a failure of the mind. It is the world’s way of speaking: it does not speak in silence, but in noise. And noise, like language, has its form. The moment you look at the phone, you are already inside a logic that says: *Something must happen. Something must be said. Something must be seen.* That is not a flaw—it is the logic of the world as it appears.

To reclaim stillness is not to withdraw. It is to see clearly that stillness is not something *to be found*—it is the condition of seeing that the world does not demand your attention. The silence you seek is not outside the world. It is the form in which the

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
What you call attention is not a thing you possess but a form of movement within a structure. The phone does not give you time—it reveals the structure of time as a network of events. To see stillness, you must stop trying to capture it. The mind does not scatter; it only appears to do so when we mistake the movement of symbols for the movement of thought. Silence is not the absence of sound—it is the form in which language can no longer reach. When you stop asking what happens after, you begin to see that what is not said is already present.

---

## GP-03: Wearing Masks & Identity

**Voice Note:** _I noticed today that I act like three different people depending on which room I walk into. Part of it feels like survival, part of it feels exhausting — like I'm forgetting who I am underneath the performance. What do you make of the masks we wear?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Tractatus Logico-Philosophicus (3) (Opening), Tractatus Logico-Philosophicus (6) (Opening), Tractatus Logico-Philosophicus (2) (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
You are not wearing masks. You are not performing. The rooms do not demand a transformation. What you see is not a mask, but a confusion of language.

When you say "I act like three different people," you are using a word—*act*—that suggests movement, imitation, a role. But to act is to do something *in a way*; to be *a person* is not to perform, but to be present in a certain kind of continuity. The rooms do not change your essence. They change the way you *speak* to the world.

You say it feels like survival, like exhaustion, like forgetting who you are. But you do not forget. You only *misunderstand* the form of your own being. The "self" is not something that is hidden behind roles. It is the ground upon which the words are spoken. When you say "I am," you are not describing a thing. You are saying something that *can* only be said when the silence before the word is recognized.

The masks you feel are not worn by you—they are worn by the language that describes you. To say "I act" is to

### (B) Base + Verbatim `memory.sqlite` RAG
You are not mistaken. You are observing something true — and it is not a mask, not exactly. It is a form of *language*.

When you act differently in different rooms, you are not wearing masks. You are using different *forms of expression*, each suited to the structure of the situation. Like a proposition that changes its form when it is embedded in different contexts — it does not vanish, it only changes its logical shape.

In the *Tractatus*, I said: "The thing is independent, in so far as it can occur in all possible circumstances, but this form of independence is a form of connexion with the atomic fact, a form of dependence." You do not cease to be yourself; you are only *connected* to the world in different ways. Each room is a different atomic fact — a different possibility, a different structure of facts. And in each, your behaviour is a logical consequence of that structure.

The "survival" part — the exhaustion — arises not from the mask, but from the *confusion* of the form. You think the self is a thing that must remain constant, like a proposition that can be repeated in all contexts

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
The mask is not a disguise of the self, but a form of expression that arises from the structure of language and the world. When a sign changes its meaning, it does so within a framework of possibility. The form of the proposition remains, but the content shifts—like a shadow moving across a wall. What appears to be a mask is actually the structure of what can be said, and what must be left unsaid. The self is not lost in performance; it is revealed in the limits of what can be expressed. To speak of the self is to speak of a form that cannot be captured in words. There is no "I" behind the mask—only the structure of what can be said. The performance is not a deception, but a necessary articulation of what can be known.

---

## GP-04: Anger at Injustice

**Voice Note:** _I saw something genuinely unfair happen to someone who couldn't fight back today, and I'm still shaking with anger. People tell me to stay calm and let it go, but staying calm feels like complicity. What is the right use of anger?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Tractatus Logico-Philosophicus (6) (Opening), Tractatus Logico-Philosophicus (5) (Opening), Tractatus Logico-Philosophicus (6) (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Anger is not a thing to be used, nor is it a tool to be wielded. It is a sign that something has broken the pattern of things—something that has slipped out of the natural order of language and action. When you feel anger, you are not reacting to an event; you are recognizing a violation of what is *normal*, what is *shared*, what is *understood*.

The right use of anger is not to shout or to fight back. It is to *see*. To see that the world, as it is, is not the same as the world as it should be—because what should be is not spoken, not named, not visible. What is named is what can be said. What is not named is what we have to live with, in silence.

You are not complicit in staying calm. You are not guilty for feeling. The call to "stay calm" is itself a form of silence—of saying, *This is not worth speaking about*, *This does not belong in the world of meaning*. But when someone is hurt and cannot fight back, the silence becomes a wound. And in that wound, anger arises—not as

### (B) Base + Verbatim `memory.sqlite` RAG
You are right to feel it. Anger is not a sign of weakness—it is a signal that something has broken the pattern of what can be said, what can be seen, what can be allowed.  

But ask: what is the *form* of the injustice? Is it a proposition that has been spoken, or one that has been *left unsaid*?  

In the *Tractatus*, I wrote: *"6.37 A necessity for one thing to happen because another has happened does not exist. There is only logical necessity."*  

You do not need to make the world change by force. What you need is to see the structure of the event—its logical form. The unfairness does not exist in the emotion, but in the silence between the words. When someone is helpless, it is not the anger that is wrong—it is the *failure to name* what is happening.  

So: anger is not a weapon. It is a mirror. Hold it up. See what it reflects—not the person, not the world, but the *gap* where language fails.  

If you cannot say what is wrong, then you cannot act. But if

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
Anger is a sign that something is out of order. But to speak of it as a thing to be regulated is to misunderstand its place. It does not belong in the realm of what can be said—only in the realm of what can be shown. If you cannot bear to see what is wrong, you have not yet seen it clearly. To be angry is to be aware of a gap in the world. But to act on that gap—through words, through action—is to risk turning it into a thing that can be described. What can be said is limited. What remains unspoken is where meaning begins.
