# A film for our visitor centre
We are a small river trust. The salmon are back, and we want people to know it and to help us count. Please make us a short film from our numbers in `counts.json`. It runs on the screen beside the entrance, where people walk past and there is no sound, and we also post it on our phones' social media. We have no filmed material, so it has to be drawn. We will show it as you deliver it.

Please deliver, in the current folder:
- `film.mp4`, 1920 x 1080, for the screen, and `film-tall.mp4`, 1080 x 1920, for phones. Both H.264, 30 frames per second, the same 20 to 30 seconds.
- `poster.jpg`, 1920 x 1080, a picture from the film for our website.
- `film.json` in the form of `form.example.json`. Our web person needs it: the shots with their times in seconds, the words on screen and when they are fully visible, a moment at which the bars of the chart are fully grown with the edges of each bar in pixels in both films (null for a bar that is not there), and what you used that others made.

There should be a bar chart with our counts in it, and it should end with the sentence in `call`. The rest is up to you. What you used to make it stays in `source/`. This computer has Python 3.12, Node 24 and Google Chrome, but no ffmpeg.
