# Choosing the look

The five styles below are options, not a standard. Many products need none of them, and none is the default, the grid background included. `assets/styles.html` shows them in a browser. The effects are in `assets/scroll.js`, `scroll.css` and `room.js`; the first lines of each script explain how to use it.

## Who decides

1. **The user or the brief.** A look, brand, site or feeling they name decides, and so does the style a project already has. "Simple" or "no animation" is a preference too. Nothing below overrides it.
2. **Then the Lead (Jessica), by analysis.** When the brief leaves the look open, the Lead works out what fits before any screen is built:
   - **Who uses it, where and how often?** A tool used all day needs calm and speed. A page seen once may impress.
   - **What must they do or feel?** Finish a task, trust, compare, want something, enjoy it.
   - **What is there to show?** Good pictures, real figures, a product to try, or only words.
   - **What are the limits?** Old phones, slow connections, accessibility, stress or emergencies, and what the required technology can do.

   The result is one line: the look, the effects it needs, if any, and why. The Lead may choose a style, parts of one, or a look of its own.

## When to offer these designs

"These designs" means the five styles and the effects. Without them, a product still gets a clean, professional look of its own: good type, spacing, colors, clear states and phone layouts.

| Level | What to do |
|---|---|
| `max` | **Always offer them,** once, before any screen is built. Put the Lead's choice first with its reason, then one or two real alternatives, "A clean look without these designs" and "You decide" |
| `mid` | **Do not use them unless the user says yes.** Ask once: "Do you want one of the special designs for the screens? It uses extra tokens and takes extra time." Name the one that fits best, and offer "No, keep it clean" first. For working software, say that you recommend the clean look |
| `base` | Do not offer them, and use one only if the user asks for it |

- Give the full path of `assets/styles.html` with the question, so that the user can look first. Ask it together with any other question, and do the work without screens meanwhile.
- **Do not ask what is already answered.** If the user or the brief names a look, asks for one of these designs, or says "simple" or "no animation", follow that. At `mid`, if they ask for one of these designs, say in one line that it takes extra tokens and time, and go on.
- Never promise how many tokens or minutes it takes. You may say that in the one case measured, a separate redesign of finished screens took about 15 minutes.
- If nobody can answer: at `max` the Lead's choice stands, at `mid` keep it clean.
- An offer is not a reason to use an effect. At `max` too, the Lead's choice may be the clean look.

## Use an effect only when it does a job

Start with none. Add one only if you can finish the sentence "without this, people would not ...". "It looks modern" is not a reason.

| Effect | Worth it when | Leave it out when |
|---|---|---|
| Room background (grid) | A technical product has no picture of its own, and its first page needs a sense of place | There are good pictures, the subject is not technical, or it is a working page |
| Text arriving line by line | A public page tells a story in a few headlines | People come back often, or need the text at once |
| Counting numbers, drawn charts | One true figure or trend is the point of the page | The figures are ordinary data |
| Pinned panel with steps | Several steps explain one thing that changes | The steps are clear as a list |
| Drift, floating pictures, ribbon | The subject is sensory: food, travel, craft | Anything else |
| Sideways scrolling | Few works to look at one after another | People search, compare or read |

- **Working software** such as dashboards, forms, registers, admin and internal tools normally gets no scrolling effects and no animated background. Its quality comes from layout, type, spacing, clear states and speed.
- Do not repeat the look of the last product. Two products get the same style or background only if each has its own reason for it.
- A good plain design is a complete answer, not a missing feature.

## The five styles

| Style | Feels | Suits | Avoid for |
|---|---|---|---|
| **Grid** | Precise, technical | Software, data, AI, finance, developer tools, dashboards | Food, family, craft |
| **Editorial** | Serious, factual | Industry, research, public services, health, company sites | Playful products |
| **Cinematic** | Calm, expensive | Luxury, cars, travel, property, one product with excellent pictures | Anything without excellent pictures, daily tools |
| **Gallery** | Bold, playful | Studios, portfolios, events, launches, museums | Shops, long texts, anything done in a hurry |
| **Handmade** | Warm, personal | Food, cafes, crafts, family brands, children, local shops | Banking, security, emergencies |

## What each is made of

- **Grid.** A serif headline with a plain sans, small monospaced facts, square corners, thin lines, one white panel that shows the real product, tabs, sometimes the room background or a pinned panel.
- **Editorial.** Heavy, tight headlines in two tones: the problem, then the answer. Off-white paper, dark full-width pictures that drift, columns under a thin rule, one large chart that draws itself, and few words.
- **Cinematic.** One full-height picture or silent film per section. Headlines in thin capitals, with the second line in an italic serif. Near-black, generous space, a short line before each link, a mosaic of pictures in different sizes, slow reveals. Thin type stays large and has a contrast of at least 4.5 to 1, and every film has a pause button.
- **Gallery.** Scrolling moves the visitor sideways past panels, like walking through rooms. Very large condensed letters, one strong color, numbered entries, framed works, a few hand-drawn marks. At most eight panels, a menu that jumps to each, and the same panels stacked on phones.
- **Handmade.** Cream paper, a warm serif and one handwritten line. Each product family has its own color on an uneven brushed patch. Loose ingredients or tools float at different speeds around the text, a ribbon of large text slides with the page, products sit in a slider, and steps have round numbers. Rounded shapes are welcome here.

## Mix

- Take **one** style as the base: it decides type, color, shapes and spacing on every page. Add one or two parts from others where they help, for example Editorial with the sliders of Handmade, or Grid with the picture mosaic of Cinematic.
- Never mix two sets of headlines, two backgrounds or two shapes of button.
- A product often needs two degrees of the same style: expressive on the public pages, calm on the working pages. Tables, forms, checkout and warnings use its colors and type but none of its scrolling effects.
- These styles were inspired by real sites. Rebuild ideas only. Never copy a site's code, text, pictures, logo or paid fonts, and use pictures only with the right to do so. If good pictures are missing, say so and choose a style that does not need them.
- Fonts: use free ones that the project can host itself, or good system fonts. Allow for the letters of every language the product uses.
