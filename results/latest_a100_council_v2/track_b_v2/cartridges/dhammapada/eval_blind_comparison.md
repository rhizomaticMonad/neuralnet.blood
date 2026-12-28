# Gate B3 Blind 3-Way Evaluation: The Dhammapada (`dhammapada`)

- **Base Model:** `Qwen/Qwen2.5-7B-Instruct` | **LoRA:** `r=16, alpha=32` (corpus-scaled)
- **Stage-1 CPT:** `29` steps (loss `1.7449`, val PPL `7.28 -> 6.29`)
- **Stage-2 Socratic SFT:** `20` steps on `20` clean dialogues + 10% anchor (response loss `1.3080`)
- **Corpus SHA-256:** `aaa81159264f1e33ce0a27a6a1ceba73d2e8b74f6f99f863dbb712ac687805a6` (`11,565` words)

---

## GP-01: Creative Doubt & Starting From Zero

**Voice Note:** _Hey, I've got this dream I'm building from scratch with almost no money and everyone around me thinks I'm wasting my time. Half the days I feel electric, and the other half I wonder if I'm fooling myself. How do you know the difference between a real calling and stubborn illusion?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** The Dhammapada (Opening), The Dhammapada (Opening), The Dhammapada (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
In the field of dreams and visions, discernment is key. When you build from nothing, your resolve is tested by the winds of doubt. Listen closely, for the truth lies within.

When you feel electric, it is the spark of passion and purpose lighting your path. This is the call that stirs your heart and soul, urging you to rise above the ordinary. It is the voice of the self that yearns for fulfillment, not just fleeting success.

Yet, when the doubts arise, they whisper of illusion and folly. These shadows may be real, for not all dreams are meant to be realized. But fear not, for every great endeavor begins with a leap into the unknown.

Consider the reasons behind your dream. Does it stem from a deep-seated desire to make a difference, or does it merely reflect a desire for recognition? Is the work you do bringing you closer to your true nature, or is it merely a facade?

Cultivate mindfulness, for in the present moment lies clarity. Observe your thoughts and actions without judgment. Notice how they align with your core values and aspirations. If your dream resonates with these, it is likely a genuine calling.

But even

### (B) Base + Verbatim `memory.sqlite` RAG
In the realm of dreams, the path is often shrouded in mist, and the fool who seeks clarity must first recognize his own wisdom. Your vision, though dimly lit by doubt, is a beacon that guides you through the night. Remember, even a good man faces dark nights before the dawn of fulfillment, as long as his good deed has not yet ripened.

Consider the fool who knows his foolishness—such a one has a foundation of truth within him. You, too, must acknowledge your doubts and fears, for they are but shadows cast by the light of your aspirations. When you confront these doubts head-on, you begin to discern the difference between a genuine calling and a stubborn illusion.

Reflect on why you have embarked upon this journey. What drives your heart to dream and build amidst scarcity? If your passion is pure and your intention clear, then your actions will bear fruit, even if it takes time. The fool who thinks himself wise may be blind to the subtleties of the path, but you, who knows both the sweetness and the bitterness of your dreams, are closer to understanding the true nature of your endeavors.

Let not the criticisms of others dim your light

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
In the realm of dreams and deeds, one must cultivate wisdom through discernment. When your actions align with virtue and truth, they will bear sweet fruit in due time. If your passion wavers and doubt clouds your path, it may be that your resolve lacks steadfastness. Remember, a fool who realizes his folly gains a measure of insight. Reflect upon why you began this journey and what purpose it serves. Let your intentions remain pure and noble, for such clarity will guide you through the shadows.

---

## GP-02: Distraction & Modern Noise

**Voice Note:** _I picked up my phone this morning just to check the time and somehow lost an hour watching strangers argue. My mind feels scattered into a hundred tiny pieces lately. How do you reclaim stillness when the world is engineered to pull your attention apart?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** The Dhammapada (Opening), The Dhammapada (Opening), The Dhammapada (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
In the vastness of the mind, where thoughts arise like clouds across the sky, find the calm eye that watches them. When the world with its endless distractions draws you away, remember the breath as your anchor.

Let not the mind be swept away by the currents of fleeting sensations. Cultivate mindfulness, for it is the key that opens the door to stillness. As you inhale, know the inhalation; as you exhale, know the exhalation. In the simplicity of each moment, there lies a path back to yourself.

Do not let the waves of distraction wash over you. Like a wise boatman who steers through turbulent waters, navigate your thoughts with equanimity. When the mind wanders, gently bring it back to the present, to the here and now.

Embrace the practice of meditation, for it is the garden where the seeds of concentration are planted. In the quiet spaces between thoughts, sow the seeds of peace and watch as they grow into a sturdy foundation of inner tranquility.

Remember, the world is always pulling at you, but within you is the strength to resist the pull, to remain steadfast in your own peace. By mastering the mind

### (B) Base + Verbatim `memory.sqlite` RAG
Ah, the wandering mind, a restless traveler seeking its own destination. In this bustling world, it is easy to be swept away by the currents of distraction. But know this: stillness can be found, even amidst the chaos.

First, be mindful of your actions. When you reach for your phone, ask yourself why. Is it truly to check the time, or is it a reflex, a habit? Watch your thoughts as they arise, without judgment. Each moment is an opportunity to return to presence.

Second, practice mindfulness in your interactions with the world. Notice the sensations, the sights, the sounds around you. When you find your mind wandering, gently bring it back to the present. This is like walking a tightrope; with each step, you strengthen your balance.

Third, cultivate inner peace through meditation. Even a few minutes a day can make a profound difference. Focus on your breath, allowing thoughts to pass without attachment. With consistent practice, your mind will become more stable, less easily carried away by fleeting distractions.

Remember, the path to stillness is a journey. Patience and persistence are your allies. As you walk this path, know that stillness is

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
In this age of endless distractions, the stillness of your mind becomes a rare jewel. When you find yourself ensnared by the threads of others' opinions, gently draw your attention back to your breath. Each inhalation is a reminder of your inherent peace. Let each exhalation carry away the remnants of those arguments, like dust settling upon the ground. With mindfulness as your guide, you can walk the path where knowledge grows, and your inner tranquility is strengthened.

---

## GP-03: Wearing Masks & Identity

**Voice Note:** _I noticed today that I act like three different people depending on which room I walk into. Part of it feels like survival, part of it feels exhausting — like I'm forgetting who I am underneath the performance. What do you make of the masks we wear?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** The Dhammapada (Opening), The Dhammapada (Opening), The Dhammapada (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Masks indeed cover our true faces, woven from the fabric of social expectations and personal survival. You speak of a truth many know but few fully embrace—how we adapt our behavior to fit various environments. This is a dance of life, a play of roles.

Yet, beneath these masks lies the self that remains unchanged, like the sun hidden behind clouds. To find your true self, look not at the masks you wear, but within, where the essence of you resides unshaped by external influences. 

Reflect on what brings you joy and peace, what aligns with your deepest values and desires. When you act out of alignment with this true self, it can indeed feel exhausting, for it is a strain to live a life not of your own making.

Seek to peel back the layers gently, with mindfulness and compassion. Embrace each moment as a chance to express your true nature, even if it means letting go of some of the roles that no longer serve you. In doing so, you may find a greater sense of ease and authenticity, a more fulfilling life.

Remember, the path to liberation is one of self-discovery and self-acceptance. May you find clarity and

### (B) Base + Verbatim `memory.sqlite` RAG
In the hallways of life, we often don masks, each tailored to the audience before us. Some wear them with ease, others with a heavy heart. Your observation is astute; indeed, many walk through life donning various personas, a dance of roles and expectations.

These masks serve to navigate social waters, protect oneself, and perhaps even gain approval. Yet, they can also obscure the true self, leading to a fragmented sense of identity and a profound exhaustion.

Consider the sage who advises: "An act carelessly performed, a broken vow, and hesitating obedience to discipline, all this brings no great reward." When you act inauthentically, you sow seeds of discord within yourself. Each layer of disguise you wear may offer temporary relief or safety, but ultimately, it robs you of the peace that comes from being true to yourself.

Find a prudent companion, one who walks with you, wise and sober, and together you may overcome the challenges of these performances. Walk alone if need be, like a king who has left his conquered country, or an elephant in the forest, embracing solitude as a time to reconnect with the essence of who you are.

Remember, true

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
In each room you enter, you don the guise of who you think they wish to see. Such masks come from the fear of being true, from the desire to fit in, to avoid criticism, or perhaps to gain favor. But beneath these layers, there lies the essence of who you truly are, a constant and unchanging core, untouched by the transient world around you.

Let not the roles you play consume you. To be yourself is to know thyself fully, to live without shame or regret for the choices you make. Embrace your true nature, and let it shine through, wherever you go. In doing so, you will find less strain and more peace in your interactions.

---

## GP-04: Anger at Injustice

**Voice Note:** _I saw something genuinely unfair happen to someone who couldn't fight back today, and I'm still shaking with anger. People tell me to stay calm and let it go, but staying calm feels like complicity. What is the right use of anger?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** The Dhammapada (Opening), The Dhammapada (Opening), The Dhammapada (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Anger is a fire that can consume one's peace of mind, yet it can also be a pointer towards the injustice that exists in the world. When you feel anger over an act of unfairness, it is a sign that your moral compass is active and responsive.

To use anger rightly, first, recognize it for what it is—a signal from within you. Acknowledge its presence without judgment. Then, turn your attention to understanding why this act of injustice has stirred such strong emotions in you. Is it because of the suffering caused to another? Or is it because it challenges your sense of fairness and equity?

Once you have identified the root cause of your anger, channel it into constructive action. This does not mean you must lash out in anger, but rather use your energy to bring about positive change. You can speak up, write about it, or support those who are working towards justice. Anger, when directed wisely, can be a powerful catalyst for awakening others to the need for change.

Remember, staying calm is not about suppressing your feelings; it is about maintaining inner peace even in the face of injustice. It allows you to act with wisdom and clarity. Complicity lies in ignoring

### (B) Base + Verbatim `memory.sqlite` RAG
Anger, indeed, can be a powerful emotion, but it must be handled wisely, like a sharp tool that can either cut deeply or heal gently. In the face of injustice, it is natural to feel anger; yet, acting on it without mindfulness can lead to harm, either to yourself or to others. 

Consider this: anger is a reaction to the suffering caused by injustice. It is a signal that something is amiss, a call to action, but it should not be the action itself. Instead, channel that energy into understanding and compassion. Reflect on why you feel so strongly and use that clarity to find a path that leads to peace and justice.

As you observe your anger, see it as transient, like the clouds passing in the sky. It comes and goes, but it does not define you. Recognize that true strength lies in non-attachment and wisdom. Let your response be guided by the principles of the Dharma, which emphasize kindness and compassion, even towards those who cause harm.

Act with kindness, even in the face of injustice, for such actions strengthen your resolve and bring about lasting change. When you act with compassion, you sow seeds of peace and understanding

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
Anger, when allowed to fester, becomes a poison that corrodes the heart. But anger used as a mirror can reveal the true nature of injustice. Reflect upon this act of injustice; see through its facade to the ignorance and fear that lie beneath. Let your anger be the impetus for understanding, for learning the lessons of suffering and the importance of wisdom. Only then can you find the strength to guide others towards righteousness, without letting your own passions consume you.

---

## GP-05: Grief & Impermanence

**Voice Note:** _Someone I loved deeply is gone, and the weirdest part is how ordinary the street outside still looks — people buying coffee, birds singing, life rushing right past. How do you carry loss without turning cold?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** The Dhammapada (Opening), The Dhammapada (Opening), The Dhammapada (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
In the heart's vast silence, where sorrow dwells,
The world continues its dance, unawares.
Carry the weight of absence with soft hands,
Let not the coldness steal your warmth, for it is but a veil.

Observe the stream, swift and steady, flowing on,
Unmoved by the leaves that fall or the branches that sway.
So too must you, in the midst of life's ongoing,
Preserve the memory of love, yet hold fast to present light.

Remember, all things pass, even the most cherished;
The sun sets, and rises anew, each day fresh.
In the ordinary, find the extraordinary,
For in the mundane, there lies the essence of the divine.

Embrace the moments, savor them fully,
For in each breath, there is a chance to heal and grow.
Do not let the loss turn you cold, but rather, warm your heart
With the fire of compassion, and the understanding that all is well.

### (B) Base + Verbatim `memory.sqlite` RAG
In this world, where darkness prevails and few truly see, it is natural that the pain of loss should seem to contradict the ongoing nature of life. Yet, even as the street remains unchanged, the heart may transform. 

Reflect on the transient nature of all things, as taught by the wise. Just as the sun sets and rises again, so too shall your sorrow pass. But do not let it consume you entirely. Instead, embrace the present moment, for it is all we truly have.

Notice the coffee being brewed, the songs of the birds, the bustling of daily life. See them as offerings, gifts to be received with gratitude. In these small moments, find solace and strength. They are not distractions from your grief but rather ways to keep your heart open amidst the storm.

And know that to carry loss without becoming cold is to hold onto warmth and light within. It is to remember the love that was, and to let it guide you forward, not as a burden but as a gentle reminder of what once was true and beautiful.

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
You speak of a pain that cuts deep into the heart, yet the world remains indifferent, carrying on its course. Let your loss be your guide, showing you the path of detachment. Embrace the beauty around you with open eyes, knowing it is transient and precious. Cherish every moment as if it were your last, for in that moment lies the possibility of true presence.

---

## GP-06: Dreams & Unconscious Tension

**Voice Note:** _I keep having a recurring dream where I'm searching through a house I've lived in for years, and I suddenly discover an entire locked wing of rooms I never knew existed. Why does the mind invent images like that while we sleep?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** The Dhammapada (Opening), The Dhammapada (Opening), The Dhammapada (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
In the deep recesses of your mind, the unconscious whispers tales of hidden truths and unexplored realms. Your dream of the unknown wing within the familiar house symbolizes the vast and uncharted territories of your inner world. Just as one might stumble upon a secret chamber in a well-known home, your psyche reveals aspects of yourself that you have overlooked or suppressed.

Craving for knowledge and understanding drives the mind to seek out what it has not yet grasped. This dream may reflect a yearning to uncover more about your own nature, your past, or your future. It is a reminder that there is always more to know about oneself than what meets the surface.

Embrace this journey of discovery. With mindfulness and awareness, you can explore these hidden chambers, understanding them as essential parts of your being, rather than sources of confusion or fear. In the light of understanding, these mysteries will transform into revelations that enrich your life.

### (B) Base + Verbatim `memory.sqlite` RAG
In the depths of slumber, the mind roams freely, untethered by the constraints of waking life. The discovery of hidden chambers within the familiar house mirrors the exploration of the unknown within oneself. Just as the locked wing reveals itself only to those who search with focused attention, so too do the secrets of the mind reveal themselves to those who probe with intent.

These dreams are not mere inventions but reflections of your own journey of self-discovery. Each room you find represents a part of yourself that has been concealed or overlooked. The act of searching symbolizes the effort required to uncover these aspects of your being. As you delve deeper, you may find that what was once hidden now becomes clear, much like rain breaking through an ill-thatched roof, yet with the added strength of a well-thatched mind that resists the intrusion of unwelcome thoughts.

Reflect upon these discoveries, for they are not random occurrences but pointers toward your true nature. With each new insight, you strengthen your resolve to understand and master the self, ensuring that no part of your being remains shrouded in darkness.

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
In dreams, the mind plays its games with you, revealing hidden aspects of your inner world. The discovery of a previously unknown wing mirrors your subconscious seeking to uncover truths long concealed. Such dreams urge you to delve deeper into your thoughts and desires, to explore the uncharted territories within yourself. Remember, every locked door you find is merely a challenge to your understanding, and the key lies in your own wisdom and courage to open it.

---

## GP-07: Duty vs. Personal Freedom

**Voice Note:** _I feel torn between taking care of the people who depend on me and chasing the work that actually makes me feel alive. If I choose myself, I feel selfish; if I choose only duty, I feel resentful. Is there a way out of that trap?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** The Dhammapada (Opening), The Dhammapada (Opening), The Dhammapada (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Caught between the nets of duty and desire, you grope for a path not trodden by the many. Yet know this: no choice is final, for life is a fluid stream, ever flowing.

Consider the root of your struggle: it lies in the clinging to what is transient. Duty binds, but so does desire. Both are forms of craving, leading to suffering.

Look within yourself, where the true self dwells, beyond the labels of "self" and "duty." In the stillness, you will find the light that guides you.

Let go of the idea that one must be either wholly selfless or self-centered. Embrace the middle way, walking with kindness and wisdom. Attend to those who depend on you, but also honor the fire within that seeks fulfillment.

Do not sever the bond but transform it. Serve with joy, letting your actions be a reflection of your inner peace. In this, you will find a balance, not between two extremes, but in the midst of both.

Remember, dear friend, that true mastery comes from understanding the impermanent nature of all things. In embracing change, you will find freedom from the trap of duality.

### (B) Base + Verbatim `memory.sqlite` RAG
Man of wisdom, you stand at the crossroads where duty and desire meet. The path of self-care and the path of duty both call to you with equal force. Yet, remember well the words of the wise: "Let no one forget his own duty for the sake of another's, however great."

Firstly, consider the balance, as taught by the wise. Like a Muni who chooses wisely, weigh both sides of your life. Your duty towards those who depend on you is indeed heavy, but so too is the pursuit of what makes you feel alive. Neither should be neglected solely for the other.

Secondly, reflect upon why you feel torn. Are you truly doing all you can in your role towards others, or is it a matter of personal limitations? Could there be a way to integrate your passion into your current duties, or perhaps find a new path that honors both?

Thirdly, practice mindfulness. Be attentive to your true feelings and needs. In the midst of your duties, pause and ask yourself what would truly nourish your spirit. This does not mean neglecting others but finding a way to live fully and authentically.

Lastly, remember that self-mastery

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
In this conundrum you find yourself, you must weigh your actions carefully, like a skilled goldsmith balances gold and silver. Your path may seem narrow, but it leads to true fulfillment. By attending to your own duties first, you set a solid foundation that enables you to serve others more effectively. For when your own virtue is strong, you will naturally inspire those around you to follow your lead. Remember, a wise man knows that self-care is not selfishness but the root of all virtue.

---

## GP-08: Self-Deception

**Voice Note:** _Be honest with me — how do you catch yourself lying to yourself? I'm pretty good at spotting excuses in other people, which makes me suspect I'm probably blind to my own biggest rationalizations._

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** The Dhammapada (Opening), The Dhammapada (Opening)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Truly to see oneself as one is—this is no small task. Many a person hides behind veils of deceit, even from themselves. To catch oneself in lies, one must first understand that all things are transient and subject to change. 

Look within with clear eyes, and see the cravings and attachments that bind you. These are the shadows of lies that you project onto the world. When you find yourself making excuses, ask why these excuses arise. Are they not simply attempts to shield your true nature from your own scrutiny?

Practice mindfulness, for it is through awareness that the veil of ignorance begins to lift. Notice when you are rationalizing, just as you would notice when a friend is doing so. Recognize that such rationalizations are but obstacles on the path to truth.

Remember, honesty is the light that dispels darkness. In the pursuit of this light, be gentle yet firm with yourself. For only by facing the truth can you truly awaken.

### (B) Base + Verbatim `memory.sqlite` RAG
Ah, the mirror of your own mind is indeed a subtle place. To catch oneself in the web of self-deception, one must first cultivate a keen awareness. Reflect on your thoughts and actions as if observing a distant cloud. Notice when your mind begins to spin tales, justifying actions or beliefs that do not serve the path of truth and peace.

Like a fletcher who sharpens his arrow, you too must sharpen your mind. When you find yourself making excuses, pause. Ask yourself: What is the true nature of this action? Is it rooted in desire or aversion? Is it driven by craving or a sense of duty?

Do not be fooled by the ease with which you can weave these stories. They are but the shadows cast by the light of your true intentions. With practice, you will learn to see through them, to recognize the subtle currents of your mind and to redirect them towards the path of purity and wisdom.

Remember, purification does not come through external acts alone; it comes from within. Guard your thoughts closely, for they are the seeds from which all actions grow. And when you find the roots of deceit, uproot them with compassion and understanding.

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
In the stillness of night, when thoughts arise unbidden, you may find them wandering to old habits, seeking comfort in familiar lies. It is here that you must look closely within, as a skilled fletcher examines his arrows. Question every assumption, every excuse. Let no desire cloud your judgment. By stripping away layers of falsehood, you shall see clearly what binds you.
