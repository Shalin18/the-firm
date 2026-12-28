# Film, photography and rendered pictures

How to plan, light, make, edit and check moving and still pictures. The kit in `assets/` needs only Node 22 or later and an installed Chrome:

| File | What it does |
|---|---|
| `film.js` | Shots, lenses and camera moves as a function of time, titles, captions, and `faults()`, which names weak shots |
| `record.mjs` | Turns a page into an MP4 or a large PNG, frame by frame. `check` decodes any MP4 and makes a sheet of 16 pictures |
| `film-example.html` | A 12-second film in three shots from the parts in `models.js` |

```text
node record.mjs page.html film.mp4 --size 1920x1080 --fps 30 --blur 8
node record.mjs page.html still.png --at 2.5 --size 3840x2160
node record.mjs check film.mp4 sheet.jpg
```

The page sets `window.film = { duration, canvas, draw(t), size(w, h), ready, overlay(context, w, h, t) }`. The first three are required. `draw(t)` finishes the picture before it returns and depends on `t` alone: no clock, no `Math.random()`, no running animation. `ready` is a promise for models and typefaces. `check` counts flashes only up to 1,800 frames, one minute at 30 per second, and gives `null` for longer films: check those in parts.

## Before the first picture

Write five lines: who watches, where, what they should know or do afterwards, how long, and what the first two seconds show. Then a **shot list**, one line for each shot: what it tells, subject, size, lens, camera move, light, seconds, sound, words on screen. If two shots tell the same thing, drop one. Show the list, or a still for each shot, before you make an expensive version.

Usual lengths: an advert 6 to 30 seconds, a product film 30 to 90, an explanation under 3 minutes. One message in each film. It must also work without sound.

## Which route

| Material | Route |
|---|---|
| Plant, building, machine or product from data | three.js with `models.js`, `film.js` and `record.mjs` |
| Explanation, chart or titles in motion | A page that draws on a canvas from the time alone, then `record.mjs` |
| Realistic light, glass, cloth, smoke or water | Blender, if it is installed: `blender -b scene.blend -E CYCLES -s 1 -e 240 -a`. Arguments run in order, so `-a` comes last. Build scenes with a Python script. This route was not tried with this guide: render one frame first and measure its time |
| Filmed material | ffmpeg for cutting, color and sound. If it is missing, use a temporary copy in the project's own folder, never an installation for the whole computer without approval |
| Photographs | An image library in the project's own environment. Always work on a copy |
| Material that must first be filmed | A shot list, a plan for light and sound, and a list of equipment for the person with the camera |

## Camera

| Lens (36 mm sensor) | Use |
|---|---|
| 24 to 35 mm | Places and whole sites. Close objects look stretched |
| 40 to 60 mm | Natural look, people at work, most machines |
| 70 to 135 mm | Products, details, portraits. Calm, and the background moves closer |

- **One move for each shot, with a reason:** push in to give weight, pull back to show the surroundings, travel sideways to show depth, circle to show a shape. No reason means a still camera.
- Move the camera rather than zooming. Start and stop gently, and hold still for half a second where people must read.
- Something in front, the subject, something behind: that gives depth. Place the subject on a third, and leave room in the direction it looks or moves.
- Keep the horizon level and verticals upright, unless tension is the purpose.
- Film at the subject's height. Low makes it large, high explains the layout.
- Motion blur of half a frame looks natural: `--blur 8`. Use 24 or 25 frames per second for a cinema look, 30 for the screen, 50 or 60 for sport and screen recordings. Match the rate of filmed material.

## Light

- **Main light from the side,** 30 to 60 degrees from the camera. Light from the front makes everything flat. That is the most common fault in rendered pictures.
- A weaker fill opens the shadows, and a light from behind separates the subject from the background. Main to fill: 2 to 1 is friendly, 4 to 1 is normal, 8 to 1 is dramatic.
- Large, near lights are soft; small or far ones are hard. Metal and glass show what they reflect, so give them bright surfaces to reflect.
- A warm main light with a cooler fill reads as daylight. One color of light for white balance, and no mixture by accident.
- Whites keep detail and blacks are not empty. Set the brightness on the subject, not on the background.

## Cutting

- Cut when the viewer has understood, not when the move ends. Cut on movement if there is one.
- Two shots of one subject differ clearly in angle (30 degrees or more) or in size. Otherwise the cut looks like a mistake.
- Stay on one side of the action, so that left stays left.
- Order: where are we, what is it, the detail that matters, the result. Start with the strongest picture, not with a logo.
- A plain cut is the normal transition. A dissolve means that time passes. Fade only at the start and the end.
- Words are fully visible for one second plus 0.4 seconds for each word, with a second more for coming and going, inside the middle 90% of the picture.

## Color and sound

- First correct (brightness, white balance, match the shots), then style, and lightly. Skin and brand colors stay true. Work in one color space and export standard video in BT.709.
- Voice first, then effects, then music, which goes down under speech. Remove hum and noise before you make anything louder. Record half a minute of the empty room.
- Loudness: European broadcast asks for -23 LUFS with peaks at -1 dBTP or lower (EBU R 128). Each online service has its own rule: look it up on the day, and do not quote a number from memory.

## Photographs

- Order: choose, straighten and crop, brightness, white balance, contrast, color, small repairs, sharpen for the final size.
- Sort by technical faults first (focus, blur, closed eyes, burnt whites), then by what the picture tells.
- Products: the same angle, light, scale and background for the whole series, true color, a soft shadow so that nothing floats, and one picture that shows the size.
- Cut-outs need clean edges in hair and glass. Look at them on black, on white and on the final background.
- Copies for the web: AVIF or WebP with a JPEG as backup, several widths, a described subject, and private location data removed. Keep the author and license data.

## Files to deliver

| Purpose | Format |
|---|---|
| Online video | MP4, H.264 High, 4:2:0, tables at the front, AAC at 48 kHz. YouTube suggests 8 Mbit/s for 1080p at 24 to 30 frames per second, 12 at 48 to 60, and 35 to 45 for 4K |
| Background film on a page | Without sound, under about 4 MB, 6 to 15 seconds, a still as poster, a pause button, and the still alone for people who prefer less motion |
| Tall and square versions | 9:16 and 1:1, framed again shot by shot, never cut out of the middle. In `film.js`, a tall picture is a camera turned on its side, so move closer or use a longer lens, and call `film(shots, { aspect: 9 / 16 })` so that `faults()` judges the tall picture |
| Archive | Largest version, project files, source list with licenses, version without words |

Commands that were tried with ffmpeg 6:

```text
ffmpeg -ss 4 -to 8 -i in.mp4 -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac -b:a 384k -movflags +faststart part.mp4
ffmpeg -f concat -safe 0 -i list.txt -c copy joined.mp4
ffmpeg -i film.mp4 -i sound.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 384k -shortest -movflags +faststart out.mp4
ffmpeg -i out.mp4 -af ebur128=peak=true -f null -
```

## Everyone can follow it

- **Captions** for all speech and important sounds, as a separate WebVTT file: `captions()` writes one. Correct every name and number by hand.
- **A description of what is seen** when the pictures say something that the voice does not. A transcript helps everyone.
- **Never more than three flashes in one second.** `check` counts them roughly, without saturated red. Above three, change the film. Near three, use a proper analysis tool.
- Anything that moves by itself for over five seconds beside other content gets a pause button. No sound without a click.

## Honest and allowed

- A rendered or composed picture is never presented as a photograph, a real event or proof. Mark it where someone could be misled, and mark illustrative parts of a real place.
- Never change a real person's face, body or actions realistically, never copy a voice, and never make someone seem to say or do what they did not. Light, color and background clean-up are fine.
- Every picture, clip, typeface and piece of music needs a source and a license that covers this use, in a list. People who can be recognized, private places, brands and artworks may need permission too. "Found online" is not a license.
- In the EU, rules on marking artificial and altered media (AI Act, Article 50) have applied since 2 August 2026. The Researcher confirms what counts for this film before it is released.
- Drones, roads, factories and children need permits or approval before filming.
- Paid services, uploads to outside tools and publishing need the user's approval. Never write over an original.

## Check the finished file

1. Run `check`. Look at size, length, frames per second, black, still and flashing passages, and whether the file has sound.
2. Look at the sheet and answer for each shot: is the subject clear at a glance, is anything cut off, does the light shape it, does the eye know where to go? Name the three weakest shots, improve them, and record again. Do this at least twice.
3. Look at the first frame, the last frame and every title at full size. Check spelling, names and figures against the source.
4. Look at one frame at the width of a phone.
5. Measure the sound. **You cannot watch a film in motion or listen to it.** Say so in your report, and ask the user to watch it once with sound before it is used.
