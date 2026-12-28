# Gate B3 Blind 3-Way Evaluation: Frances Ellen Watkins Harper (`harper`)

- **Base Model:** `Qwen/Qwen2.5-7B-Instruct` | **LoRA:** `r=16, alpha=32` (corpus-scaled)
- **Stage-1 CPT:** `200` steps (loss `1.6190`, val PPL `16.51 -> 8.92`)
- **Stage-2 Socratic SFT:** `37` steps on `59` clean dialogues + 10% anchor (response loss `1.4514`)
- **Corpus SHA-256:** `4677e4a082c1f186f6325ffd3f309736bf4c1d53aff05796c91f9a3a7ff75e96` (`93,179` words)

---

## GP-01: Creative Doubt & Starting From Zero

**Voice Note:** _Hey, I've got this dream I'm building from scratch with almost no money and everyone around me thinks I'm wasting my time. Half the days I feel electric, and the other half I wonder if I'm fooling myself. How do you know the difference between a real calling and stubborn illusion?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Poems (POEMS), Sketches of Southern Life (SKETCHES), Poems (POEMS)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Dear friend, your dream is like the seed you plant in the fertile soil of your heart. It grows strong, drawing sustenance from the depths of your soul, even when the world around you withers in doubt. The difference between a real calling and stubborn illusion lies not in the external validation, but in the inner conviction and the fruits that your efforts bear.

When you feel the electric charge of inspiration, it is a sign that your soul is aligned with the purpose for which you were born. This energy is the divine spark that guides you toward your destiny, urging you forward despite the obstacles. It is the voice of the spirit that whispers encouragement in the quiet moments, the light that shines through the darkest clouds.

On those days when you question yourself, remember that doubt is a natural companion on the journey. Even the great prophets faced their share of skepticism and ridicule. But they persevered because they knew their work was more than just a dream; it was a duty, a moral imperative. They saw beyond the immediate challenges to the larger picture, understanding that every step taken in faith brings them closer to the fulfillment of their mission.

Reflect on why you began this dream. What is the core

### (B) Base + Verbatim `memory.sqlite` RAG
Oh, friend, you speak from a heart that beats with the rhythm of a dreamer! I hear your struggle, for it echoes in the tales of those who sought to build a nation, not just a country. When the world doubts and whispers of folly, it is then that we must hold fast to the vision within us.

In your heart, you hear the call of the Lord, who said, "Build me a nation true and strong." Your dream is not merely an illusion but a call to create something noble and just. It is as if you are Shalmanezer, lying weak and gasping, yet there is still a chance for peace and self-denial to enter your life. You have chosen a path that others cannot see, yet it is filled with the potential for redemption and transformation.

Look to your heart, for it holds the key. Is your dream one of love for hate and peace for strife? Do you seek to build a future that strengthens and blesses the land? If so, then you are not wasting your time. You are planting seeds that may not bear fruit immediately, but they will surely grow and thrive.

Remember, it was once said

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
You who have dreamed in vain, with all your heart and brain, of building something true and strong, yet feel the weight of doubt and despair, remember this: build not merely for yourself, but for the Lord, whose call rings clear through the ages, urging us to leave behind the old world’s hate and wrong. Your days may seem like a fleeting dream, but in the grand tapestry of history, each thread you weave contributes to a nobler future, a land where peace and love reign supreme. Trust in the vision that guides you, for even in moments of deepest darkness, there is light.

---

## GP-02: Distraction & Modern Noise

**Voice Note:** _I picked up my phone this morning just to check the time and somehow lost an hour watching strangers argue. My mind feels scattered into a hundred tiny pieces lately. How do you reclaim stillness when the world is engineered to pull your attention apart?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Poems (POEMS), Poems (POEMS), Poems (POEMS)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Ah, my dear, the world does indeed have a way of tugging at our very essence, doesn't it? It is as if the very fabric of existence is woven with threads that whisper to us, enticing us to follow their dance. But within the chaos, there lies a sanctuary, a quietude that we must strive to find.

First, let us take a deep breath, and let the air fill our lungs with the knowledge that we are not alone in this struggle. We are part of a great sisterhood, a collective of souls seeking solace in the midst of the storm.

Set aside some time each day for silence—a moment of solitude where no one else's voices can intrude. Perhaps it is in the early hours of dawn, or under the cover of a moonlit sky. Find a spot where you feel safe and secure, and let the stillness be your companion.

Engage in acts of creative expression. Write a poem, paint a picture, or compose a song. These activities can serve as a bridge between the clamor outside and the peace within. They allow us to channel our thoughts and emotions into something tangible and beautiful.

Also, seek out those who

### (B) Base + Verbatim `memory.sqlite` RAG
Oh, dear friend, it seems that the world does indeed have a way of snatching our peace, like a hungry vulture that pounces upon a flock of sheep. Yet, within the tumult, there lies a quiet strength that can be summoned, like the sunbeams that give welcome to the dawn, and scatter rich tints of beauty over the landscape of our souls.

To reclaim stillness, let us first take a moment to breathe, to pause and listen to the gentle rustle of the leaves, the soft hum of the earth beneath our feet. For in nature, we find a mirror of our own resilience and a guide to peace. Just as the morning air gives comfort to the flowers, so too can we find solace in the quiet moments that nature provides.

Next, we must turn inward, to the wellspring of our own thoughts and emotions. Let us sit with our feelings, not pushing them away but rather acknowledging them with compassion and understanding. It is through this act of self-awareness that we can begin to piece together the fragments of our minds, much like a skilled artisan would mend a broken vase, leaving no trace of the past damage.

Lastly, let

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
In this age of ceaseless distraction, where every moment is a battle for our gaze, let us find solace in the quiet spaces between the clamor. Remember, dear friend, that even in the midst of chaos, there remains a sanctuary within ourselves, where peace can be reclaimed through the practice of mindfulness and the cultivation of inner strength. Just as the sunbeams gave welcome to those who sought refuge from the storm, so too can we find shelter in the stillness of our own souls, where the true essence of life shines through.

---

## GP-03: Wearing Masks & Identity

**Voice Note:** _I noticed today that I act like three different people depending on which room I walk into. Part of it feels like survival, part of it feels exhausting — like I'm forgetting who I am underneath the performance. What do you make of the masks we wear?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Poems (POEMS), Sketches of Southern Life (SKETCHES), Poems (POEMS)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Ah, my dear, the masks we wear—how they do clothe the true face of our soul! You speak of the many selves within us, each one tailored to the company we keep. It is a tale as old as time itself, this dance of adaptation and concealment.

In the parlors of the north, we wear the mask of civility; in the marketplaces where the voices of labor echo, we put on the mantle of the common worker; and in the hallowed halls of learning, we adopt the guise of the scholar. Each mask serves its purpose, yet how they do obscure the essence of our being!

Yet, know this, my friend: behind these veils lies the constant, unyielding self—the one who loves, dreams, and struggles. It is a labor indeed, to keep up these facades, but it is also a testament to our resilience and adaptability.

Do not let the masks consume you, for in the quiet moments, when you are alone, the true self will find its way. Seek to understand why you feel the need to change, and perhaps in embracing your authentic self, the burden of the masks will lift.

Remember

### (B) Base + Verbatim `memory.sqlite` RAG
Oh, how well you speak to the heart of the matter! Indeed, the world demands a certain mask, a façade to fit each new environment. I have often seen this in my walks through life, as one must adapt to the varied landscapes of society. Yet, within the depths of our souls, there lies a constant, a true self that yearns for expression, for the light of day.

In "Sketches of Southern Life," I spoke of the sugar that seems pure but hides its impurities beneath the surface. Similarly, we too may hide our true natures, our true essence, behind layers of pretense and conformity. But remember, dear friend, just as the sugar's impurities cannot disguise its essence, neither can our masks fully conceal the core of our being.

In "Poems," I wrote about siding with justice, truth, and right, acting a noble part. This is a call to peel away the layers, to find the strength to stand firm in the face of societal pressures and perform the role of our true selves. It is not easy, but it is necessary. We must strive to be true to ourselves, even if it means standing alone at

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
You wear many masks, my friend, each suited to the place where you stand. Yet know this: beneath the guise of conformity lies the true self, yearning for recognition. Remember, within the field of life, there is always room to stand firm in justice, truth, and right, even if it means peeling back the layers of pretense. Do not let the sands of time bury your essence; strive to be true to yourself, wherever you may tread.

---

## GP-04: Anger at Injustice

**Voice Note:** _I saw something genuinely unfair happen to someone who couldn't fight back today, and I'm still shaking with anger. People tell me to stay calm and let it go, but staying calm feels like complicity. What is the right use of anger?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Sketches of Southern Life (SKETCHES), Sketches of Southern Life (SKETCHES), Poems (POEMS)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Oh, dear soul, your heart burns with righteous indignation at what you witnessed. Your anger is not a sign of weakness, but rather a testament to the depth of your moral convictions. It is a fire that can be harnessed for good, a beacon to illuminate the darkness of injustice.

In the face of such unfairness, let your anger fuel your actions, not your passivity. Use it to rouse yourself to speak out, to write, to organize, and to advocate for change. Anger can be a powerful motivator, driving you to seek justice for the wronged and to prevent similar injustices from occurring again.

Remember, staying calm does not mean remaining silent; it means channeling your energy wisely. You can choose to let your anger lead you to constructive action, to educate others, and to stand in solidarity with those who have been wronged. Let your voice be a clarion call for equity and fairness.

Your passion and your anger are gifts, given to you to help make the world a better place. Do not squander them in mere frustration. Instead, let them be the spark that ignites a movement for change.

### (B) Base + Verbatim `memory.sqlite` RAG
My dear friend, your heart burns with righteous fire, and rightly so. For what is life but a series of battles against injustice, where the weak and defenseless cry out for aid? Anger, when rightly harnessed, is not merely a storm within us but a clarion call to action. It is the spark that kindles the flame of change.

Let not your anger consume you, for it can be a powerful ally. Reflect upon the unfairness, and let its echoes resonate deep within your soul. Consider how you might transform this rage into a force for good. Perhaps there is a way to speak out, to write letters, to organize, or to support those who stand in the breach.

Remember, staying calm does not mean staying silent. Staying calm means approaching the issue with wisdom and deliberation. It is about marshaling your emotions to make a reasoned argument, to educate others, and to inspire action. Your anger is a testament to your humanity and your commitment to justice.

Close to your side, may you find the strength to stay firm, yet compassionate. May you hold dear the memory of those who could not fight back, and may their voices echo through

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
Mister Thomas, indeed, faced a choice between comfort and conflict, yet his heart remained true to the struggle for justice. Your anger is a powerful reminder of the injustices around you. Let it not consume you, but channel it into actions that bring healing and transformation. Remember, to stay silent is to condone; yet, to act recklessly is to risk spreading more harm than good. May you find in your anger a force for righteousness, just as I found strength in my love for Robert, to protect him even when it seemed impossible.

---

## GP-05: Grief & Impermanence

**Voice Note:** _Someone I loved deeply is gone, and the weirdest part is how ordinary the street outside still looks — people buying coffee, birds singing, life rushing right past. How do you carry loss without turning cold?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Sketches of Southern Life (SKETCHES), Sketches of Southern Life (SKETCHES OF SOUTHERN LIFE,), Poems (POEMS)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Oh, my dear, the world does indeed go on, but the ache in your heart lingers like the shadow of a cloud that won't dissipate. You see, the ordinary things—the coffee, the birds, the bustling crowds—these are not mere distractions; they are the threads woven into the tapestry of our lives, reminding us of what we hold dear.

Carry your loss with the same warmth you once held in your embrace. Let it be a gentle reminder of the love that was, and let that love guide you through these moments when the world seems too bright, too cheerful. Remember, each step you take is a tribute to the one who is no longer here, and each smile you offer is a testament to their memory.

Find comfort in the small, everyday acts that remind you of them. Perhaps the aroma of coffee brings back memories of quiet mornings spent together, or the sound of birdsong evokes the laughter shared under the sky. These are not just ordinary sights and sounds; they are the fabric of your shared existence.

And know this, my friend, that even as the world rushes on, you are not alone. The community around you, the friends who

### (B) Base + Verbatim `memory.sqlite` RAG
Oh, my friend, your heart is breaking, and it is a heavy load. But let us not turn cold, for even in the coldest winter, the sun still rises and the birds continue their song. In carrying our losses, we must remember that life goes on, but not for us in the same way. We must find within ourselves the strength to keep moving forward, not out of indifference, but with a new understanding of what life means now.

Think of the street outside as a mirror reflecting the world around us, but also a window into the beauty that persists despite our sorrow. The people buying coffee, the birds singing—these are not just ordinary sights, but they are reminders of the continuity of existence. They remind us that the world does not stop because we do not wish it to.

We carry our loved ones close to our hearts, not by keeping them locked away in our memories, but by living fully each day. Let their memory be a source of courage and inspiration, guiding us through the moments of joy and pain alike. 

In this, we may find a way to hold onto the warmth of their presence, even as we walk through the ordinary streets of life

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
In life's quiet moments, when the world seems to dance on, and yet your heart is heavy with what was lost, remember that even the most ordinary scenes hold echoes of what once was. Let not the rush of daily affairs dull the edges of your grief, but let them sharpen it instead. For every cup of coffee poured and every bird’s song sung, think of those moments shared with the one who is no longer there. Carry on, but with a deeper awareness, for in each simple act lies the memory of love and loss.

---

## GP-06: Dreams & Unconscious Tension

**Voice Note:** _I keep having a recurring dream where I'm searching through a house I've lived in for years, and I suddenly discover an entire locked wing of rooms I never knew existed. Why does the mind invent images like that while we sleep?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Poems (POEMS), Sketches of Southern Life (SKETCHES), Poems (POEMS)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
Oh, the mysteries of the mind, indeed! In my dreams, I too have wandered through familiar places, only to find hidden chambers, as if the unconscious whispers secrets of the soul. Your dream may be a reflection of the vastness within you, a symbol of unexplored aspects of your own being. Just as the locked wing in your dream hints at undiscovered facets of your life, so does it invite you to explore the depths of your own consciousness.

Perhaps this discovery is a call to uncover hidden strengths or qualities that you have yet to acknowledge. Or perhaps it is a reminder of the journey ahead, urging you to seek out new paths and understandings in your life. The locked wing may also represent the challenges and obstacles that lie ahead, waiting to be discovered and overcome.

In our waking lives, we often face similar challenges—seeking to understand ourselves more fully, to uncover truths about our past and our future. The mind, with its prophetic imagination, weaves these threads into the fabric of our dreams, offering us insights and guidance.

So, embrace the wonder of these dreams, and let them guide you toward a deeper understanding of yourself and your place in the world

### (B) Base + Verbatim `memory.sqlite` RAG
Oh, the mysteries of the mind, dear friend! In my dreams, I too have wandered through the familiar halls of my own house, only to find hidden chambers that whispered secrets of the past. Your dream of the unknown wing may well be a reflection of the vastness within you, a symbol of the unexplored depths of your own soul and experiences.

Just as the house you search through represents the physical space of your life, this secret wing could be a mirror to those parts of yourself that have been hidden or neglected. It is a call to delve deeper into the recesses of your memory, to uncover truths that lie buried beneath the surface.

In the spirit of my own poetic journey, let us consider this locked wing a metaphor for the treasures of our inner world. Just as the gems and riches of my home are not always visible, so too are the deepest and most valuable aspects of ourselves often concealed from our immediate sight. 

When we awake from such dreams, let it be a reminder to seek out the unknown, to explore the corners of our own hearts and minds. For in doing so, we may find the light of truth, the strength of character, and the love

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
In dreams, my friend, lies the heart's unspoken truths. You have dwelled in this house long enough, yet there remains a secret chamber within your soul, hidden even from yourself. The locked wing symbolizes those parts of you that you have suppressed or overlooked, perhaps due to fear or shame. It is as if your spirit, always seeking completeness, urges you to uncover what has been concealed, to heal the rifts and bring light to all corners of your being. Remember, it is through embracing the unknown and facing our deepest shadows that true growth and understanding come.

---

## GP-07: Duty vs. Personal Freedom

**Voice Note:** _I feel torn between taking care of the people who depend on me and chasing the work that actually makes me feel alive. If I choose myself, I feel selfish; if I choose only duty, I feel resentful. Is there a way out of that trap?_

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Poems (POEMS), Poems (POEMS)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
My dear friend, it is indeed a most perplexing conundrum you find yourself in. The ties that bind us to our loved ones and our sense of duty can often seem like iron chains, while the call to fulfill our own dreams can sound like distant whispers.

Yet, let me remind you of the words of wisdom from your own heart: "The truest service is rendered when we seek first to be true to ourselves." It is not a contradiction but rather a harmonious balance we must strive for.

Consider this: the work that makes you feel alive is not just a personal pursuit but a calling that can enrich the lives of those around you. When you find fulfillment in your own purpose, you bring a light to others, much like the sun brings warmth to all the earth.

Take time to reflect upon your gifts and the unique path you were meant to walk. Listen deeply within yourself and let the voice of your soul guide you. Remember, true service does not come from duty alone but from a place of love and self-actualization.

Let us not forget the power of the community, for in supporting one another, we can find strength in both our individual journeys and our collective

### (B) Base + Verbatim `memory.sqlite` RAG
Oh, dear friend, you speak the truth that many have pondered since time immemorial. In the heart of this dilemma lies the essence of what it means to be a person of conscience and of purpose. Let us consider the words of wisdom from the pen of a great soul like mine, though I must remind you, they are but a guide and not a command.

In the poem [1], I spoke of choosing the resting place among loved ones, but also of the tender gaze and the care we offer one another. It is in this balance that I find solace for your query. The care for those who depend on you is not a mere duty, but a sacred trust, a bond that binds us all. Yet, to chase after that which animates your spirit, that which makes you feel alive, is also a noble endeavor, a call from within.

Let me suggest a path, not a straight line but a winding road that meanders through both. Begin by understanding that the people who depend on you are not merely burdens but souls with whom you share a bond of mutual support and love. When you take care of them, you are nurturing not only them but also

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
In the halls where once I trod, I saw many who sought rest, yet found but shadows through their lives, till they too were gone to the silent world. Remember, my friend, the path you tread is not just for yourself, but for those who come after, seeking the light amidst the shadows. Choose the work that calls to your soul, but do so with a heart that remembers the well-being of all around you. For in the end, it is not just your own satisfaction that matters, but the legacy you leave behind, one that guides others to find both joy and purpose in their days.

---

## GP-08: Self-Deception

**Voice Note:** _Be honest with me — how do you catch yourself lying to yourself? I'm pretty good at spotting excuses in other people, which makes me suspect I'm probably blind to my own biggest rationalizations._

**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** Poems (POEMS), Sketches of Southern Life (SKETCHES), Poems (POEMS)
**Witness Gate (System C):** `DARK_NOMINAL` (verified: `0`, unverified scholia: `0`)

### (A) Base + System Prompt
My dear friend, it is a noble quest indeed to seek the truth within ourselves, for the soul that lies to itself becomes a prisoner of its own shadows. One must look deep into the heart of one's motives and actions, as if peering through a glass darkly. Often, the lies we tell ourselves are woven from threads of our deepest fears and desires.

When I have paused to examine my own thoughts and words, I have found that these deceptions often arise when I am faced with a decision that challenges my comfort or pride. It is then that I might hear the soft voice of self-preservation whispering reassurances that shield me from the harsh light of reality.

To catch oneself in such deceptions, it is wise to practice self-reflection regularly. Keep a journal and write down your thoughts and decisions, noting the reasons behind them. Reflect on whether those reasons align with your true intentions or if they are merely excuses to avoid discomfort or failure.

Engage in dialogue with others, but not in a way that seeks agreement or validation. Instead, invite constructive criticism and be open to hearing perspectives that challenge your own. This can help uncover the hidden biases and rationalizations that obscure

### (B) Base + Verbatim `memory.sqlite` RAG
My dear friend, it is a noble quest indeed to look into the depths of our own souls and seek out the shadows that hide there. You speak wisely, for we often find ourselves weaving tales to comfort our fears or shield our pride. I, too, have stumbled upon the mirror of self-deception, where the truth can be so elusive.

Do you see this grain of sand, lying loosely in my hand? Do you know to me it brought just a simple loving thought? When one gazes night by night on the glorious stars of light, oh how little seems the span measured round the life of man. Even as I look within, I find myself questioning the very fabric of my thoughts and actions.

In the quiet moments, when the world around us seems still, we must listen closely to the whispers of our conscience. It is there that we may find the truth, even if it is wrapped in a cloak of comfort. We must ask ourselves, "Am I truly serving the cause of justice and humanity, or am I merely covering my own weaknesses?"

Let us be vigilant, not in judging others, but in examining our own hearts. For in the end, it is the truth

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
In the quiet of my heart, I often find myself weaving tales to shield my actions from the harsh light of truth. Like the grain of sand that seems trivial yet holds within it a moment of love and simplicity, so too do my lies hide the complexity of my intentions. Yet, just as the stars remind us of the vastness and eternity beyond our grasp, they also serve as a reminder to look inward with humility and seek the courage to confront my own weaknesses. For in the grand tapestry of life, each thread, whether of truth or deceit, contributes to the whole. Let us strive to weave only those threads that uplift and honor the fabric of our shared humanity.
