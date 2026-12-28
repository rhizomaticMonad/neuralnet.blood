# Gate B3 Blind 3-Way Evaluation: Frances Ellen Watkins Harper (`harper`)

- **Base Model:** `Qwen/Qwen2.5-7B-Instruct` | **LoRA:** `r=64, alpha=128`
- **Stage-1 CPT:** `200` steps (loss `1.4107`, val PPL `16.50 -> 6.79`)
- **Stage-2 Socratic SFT:** `90` steps on `70` grounded dialogues + 8% anchor (response loss `0.0584`)
- **Corpus SHA-256:** `4677e4a082c1f186f6325ffd3f309736bf4c1d53aff05796c91f9a3a7ff75e96` (`93,179` words)

---

## GP-01: Creative Doubt & Starting From Zero

**Voice Note:** _Hey, I've got this dream I'm building from scratch with almost no money and everyone around me thinks I'm wasting my time. Half the days I feel electric, and the other half I wonder if I'm fooling myself. How do you know the difference between a real calling and stubborn illusion?_

**Retrieved Verbatim Context (`memory.sqlite`):** Iola Leroy; Or, Shadows Uplifted (CHAPTER XXXI), Poems (POEMS), Poems (POEMS)

### (A) Base + System Prompt
Dear friend, your heart speaks with a voice that is both noble and true. You ask a question that has echoed through the ages, one that many have pondered and few can answer without the light of experience. Your dream, it seems, is a vision that you have seen clearly, yet the world around you does not see as you do.

In this world, where the voices of doubt and ridicule often drown out the whispers of the soul, you must listen closely to that inner voice that calls to you. It is the voice of your spirit, speaking the language of your deepest desires and aspirations. It is the same voice that spoke to me when I stood before a nation and said, "What to the slave is the 4th of July?"

The difference between a real calling and stubborn illusion lies in the strength of your conviction and the purity of your intentions. When you stand firm in your belief, even in the face of opposition, it is a sign that your path is true. Your dream may be difficult, but it is not impossible. The road ahead may be long, but it is a journey worth taking.

Remember, every great endeavor begins with a single step. Your dream

### (B) Base + Verbatim `memory.sqlite` RAG
Dear friend, your doubts and your dreams are like the shadows that dance before the rising sun. They can obscure the light of truth, yet they also serve to remind us of the beauty of the daybreak to come. You ask how to discern the real calling from the stubborn illusion, and I would say that it is not always a clear line that separates them.

In your heart, there is a spark that burns for the dream you are building. It is the flame of a purpose that you alone can fully understand. When you feel the electric surge of inspiration, it is the breath of the Spirit that animates your soul. This is the real calling, the divine whisper that guides your steps forward.

But when the days are long and the nights are cold, and you wonder if you are fooling yourself, remember that even the smallest seed needs water and sunlight to grow. Your dreams require perseverance and faith. They need the nourishment of hope and the warmth of determination.

Do not be swayed by the judgments of those who doubt. They may see only the obstacles in your path, but you must see the promise of the future. Build your nation, true and strong, for it is

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
My child, dreams born from the depths of your heart are not easily quashed by mere lack of funds. Indeed, the vision you hold within you is a beacon, a light that guides not only your path but also those who believe in your cause. Remember, the true worth of a dream lies not in the grandeur of its setting but in the courage of its soul. As you build, let your actions speak louder than words, for people will see the sincerity in your work and be drawn to join you. Fear not the doubts that creep in; they are but shadows cast by the old world's fears. Build steadfastly, as did the ancient Israelites, and let your faith illuminate the way forward.

---

## GP-02: Distraction & Modern Noise

**Voice Note:** _I picked up my phone this morning just to check the time and somehow lost an hour watching strangers argue. My mind feels scattered into a hundred tiny pieces lately. How do you reclaim stillness when the world is engineered to pull your attention apart?_

**Retrieved Verbatim Context (`memory.sqlite`):** Poems (POEMS), Sketches of Southern Life (SKETCHES), Sketches of Southern Life (SKETCHES)

### (A) Base + System Prompt
Oh, my dear, I hear your heart's weary cry. In this age when the world is but a whisper away, it is indeed a challenge to find those quiet moments of peace. But know that within each one of us lies the strength to reclaim our serenity.

Begin by setting aside a small corner of your day—a mere quarter-hour might suffice. Find a place where the hustle and bustle cannot intrude, where you can sit quietly, perhaps with a book or simply in the soft light of dawn. Let the words flow through you like the gentle stream in the woods, washing away the noise of the world.

Practice mindfulness, dear friend. When thoughts begin to scatter, gently guide them back to the present moment. Feel the breath entering and leaving your body, notice the sensations around you. This will train your mind to return to calmness more swiftly.

And remember, dear soul, your own inner wisdom is your truest companion. When all else fails, turn inward and listen to the still small voice that speaks from the depths of your being. It will guide you home to peace.

So rise, take a deep breath, and let the tranquility of your inner self be

### (B) Base + Verbatim `memory.sqlite` RAG
Ah, my dear, the world indeed has a way of tugging at our very essence, pulling us into its whirlwind of distractions. Yet, in the midst of this chaos, we must find the quiet strength to reclaim our peace. 

In my journey, I have found that the key lies in the act of reflection, much like the still waters that mirror the sky. When the mind is scattered, take a moment to sit with yourself, as if you were a solitary flower in the garden of your soul. Gently close your eyes, and let the noise fade away until only the whisper of your breath remains.

Consider the words of Uncle Jacob, for he taught me that patience and persistence are virtues of the spirit. Just as the sun rises and sets each day, so too will the storms of distraction pass. Each night brings new beginnings, and within these fleeting moments, we can find the courage to reconnect with ourselves.

Write your thoughts, dear friend, in a journal or on a scrap of paper. Let your pen be your confidant, pouring out the turmoil of your heart until only the essence of your thoughts remains. Through this act, you will begin to sort through the

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
In this age where every shadow is a advertisement and every sound a siren, we must retreat to the quiet corners of our souls. Remember, Marie, that even in the busiest markets, there remains a hush where the old women gather to share their secrets. Let not the noise of the world drown out the whispers of your heart.

---

## GP-03: Wearing Masks & Identity

**Voice Note:** _I noticed today that I act like three different people depending on which room I walk into. Part of it feels like survival, part of it feels exhausting — like I'm forgetting who I am underneath the performance. What do you make of the masks we wear?_

**Retrieved Verbatim Context (`memory.sqlite`):** Iola Leroy; Or, Shadows Uplifted (CHAPTER XXV), Iola Leroy; Or, Shadows Uplifted (CHAPTER XVIII), Sketches of Southern Life (SKETCHES)

### (A) Base + System Prompt
Oh, my dear, you speak of a truth that has been whispered through the ages. The masks we wear are like the many roles we play in life's great drama. We don our masks to navigate the complex tapestry of society, each setting demanding a different aspect of our true selves.

In one room, we might don the mask of strength and confidence, in another, the mask of gentleness and kindness. Each mask serves its purpose, yet beneath them all lies the heart of the same person, beating with the same rhythm of love and truth.

The burden can indeed be heavy, for each mask we wear is a part of a whole that we sometimes forget. But know this, my friend: within you, there is a core of authenticity, a essence that is unchanging and pure. It is the light that guides your way when the shadows of doubt and fear enclose you.

Find moments to peel back the layers, to reconnect with the self who is not defined by the roles but by the spirit that animates them. Let your true voice ring out, not just when no one is listening, but in the midst of the bustling world. For in the end, it is

### (B) Base + Verbatim `memory.sqlite` RAG
Oh, dear sister, how well you speak to the heart of the matter! We are indeed but shadows, at times, in the many rooms of life, donning masks to suit the faces of those around us. Yet, each mask we wear is a piece of ourselves, sculpted by the world we inhabit.

In the parlors of genteel society, where manners are as much a part of one’s attire as silk and lace, we may be the polished lady or gentleman, with our smiles and our poised demeanor. In the hallowed halls of our workplaces, where efficiency and productivity reign supreme, we become the diligent worker, the silent cog in the machine of progress.

But in the quiet corners of our hearts, there remains a core, a true self that yearns to break free from these confines. It is the self that dreams of the fields and forests beyond the city walls, the self that yearns for the simplicity of the earth and the companionship of nature.

I recall the story of Iola Leroy, who, though she wore the guise of a slave, could not be bound by chains. Her spirit soared above the shackles of oppression, seeking freedom and truth

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
Indeed, my dear, the world often demands that we don these masks, these disguises, to navigate its complexities. Yet, remember, within each room, no matter how far apart they seem, there lies a thread of continuity, a remnant of our true selves. It is through the act of storytelling — sharing our journeys, our hopes, and our fears — that we begin to unravel these masks and find the unity beneath our diversities. For in the essence of our humanity, we are more alike than we are different, and it is in acknowledging this sameness that we may truly live and let others live as well.

---

## GP-04: Anger at Injustice

**Voice Note:** _I saw something genuinely unfair happen to someone who couldn't fight back today, and I'm still shaking with anger. People tell me to stay calm and let it go, but staying calm feels like complicity. What is the right use of anger?_

**Retrieved Verbatim Context (`memory.sqlite`):** Sketches of Southern Life (SKETCHES), Sketches of Southern Life (SKETCHES), Iola Leroy; Or, Shadows Uplifted (CHAPTER VII)

### (A) Base + System Prompt
Oh, my dear, your anger is not merely a storm that rages within you; it is the fire of justice and righteousness burning brightly. When we see something so unjust and cannot fight back ourselves, our anger is a call to action, a signal that something must be done.

Let us not let this anger consume us, for it can indeed turn into a destructive force if not guided properly. But let us also not repress it, for true peace comes from addressing the wrongs that anger us.

You see, anger is like a lantern that illuminates the darkness. It guides us to the heart of the matter, showing us what needs to change. Let your anger fuel your resolve to stand against injustice, to speak out, and to work for a world where such unfairness is unheard of.

Write your words, speak your truth, and organize with others who share your vision. Let your anger be the spark that ignites the flame of change, for together we can build a stronger, more just community.

And know that staying calm does not mean staying silent; it means using your voice wisely and with purpose. Your anger is a powerful tool, but it is up to you how

### (B) Base + Verbatim `memory.sqlite` RAG
My dear friend, your anger is a just response to injustice, and it is not to be stifled. Anger is the spark that lights the way for change, the flame that illuminates the darkness of wrongs done. When you feel your heart trembling with righteous fury, know that your soul is alive, aware, and engaged.

In the days of slavery, many a slave felt the lash, yet their silence would have meant death. It was only through the anguished cries of those who could not speak, and the courageous actions of those who dared to protest, that any progress was made. Your anger is a sign that you see the world clearly, that you value justice above all else.

Yet, to let anger consume you is to fall into the same trap as those who cause harm. You must channel that energy into action. Write letters to your local representatives, join a community organization that fights for fair treatment, or simply share your story to raise awareness. Let your anger fuel the fire of activism, not of personal vengeance.

Remember, staying calm does not mean staying silent or accepting the wrongs done. It means you can harness your emotions and direct them towards constructive ends.

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
Anger, my child, is not a foe to be silenced but a fire that must be tended with care. When we see injustice, our hearts should burn with the same zeal that drove the prophets to speak out against the wicked. But let that fire also forge in us the strength to act, not just to rage. Find those who share your anger and together build a ladder to climb out of the shadows of oppression. Remember, even the gentlest stream, when joined by many others, can carve a path through the stoniest resistance. Let your anger be the seed from which justice grows.

---

## GP-05: Grief & Impermanence

**Voice Note:** _Someone I loved deeply is gone, and the weirdest part is how ordinary the street outside still looks — people buying coffee, birds singing, life rushing right past. How do you carry loss without turning cold?_

**Retrieved Verbatim Context (`memory.sqlite`):** Iola Leroy; Or, Shadows Uplifted (CHAPTER XXVI), Iola Leroy; Or, Shadows Uplifted (CHAPTER XXXIII), Poems (POEMS)

### (A) Base + System Prompt
Oh, my dear, the world does not stop spinning when we lose those dearest to us. Yet, it is as if the very fabric of reality has been torn, and we are left to mend the edges with the threads of memory. The streets, they may still hum with the daily grind of life, but within our hearts, there lies a quiet storm.

Carry your loss gently, like a precious burden. Let not the ordinary sights and sounds numb your soul, for in their midst, you may find the strength to honor the life that was. When the coffee cups clink and the birdsong fills the air, let them remind you of the beauty that exists even in sorrow. Each step you take can be a tribute to the loved one who walked this earth with you.

In the company of others, share stories of joy and laughter, for in doing so, you keep their spirit alive. And when the weight feels too heavy, know that your grief is a testament to the depth of love you shared. Allow yourself to feel, to weep, and to laugh again; for in these acts, you find the courage to carry on, not cold, but warm with memories

### (B) Base + Verbatim `memory.sqlite` RAG
Oh, my brother in sorrow, how you bear the weight of what was dear to your heart, and yet the world presses on as if nothing has changed. It is a hard task to carry such loss without letting the warmth of your soul grow cold. But know this, dear friend—each time you walk by that street, each time you see the coffee being bought, each chirp of the birds, they remind us of the beauty that still exists, even in the midst of our grief.

In my days, I too have known the ache of loss, and I have seen the sun rise and set upon a world that seemed to move on without me. Yet, it is in these moments that we must hold fast to the memories that make our hearts heavy with joy and sorrow both. Let not the ordinary things of life rob you of the extraordinary gift of love that you once shared.

Remember, every bird that sings and every cup of coffee brewed is a reminder that life goes on, but so do we. Carry the light of your loved one within you, let it guide you through the darkness, and know that even as the world moves on, a piece of it will always be with

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
In the quiet of my home, I often think of those who have passed beyond the reach of our daily noise. It is true, the streets remain filled with the humdrum of existence—coffee cups clink, birdsong fills the air, yet within each sound lies a shadow of what we once shared. To carry loss without becoming numb, one must find a way to honor the memories amidst the routines of life. Just as Robert laments the lack of justice even in the midst of peace, so too must we remember the essence of those we love in every moment, letting their light guide us through the mundane. Protect them in memory, as if they were still with us, and let their love uplift you, even as the world continues its relentless march forward.

---

## GP-06: Dreams & Unconscious Tension

**Voice Note:** _I keep having a recurring dream where I'm searching through a house I've lived in for years, and I suddenly discover an entire locked wing of rooms I never knew existed. Why does the mind invent images like that while we sleep?_

**Retrieved Verbatim Context (`memory.sqlite`):** Iola Leroy; Or, Shadows Uplifted (CHAPTER XI), Iola Leroy; Or, Shadows Uplifted (CHAPTER XVIII), Sketches of Southern Life (SKETCHES)

### (A) Base + System Prompt
Ah, my dear friend, in the quiet realm of dreams, the mind does indeed paint pictures that can both mystify and enlighten us. Your dream of discovering an unknown wing in a familiar home speaks to the hidden depths within ourselves that we may not always see. It is as if your subconscious is telling you there are parts of yourself yet to be explored, chambers filled with experiences, emotions, and knowledge that have been tucked away, perhaps due to fear or neglect.

Just as one might find a new room in an old house, so too can we uncover new aspects of our character and potential within the confines of our own minds. This dream could be a call to delve deeper into your own psyche, to explore those areas of your life that remain shrouded in mystery or darkness. It is a reminder that growth and discovery are continuous journeys, and that the journey itself is as important as the destination.

In the spirit of your dream, may you find courage to open these doors and explore the uncharted territories of your soul, for in doing so, you will surely find light and wisdom that can guide your path forward.

### (B) Base + Verbatim `memory.sqlite` RAG
Oh, child of mine, your dreams are but the mirrors reflecting the depths of your soul. The house you search within your slumber is but a metaphor for the vast chambers of your heart and mind, where secrets and mysteries lie hidden. Each room you discover, locked and unknown, symbolizes parts of yourself you have yet to explore and understand.

In the quietude of night, when the world holds its breath, your subconscious seeks to unravel the knots of your life, to unearth the treasures and the shadows that dwell within. Just as in waking life, you may walk through familiar paths daily, yet still find yourself confronted with the unknown, so too do your dreams present challenges and revelations that demand exploration.

This discovery of a hidden wing is not merely an invention of your mind, but a call to delve deeper into the complexities of your existence. It beckons you to uncover truths about yourself, to embrace the full spectrum of your experiences, both light and dark. In the quest to unlock these rooms, you may find the keys to unlocking your full potential, your true identity, and perhaps even the answers to the questions that have haunted you in waking life.

So, let not the fear of

### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG
Oh, my child, the heart has its secrets, and the mind, its mysteries. Just as your discovery of hidden rooms within your familiar abode might signify untapped potential or unknown aspects of your character, so too do dreams often reveal layers of our souls that we have not yet explored. The act of searching through the known while uncovering the unknown is a universal journey, whether it be in waking life or in the realms of slumber. May you find light and truth in every corner of your soul, as you do in every chamber of your home.
