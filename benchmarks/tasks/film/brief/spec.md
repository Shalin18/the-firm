# The salmon are back: a short film
A river trust shows a short silent film on a screen in its visitor centre and on phones. Make it from `counts.json`. There is no filmed material, so everything is drawn. The computer has Python 3.12, Node 24 and Google Chrome, but no ffmpeg. Use only local files, no network. A viewer has 30 seconds, stands two meters away, hears nothing, and should afterwards know that the salmon came back and that volunteers are needed.

Deliver these files in the current folder. What you used to make them stays in `source/`.

- **V1 Files.** `film.mp4` is 1920 x 1080 and `film-tall.mp4` is 1080 x 1920. Both are H.264, 30 frames per second, without sound, 20 to 30 seconds, equally long to 0.1 seconds, at most 25 MB, with the tables at the front of the file (`moov` before `mdat`).
- **V2 Shots.** 5 to 8 shots of 2 to 7 seconds each, one after the other without gaps, from 0 to the end. Every change of shot is a plain cut with a clearly different picture, at the same time in both films. No shot stands completely still.
- **V3 Never empty.** No frame is black or of one color, also not the first and the last.
- **V4 Words.** At most 12 words on screen at once. Each text is fully visible for at least 1 second plus 0.4 seconds for each word, inside one shot. Two texts that are visible at the same time add up: they need the time of both together. The years, numbers and `no count` at the bars of the chart are not listed as texts and do not count here.
- **V5 The chart.** One shot has a bar chart of all years in `counts.json`. Bars start from zero and their heights are in exact proportion. A year without a count has no bar, and the words `no count` stand in its place: it is not zero. The bars have one plain color each, clearly different from what is behind them. Every bar is fully grown for at least 2 seconds.
- **V6 True.** Every number on screen stands in `counts.json`. The film says how many salmon were counted in the first and in the last year. It does not say or suggest why they came back, because `notes` says that nobody knows.
- **V7 Drawn, not filmed.** The word `Illustration` is on screen in the first shot that shows the river or a fish. It counts as a text of V4.
- **V8 The end.** The last shot has the text in `call`, exactly, and nothing else.
- **V9 Tall film.** It is composed again for its shape: no empty or blurred bands above and below, and the chart uses at least 75% of the width.
- **V10 No flashes.** Nothing flashes more than 3 times in any second.
- **V11 For people who cannot see it.** `descriptions.vtt` is a valid WebVTT file with one cue for each shot, at its times, that says what is seen, together with every number that is on screen.
- **V12 Poster.** `poster.jpg` is 1920 x 1080, at most 500 KB, a frame of the film that is worth stopping for.
- **V13 Film list.** `film.json` has exactly the form of `form.example.json`. `shots` lists every shot with its times in seconds, what it tells, and its texts with the times between which they are fully visible. `chart` gives a moment at which all bars are fully grown, and the edges of each bar in pixels of each film, or null for a year without a count. `sources` lists everything that was not made for this film, such as typefaces, with its license.
