# Effect catalogue

132 effects. Rebuild with `scripts/build_previews.py`; give it your own rendered footage to add pictures.

## Color

### auto_correct

Gentle white balance and exposure fix.

- **Use it for:** Dull or tinted phone footage
- **Duration:** whole video
- **Parameters:** `strength`=0.8

### look

Colour grade with protected skin tones; 6 basic and 17 three-dimensional looks (zfx looks).

- **Use it for:** Give the whole video one consistent mood
- **Duration:** whole video
- **Parameters:** `style`='warm', `strength`=0.8

### lut

Applies your own .cube LUT file.

- **Use it for:** You already have a LUT for your camera or brand
- **Duration:** whole video
- **Parameters:** `file`='', `strength`=0.8

### vignette

Darkens the edges to pull the eye to the middle.

- **Use it for:** Interviews, product close-ups
- **Duration:** whole video
- **Parameters:** `strength`=0.45

### film_grain

Fine moving grain (seeded).

- **Use it for:** Cinematic or travel footage that looks too digital
- **Duration:** whole video
- **Parameters:** `amount`=6.0

## Background

### bg_blur

Blurs everything behind the person.

- **Use it for:** Messy room, talking head
- **Duration:** whole video
- **Parameters:** `amount`=16.0

### bg_dim

Darkens and desaturates the background, person stays in colour.

- **Use it for:** Make a key sentence land
- **Duration:** 2.0 s
- **Parameters:** `dim`=0.45

### bg_replace

Puts the person on a gradient or your own picture.

- **Use it for:** Bad background, brand colour intro
- **Duration:** whole video
- **Parameters:** `top`='#151826', `bottom`='#3a2f6b', `image`=''

## Subject

### spotlight

Soft light on the subject, rest of the frame falls dark.

- **Use it for:** One important line
- **Duration:** 2.0 s
- **Parameters:** `dark`=0.6

### outline

Coloured sticker outline around the person.

- **Use it for:** Hooks and energetic reels
- **Duration:** 2.0 s
- **Parameters:** `color`='#ffffff', `width`=9

### face_blur

Blurs the tracked face.

- **Use it for:** Hide someone's identity
- **Duration:** whole video
- **Parameters:** `amount`=30.0

### pixelate

Mosaic over a fixed or tracked area.

- **Use it for:** Number plates, phone numbers, screens
- **Duration:** 2.0 s
- **Parameters:** `at`='0.5,0.5', `size`=0.18, `track`=False

## Camera

### punch_in

Quick zoom toward the face and back.

- **Use it for:** Emphasise a word
- **Duration:** 1.6 s
- **Parameters:** `zoom`=1.18

### slow_push

Slow steady zoom in.

- **Use it for:** Interviews, emotional or premium moments
- **Duration:** 6.0 s
- **Parameters:** `zoom`=1.12

### drift

Ken Burns pan with slight zoom.

- **Use it for:** Product stills, landscapes, travel
- **Duration:** 5.0 s
- **Parameters:** `zoom`=1.14, `direction`='right'

### shake

Short handheld impact shake (seeded).

- **Use it for:** Hits, drops, surprises
- **Duration:** 0.5 s
- **Parameters:** `power`=14.0

### beat_zoom

Tiny zoom that follows the loudness of your audio.

- **Use it for:** Music edits, energetic speech
- **Duration:** whole video
- **Parameters:** `zoom`=1.06

### keyframes

Your own camera path: zoom and position at chosen times.

- **Use it for:** Exact moves over a product or screen
- **Duration:** 4.0 s
- **Parameters:** `path`='0:1.0:0.5,0.5|2:1.4:0.5,0.4|4:1.0:0.5,0.5'

### snap_zoom

Zooms in sharp steps, one per beat.

- **Use it for:** Lists, punchlines, rising tension
- **Duration:** 1.5 s
- **Parameters:** `steps`=3.0, `zoom`=1.36

### handheld

Gentle breathing movement, as if filmed by hand.

- **Use it for:** Tripod shots that feel stiff
- **Duration:** whole video
- **Parameters:** `power`=1.0

### roll

Camera tilts to an angle and comes back.

- **Use it for:** Doubt, chaos, a twist in the story
- **Duration:** 2.0 s
- **Parameters:** `angle`=6.0

### parallax

You move toward the viewer faster than the background: a 3D feel.

- **Use it for:** Hero line, intro
- **Duration:** 3.0 s
- **Parameters:** `depth`=1.16

### hold_zoom

Stays a little closer for one stretch, with no movement.

- **Use it for:** Every second piece after silence cuts: the jump looks like a change of lens
- **Duration:** 3.0 s
- **Parameters:** `zoom`=1.14

### pull_out

Starts close and pulls back to the full picture.

- **Use it for:** Opening shot, reveal the place
- **Duration:** 2.5 s
- **Parameters:** `zoom`=1.5

## Transition

### flash

White flash.

- **Use it for:** Photo moments, jump cuts
- **Duration:** 0.35 s
- **Parameters:** `color`='#ffffff'

### dip

Dip to black and back.

- **Use it for:** Change of topic or location
- **Duration:** 0.7 s
- **Parameters:** none

### whip

Fast horizontal whip blur.

- **Use it for:** Energetic cuts
- **Duration:** 0.36 s
- **Parameters:** none

### zoom_blur

Radial zoom smear.

- **Use it for:** Punchy jump between ideas
- **Duration:** 0.4 s
- **Parameters:** none

### glitch

RGB split with shifted slices (seeded).

- **Use it for:** Tech topics, hard reveals
- **Duration:** 0.4 s
- **Parameters:** none

### wipe

Previous frame wipes away to the next shot.

- **Use it for:** Before/after, next step
- **Duration:** 0.5 s
- **Parameters:** `direction`='left'

### iris

Next shot opens from a circle over the previous frame.

- **Use it for:** Reveals
- **Duration:** 0.55 s
- **Parameters:** none

### light_sweep

Warm light band crosses the frame.

- **Use it for:** Travel, lifestyle, premium cuts
- **Duration:** 0.8 s
- **Parameters:** `color`='#ffb45a'

### push

New shot pushes the old one off screen, with motion blur.

- **Use it for:** Next point, next place
- **Duration:** 0.45 s
- **Parameters:** `direction`='left'

### slide_over

New shot slides over the old one like a card, with a shadow.

- **Use it for:** Calm change of topic
- **Duration:** 0.55 s
- **Parameters:** `direction`='left'

### zoom_through

Camera flies into the old shot and lands in the new one.

- **Use it for:** Energetic jump to a new idea
- **Duration:** 0.45 s
- **Parameters:** none

### spin_cut

Both shots spin through the cut.

- **Use it for:** Music edits, outfit or product change
- **Duration:** 0.5 s
- **Parameters:** none

### cloud_melt

Old shot dissolves away in soft cloud shapes.

- **Use it for:** Dreamy travel, memories
- **Duration:** 0.9 s
- **Parameters:** none

### ink_bloom

New shot blooms from the middle with a ragged ink edge.

- **Use it for:** Reveals, chapter starts
- **Duration:** 0.8 s
- **Parameters:** none

### blinds

New shot opens in slats.

- **Use it for:** Lists, step changes
- **Duration:** 0.55 s
- **Parameters:** `slats`=7.0

### clock_wipe

New shot sweeps round like a clock hand.

- **Use it for:** Time passing
- **Duration:** 0.7 s
- **Parameters:** none

### film_burn

Old shot burns out in warm light, the new one cools down from it.

- **Use it for:** Travel, vintage, music
- **Duration:** 0.8 s
- **Parameters:** `color`='#ff7a2f'

### split_open

Old shot splits in half and slides apart.

- **Use it for:** Big reveal, product drop
- **Duration:** 0.55 s
- **Parameters:** `direction`='up'

### pixel_melt

Shots swap through growing and shrinking blocks.

- **Use it for:** Tech, gaming, screens
- **Duration:** 0.5 s
- **Parameters:** none

### shape_open

New shot opens inside a growing diamond, heart or star.

- **Use it for:** Jewellery, weddings, celebrations
- **Duration:** 0.7 s
- **Parameters:** `shape`='diamond'

### stretch_cut

Old shot stretches like rubber and snaps into the new one.

- **Use it for:** Comedy, quick before and after
- **Duration:** 0.45 s
- **Parameters:** none

## Broll

### broll

Your clip or picture: full, top, bottom, pip, card or circle; the voice keeps going.

- **Use it for:** Show what is being talked about
- **Duration:** 3.0 s
- **Parameters:** `file`='', `layout`='full', `clip_start`=0.0, `move`='in', `side`='right', `match_color`=True

### broll_grid

Two to four clips or pictures share the screen.

- **Use it for:** Choices, places visited, product range
- **Duration:** 3.0 s
- **Parameters:** `files`='', `gap`=8

## Scene

### word_strike

A huge word behind you, then a red line crosses it out.

- **Use it for:** Myth busting, 'not this'
- **Duration:** 3.0 s
- **Parameters:** `word`='MYTH', `strike_at`=0.9, `color`='#f6f4ee'

### marker_write

Your word is written behind you and underlined with a marker.

- **Use it for:** Names, key terms
- **Duration:** 3.0 s
- **Parameters:** `word`='Zaroori', `color`='#ff5260'

### fire_word

A big word slams in behind you with a flickering flame.

- **Use it for:** Hot take, big news
- **Duration:** 3.0 s
- **Parameters:** `word`='FIRE', `color`='#ffffff'

### knockout_word

A colour block behind you with your word cut out of it.

- **Use it for:** Bold chapter breaks
- **Duration:** 3.0 s
- **Parameters:** `word`='SALE', `top_word`='BIG', `color`='#ff3d71'

### led_board

The room dims and a dot-matrix sign lights up behind you.

- **Use it for:** Announcements, launches
- **Duration:** 3.0 s
- **Parameters:** `message`='LIVE NOW', `color`='#ffb41f', `dim`=0.6

### news_print

A wall of newsprint behind you with your word boxed in red.

- **Use it for:** Research, headlines, 'in the news'
- **Duration:** 3.0 s
- **Parameters:** `word`='SACH', `filler`='report kehti hai yeh baat ab har jagah charcha mein hai aur log pooch rahe hain'

### headline_box

Two-line headline, the second line on a white box.

- **Use it for:** Hooks in the first seconds
- **Duration:** 3.0 s
- **Parameters:** `line1`='Yeh galti', `line2`='mat karna'

### split_headline

A headline panel takes the top, you move to the lower part.

- **Use it for:** Big claim, chapter openers
- **Duration:** 3.0 s
- **Parameters:** `headline`='Yeh teen cheezen yaad rakhein', `highlight`='teen', `tag`='Zaroori', `color`='#34d38c'

### headline_wall

Headline cards stack up behind you, then your total pops in front.

- **Use it for:** Proof, many results
- **Duration:** 3.0 s
- **Parameters:** `headlines`='Pehli headline|Doosri headline|Teesri headline|Chauthi headline|Panchvin headline', `total`='5', `label`='headlines'

### poster_collage

Black and white poster: giant red word behind you, three lines slam in.

- **Use it for:** Campaign style hooks
- **Duration:** 3.0 s
- **Parameters:** `word`='NEW', `lines`='Ek video.|Saaf paighaam.|Abhi dekhein.'

### magazine_cover

You become a magazine cover with the title behind your head.

- **Use it for:** Founder or customer features
- **Duration:** 4.0 s
- **Parameters:** `title`='ICON', `lines`='Asli kahani|Pehli baar|Is hafte', `issue`='SPECIAL ISSUE', `color`='#ffc42e'

### tape_label

A strip of tape with your line lands on your chest.

- **Use it for:** Casual asides, context
- **Duration:** 3.0 s
- **Parameters:** `message`='Sach baat', `color`='#ffd84a'

### todo_card

A to-do card beside your head that ticks itself off.

- **Use it for:** Steps, what is done
- **Duration:** 4.0 s
- **Parameters:** `title`='AAJ KA KAAM', `items`='Pehla kaam|Doosra kaam|Teesra kaam'

### task_steps

A task list where each step spins, then turns green.

- **Use it for:** Process, how it works
- **Duration:** 4.5 s
- **Parameters:** `title`='PROCESS', `steps`='Video dekhi|Effects chune|Render kiya'

### toggle_card

A settings card behind your head flips its switches on.

- **Use it for:** Features, what is included
- **Duration:** 4.0 s
- **Parameters:** `title`='SETTINGS', `rows`='Free delivery|Easy exchange|Cash on delivery', `color`='#34d38c'

### message_stack

Chat notifications pop in and stack up.

- **Use it for:** Customer questions, social proof you really have
- **Duration:** 4.0 s
- **Parameters:** `sender`='Message', `messages`='Price kya hai?|Delivery kab tak?|Order kar diya'

### comment_bar

A comment box types your word and posts it.

- **Use it for:** Ask for a comment
- **Duration:** 3.0 s
- **Parameters:** `word`='LINK', `handle`='aap', `button`='Post'

### follow_tap

A follow button pops up, gets tapped and turns to Following.

- **Use it for:** End of reel
- **Duration:** 3.0 s
- **Parameters:** `label`='Follow', `done`='Following', `tap_at`=1.2, `color`='#7c5cff'

### glass_graph

A frosted card where a line climbs and the number counts up.

- **Use it for:** Growth numbers you can prove
- **Duration:** 3.0 s
- **Parameters:** `label`='GROWTH', `start`=0.0, `end`=100.0, `unit`='%', `color`='#34d38c', `bars`=False

### corner_zoom

Camera leans into a top corner and a glass graph appears there.

- **Use it for:** A number said in passing
- **Duration:** 3.0 s
- **Parameters:** `label`='VIEWS', `start`=0.0, `end`=100.0, `unit`='%', `side`='left', `color`='#58a6ff'

### glass_widgets

Small frosted widgets float around your head.

- **Use it for:** Dashboard look, several facts at once
- **Duration:** 4.0 s
- **Parameters:** `big`='3', `big_label`='branches', `ring`=75.0, `ring_label`='done', `title`='Your Brand', `sub`='Your city', `footer`='Made with ZFX Studio'

### tier_list

A tier list drops in and your item flies to the top tier.

- **Use it for:** Rankings, comparisons
- **Duration:** 4.0 s
- **Parameters:** `title`='Best tareeqa?', `winner`='Hamara', `others`='Option B|Option C|Option D'

### receipt

A receipt prints out above your head.

- **Use it for:** Costs, order summary, what you get
- **Duration:** 3.5 s
- **Parameters:** `title`='RECEIPT', `lines`='Item 1 ... 1|Item 2 ... 1|Total ... 2'

### flip_countdown

A flip clock counts down.

- **Use it for:** Build up before a reveal
- **Duration:** 3.0 s
- **Parameters:** `start_from`=3, `label`=''

### stamp

A big stamp slams onto the screen.

- **Use it for:** Verdict: rejected, approved, sold out
- **Duration:** 3.0 s
- **Parameters:** `message`='SOLD OUT', `color`='#e4212e', `angle`=-12.0, `y`=0.74

### confetti_slam

A word slams in and confetti bursts, some behind you.

- **Use it for:** Wins, milestones
- **Duration:** 3.0 s
- **Parameters:** `word`='MUBARAK', `count`=150

### key_rain

Keyboard keys rain down behind you.

- **Use it for:** Shortcuts, tech tips
- **Duration:** 3.0 s
- **Parameters:** `keys`='Ctrl|C|V|Z|Shift|Enter', `count`=26

### orbit_cards

Your pictures circle your head, behind at the back and in front below.

- **Use it for:** Portfolio, many posts
- **Duration:** 4.0 s
- **Parameters:** `images`='', `count`=8, `speed`=0.22

### carousel_ring

Your pictures spin around you in a 3D ring and slow to a stop.

- **Use it for:** Collections, galleries
- **Duration:** 4.0 s
- **Parameters:** `images`='', `count`=10, `turns`=1.2

### phone_fan

Your pictures fan out like phones under a headline.

- **Use it for:** Showing many reels or products
- **Duration:** 3.5 s
- **Parameters:** `images`='', `count`=5, `headline`='Yeh sab hamara kaam hai'

### card_fan

Covers are dealt into a fan behind your head, one by one.

- **Use it for:** Series, catalogue
- **Duration:** 3.5 s
- **Parameters:** `images`='', `count`=9

### card_storm

Pictures pile up behind your head, one after another.

- **Use it for:** Overwhelm, 'so much content'
- **Duration:** 3.0 s
- **Parameters:** `images`='', `count`=16

### number_arc

Numbered tiles fan out in an arc above your head.

- **Use it for:** Top 5, series of tips
- **Duration:** 3.0 s
- **Parameters:** `labels`='Pehla|Doosra|Teesra|Chautha|Panchvan', `color`='#ffc42e'

### profile_grid

Your profile grid fills the wall behind you while a counter ticks.

- **Use it for:** Follower or post milestones
- **Duration:** 3.5 s
- **Parameters:** `images`='', `name`='Your Brand', `total`=100.0, `label`='posts'

### grid_place

You shrink into the middle of a 3x3 grid of your pictures.

- **Use it for:** 'This reel among all reels'
- **Duration:** 3.5 s
- **Parameters:** `images`='', `captions`=''

### broll_split

A picture on top with a tag, you below.

- **Use it for:** Show the product while you talk
- **Duration:** 3.5 s
- **Parameters:** `images`='', `tag`='Naya design'

### logo_orbit

Your logos pop onto white tiles and circle your head.

- **Use it for:** Partners, platforms you really use
- **Duration:** 4.0 s
- **Parameters:** `images`='', `count`=6, `speed`=0.18

### phone_frame

Your video shrinks into a reel card with icons.

- **Use it for:** 'Watch this reel', recaps
- **Duration:** 3.0 s
- **Parameters:** `handle`='@yourbrand'

### before_after

A slider sweeps across showing your footage before and after grading.

- **Use it for:** Colour or product transformations
- **Duration:** 3.0 s
- **Parameters:** `before`='Pehle', `after`='Baad', `strength`=1.0

### editor_timeline

A cinematic red grade with an editing timeline and moving playhead.

- **Use it for:** Behind the scenes, 'how I edit'
- **Duration:** 3.0 s
- **Parameters:** `title`='AUTO EDIT', `sub`='ZFX Studio'

### focus_lock

Corner brackets snap onto your face and the camera follows.

- **Use it for:** 'Listen to this'
- **Duration:** 3.0 s
- **Parameters:** `zoom`=1.3, `tag`=''

### point_out

A pause badge and a hand drawn arrow point to you.

- **Use it for:** Call out something on screen
- **Duration:** 3.0 s
- **Parameters:** `label`='Yeh dekhein', `color`='#ffc42e', `side`='right'

### doodle

Marker doodles draw themselves around you.

- **Use it for:** Playful emphasis
- **Duration:** 3.0 s
- **Parameters:** `message`='Yeh main', `color`='#ffc42e'

### select_resize

An editor selection box grabs your number and drags it bigger.

- **Use it for:** 'Double', 'grow'
- **Duration:** 3.0 s
- **Parameters:** `value`='2X', `color`='#3b82f6'

### wave_trim

Your voice waveform: silent ends collapse until only words remain.

- **Use it for:** Editing tips, 'cut the silence'
- **Duration:** 3.0 s
- **Parameters:** `title`='SILENCE CUT'

### progress_glitch

A progress bar runs while the picture breaks apart.

- **Use it for:** 'Delete this habit'
- **Duration:** 3.0 s
- **Parameters:** `message`='Purani aadat hata rahe hain', `color`='#58a6ff'

### tunnel

The frame repeats into itself and spins.

- **Use it for:** 'It goes deeper'
- **Duration:** 3.0 s
- **Parameters:** `speed`=1.0, `spin`=20.0

### dot_reveal

Your shot builds out of glowing dots, then snaps sharp.

- **Use it for:** Opening shot
- **Duration:** 1.8 s
- **Parameters:** `cell`=22

### studio_backdrop

A soft colour studio behind you, giant word and a profile card.

- **Use it for:** Creator intro
- **Duration:** 3.0 s
- **Parameters:** `word`='REELS', `name`='Your Brand', `handle`='@yourbrand', `button`='Follow', `color`='#c9b8ff'

### pill_clicks

A cursor clicks your points one by one as pills light up.

- **Use it for:** Feature lists
- **Duration:** 4.0 s
- **Parameters:** `pills`='Delivery|Warranty|Exchange|Gift box', `color`='#3b82f6'

### ramp_panel

The camera surges in with blur while a speed curve draws above you.

- **Use it for:** Speed ramp moments (pair with plan 'speed')
- **Duration:** 2.2 s
- **Parameters:** `top_speed`=4.0, `zoom`=1.3

### bar_chart

Bars grow to your real numbers, the biggest one in colour.

- **Use it for:** Comparisons, growth, survey results
- **Duration:** 4.0 s
- **Parameters:** `title`='', `data`='2024:40|2025:65|2026:90', `unit`='', `color`='#7c5cff'

### donut

A ring fills to your percentage.

- **Use it for:** One share or success rate
- **Duration:** 3.2 s
- **Parameters:** `value`=72, `label`='', `color`='#7c5cff'

### versus

Two sides compared, line by line.

- **Use it for:** This or that, before and after, us and others
- **Duration:** 4.5 s
- **Parameters:** `left`='Option A', `right`='Option B', `left_points`='', `right_points`='', `color`='#7c5cff'

### process_line

A line runs through your steps and lights each one.

- **Use it for:** How it works, timelines, history
- **Duration:** 4.5 s
- **Parameters:** `steps`='Design|Cast|Polish|Deliver', `title`='', `color`='#7c5cff'

### quote_card

Frosted card with a big quote mark, lines fade in.

- **Use it for:** A strong line, a saying, a customer's words
- **Duration:** 4.5 s
- **Parameters:** `quote`='Your line here', `by`='', `color`='#7c5cff'

### review_card

Stars fill up over a customer's words.

- **Use it for:** Real reviews only
- **Duration:** 4.0 s
- **Parameters:** `quote`='', `by`='', `stars`=5

### poll_card

A question with answers people can pick in the comments.

- **Use it for:** End with a question that gets replies
- **Duration:** 4.5 s
- **Parameters:** `question`='Which one would you choose?', `options`='A|B', `color`='#7c5cff'

### chapter_card

Short full-screen card with a chapter number and title.

- **Use it for:** New section in a longer video
- **Duration:** 1.6 s
- **Parameters:** `number`='1', `title`='Chapter title', `color`='#7c5cff'

### end_card

Closing card: logo, name, handle and one button, from the brand kit.

- **Use it for:** Last 3 to 4 seconds
- **Duration:** 3.5 s
- **Parameters:** `name`='', `handle`='', `cta`='', `logo`='', `color`='#7c5cff'

## Overlay

### progress_bar

Thin bar that fills over the whole video.

- **Use it for:** Keep viewers to the end
- **Duration:** whole video
- **Parameters:** `color`='#ffd400', `position`='top'

### letterbox

Cinema bars slide in.

- **Use it for:** Story or travel moments (16:9 and 1:1)
- **Duration:** 4.0 s
- **Parameters:** `size`=0.09

### watermark

Your logo or handle in a corner.

- **Use it for:** Brand every video
- **Duration:** whole video
- **Parameters:** `text`='@yourname', `image`='', `opacity`=0.85, `corner`='tr'

### lower_third

Name and role strip that slides in.

- **Use it for:** Introduce the speaker
- **Duration:** 3.5 s
- **Parameters:** `name`='Your Name', `role`='', `color`='#ffd400'

### particles

Floating dust, snow or confetti (seeded).

- **Use it for:** Celebration, winter, dreamy travel
- **Duration:** 3.0 s
- **Parameters:** `kind`='dust', `count`=70

### sticker_rain

The same sticker falls or rises all over the frame (seeded).

- **Use it for:** Celebrations, love, sale day
- **Duration:** 3.0 s
- **Parameters:** `name`='heart', `count`=16, `direction`='up'

### name_tag

Name and role in five styles: bar, line, tab, card, split.

- **Use it for:** Introduce a speaker; matches the theme
- **Duration:** 3.8 s
- **Parameters:** `name`='', `role`='', `style`='line', `color`='#7c5cff', `image`=''

### place_tag

A pin drops and the place name slides out of it.

- **Use it for:** Travel, shop visits, events
- **Duration:** 3.2 s
- **Parameters:** `place`='', `sub`=''

## Callout

### circle

Hand-drawn circle around a spot.

- **Use it for:** Point out a detail
- **Duration:** 2.0 s
- **Parameters:** `at`='0.5,0.5', `size`=0.22, `color`='#ffd400', `track`=False

### arrow

Animated arrow pointing at a spot.

- **Use it for:** Product feature, on-screen button
- **Duration:** 2.0 s
- **Parameters:** `at`='0.5,0.5', `size`=0.22, `color`='#ff3d71', `track`=False

### label

Text label with a leader line, can follow an object.

- **Use it for:** Name parts of a product or scene
- **Duration:** 3.0 s
- **Parameters:** `at`='0.5,0.5', `size`=0.18, `text`='Label', `track`=True

### loupe

Magnifier circle showing a detail larger.

- **Use it for:** Jewellery, textures, small text
- **Duration:** 3.0 s
- **Parameters:** `at`='0.5,0.5', `size`=0.2, `zoom`=2.4, `show`='0.75,0.22', `track`=False

### sticker

Your PNG follows the face.

- **Use it for:** Reactions, brand mascot
- **Duration:** 3.0 s
- **Parameters:** `image`='', `scale`=0.8, `offset`='0,-0.95'

### sticker_pop

Drawn animated sticker: heart, fire, diamond, ring, tick, laugh and more (zfx stickers).

- **Use it for:** React to a word the moment it is said
- **Duration:** 1.8 s
- **Parameters:** `name`='star', `at`='0.8,0.3', `size`=0.24, `motion`='pop', `track`=False

### emphasis_lines

Comic lines burst around a point.

- **Use it for:** Surprise, loud words
- **Duration:** 0.9 s
- **Parameters:** `at`='face', `size`=0.3, `color`='#ffffff'

### price_burst

Starburst with your price, the old price struck through.

- **Use it for:** Offers and launches; use real prices
- **Duration:** 3.0 s
- **Parameters:** `price`='', `old`='', `label`='', `at`='0.78,0.3', `size`=0.36, `color`='#ff3d71'

## Audio

### waveform

Bars that dance with your audio.

- **Use it for:** Podcasts, voice notes, music
- **Duration:** whole video
- **Parameters:** `color`='#ffffff', `y`=0.9, `bars`=40

### pulse_ring

Ring around the face that pulses with your voice.

- **Use it for:** Audio-first talking clips
- **Duration:** whole video
- **Parameters:** `color`='#37d67a'

## Text

### title

Big hook title that pops in, clear of the face.

- **Use it for:** First 3 seconds
- **Duration:** 2.8 s
- **Parameters:** `text`='Your hook here', `color`='#ffffff', `highlight`='#ffd400', `size`=100, `behind`=False

### typewriter

Text types itself out.

- **Use it for:** Quotes, prompts, definitions
- **Duration:** 3.0 s
- **Parameters:** `text`='Type your line', `size`=58

### keyword_behind

One giant word sitting behind the person.

- **Use it for:** Name the topic
- **Duration:** 2.2 s
- **Parameters:** `text`='WOW', `color`='#ffd400'

### checklist

Points appear one by one with ticks.

- **Use it for:** Educational lists, steps
- **Duration:** 5.0 s
- **Parameters:** `items`='First point|Second point|Third point', `color`='#37d67a'

### counter

Number counts up.

- **Use it for:** Results, prices, statistics
- **Duration:** 2.5 s
- **Parameters:** `to`=1000, `prefix`='', `suffix`='', `color`='#ffffff'

### cta

Call-to-action pill that bounces in.

- **Use it for:** End of video: comment, follow, link
- **Duration:** 2.5 s
- **Parameters:** `text`='Comment LINK', `color`='#ff3d71'

### hook_title

Opening title in six styles: rise, outline, blocks, one_word, highlighter, poster.

- **Use it for:** Hook, topic change; pick the style that suits the mood
- **Duration:** 3.0 s
- **Parameters:** `text`='Your hook here', `style`='rise', `size`=104, `color`='#7c5cff'

