# Detailed 3D models

How to show a plant, building, warehouse, machine or site as a model that people recognize at a glance, built from code. `assets/models.js` has the parts, `assets/model-example.html` shows them: 7 boxes of data, 8 draw calls. `assets/plant.js` adds sensors, results and changes, shown in `assets/plant-example.html`. `assets/motion.js` adds movement and time, shown in `assets/motion-example.html`.

## Is 3D the right choice?

Use it when position, height or line of sight matters, or when people must recognize a real place. Use a plan, a table or a picture when it answers the question sooner. A model is never the only way to an answer: the same facts also stand in text or a table.

## Two layers, never mixed

1. **The data:** positions and sizes from the user's files, in metres, with x east, y north and z up. Calculations, clicks and measurements use only this.
2. **The dressing:** heads, pipes, rails, ladders, bolts. It makes things recognizable and must never change a result.

- Offer a switch between "Detailed" and the plain shapes that the data or the calculation really uses.
- Say in one line on the page what is illustrative. Never let invented pipes or structures look like records of the real place, and never cover or move a real item with them.
- An item's body stays inside its own box, so labels, clicks and distances still fit. Platforms, rails and nozzles may stick out a little where nothing real is in the way. Extra scenery stays clear of real items, and disappears in the plain view.
- Pick the shape from the item's stated type or name. If neither says what it is, draw a clean box. Do not guess.

## Build it in this order

1. **Boxes first.** Draw every item as a box from the data, with its label. Check positions, heights and north against the source.
2. **Silhouette.** Replace each box with the two or three shapes that make its outline: a cylinder with domed ends, a frame with decks, a row of racks.
3. **The parts people look for.** See the table. Stop when someone who works there would name it without the label.
4. **Real sizes for small things.** They give the eye its scale: handrail 1.1 m, ladder rungs every 0.3 m, door 2.1 m, stair step 0.18 m, pallet 1.2 by 0.8 m, person 1.75 m.
5. **Materials, light and shadow.** Then labels and states. Then speed.

| Thing | What makes it recognizable |
|---|---|
| Horizontal vessel | Domed ends, two saddles, flanged nozzles on top, thin weld seams |
| Column or tower | Slim cylinder, round platforms with rails, one caged ladder, dome |
| Pump, compressor, motor | Skid frame, finned motor, coupling, round casing with two flanges |
| Heat exchanger | Long shell, flanged end cover, two nozzles, supports |
| Pipe rack | Portal frames every 6 m, beams on two levels, parallel pipes in different sizes |
| Steel structure | Posts, beams, open grating, rails, a brace or stair |
| Building | Window grid in the wall, not on it, a roof edge, door, plinth |
| Warehouse | Rack uprights and beams, pallets with slight variation, floor markings, dock doors |
| Machine or robot | Base, joints in a second color, cables, one warning color where it belongs |
| Site | Border, 1 m grid, north, 10 m scale bar |

A shape that is not in the table: collect three pictures of real ones, and write down what they all share. That list is what you draw.

## Make it look real, not decorated

- **Few materials:** one light paint, one steel, one deck grey, and up to three signal colors that mean something, such as a pipe's contents. Keep strong colors for results, warnings and the selected item.
- **Metal needs something to reflect.** Without a room or sky around it, steel looks like grey plastic. `stage()` adds a small built-in room, so nothing is loaded.
- **One sun, soft and light shadows,** high from one side, plus a soft fill from the sky. Shadows place things on the ground. Never pure black.
- **A long lens:** 25 to 35 degrees field of view. Wide angles make a plant look like a toy.
- **Open with the best view:** everything visible, about 25 degrees above the ground, tall things at the back.
- No glow, fog, spinning camera or shine in a view that people work with. Films and pictures made from the model follow `film.md` instead. In both, illustrative parts never look like facts.

## Labels, results and controls

- Labels are HTML in a fixed size, never text in the model. They must not cover each other: the important ones win, and changed or selected items always keep theirs.
- Show results as markers with a shape and a color, a legend with counts, and the words the rest of the product uses. A click opens the evidence.
- A continuous value, such as gas, heat or load, gets one color scale from light to dark, a legend with units, and the limit marked on it. Stop drawing where the calculation stops.
- Offer buttons for overview, plan and the main directions, plus zoom. The mouse wheel must not trap someone who is scrolling the page. Everything also works by keyboard, and on a phone.
- Without WebGL, show a plan drawing or the table, with a sentence that says why.

## Working views: sensors, results, movement and change

For a view in which people decide something, in any industry. Two kits help: `assets/plant.js` for sensors, results and changes, and `assets/motion.js` for things that move or change over time. The calculations behind them are in `simulation.md`.

| What it is | Examples | How to draw it | In the kits |
|---|---|---|---|
| Item with a known type | Pump, conveyor, robot, bed, turbine | Shape from its name, always inside its box. "Pump house" is no pump. Add the words of your field. Odd sizes stay boxes | `kindOf`, `fitInside` |
| Sensor | Gas detector, camera, thermometer, strain gauge | Exactly at its position. Its state is in the words, such as "T-4, 81 °C, above limit", not only in a color | `detector`, `label` |
| Something that spreads along a path | Gas, smoke, spray, a dose | Calculated path and width, in clear steps of one color. It ends where the calculation ends, with words such as "not known beyond 40 m" | `cloud`, `scale` |
| A value across a floor or area | Heat, noise, crowding, water depth, light | Colored squares. A square without a value stays empty | `field`, `scale` |
| Something that moves | Robots, trucks, people, ships, crane loads | Along its recorded or calculated track. Not drawn where its place is unknown | `track`, `movers` |
| A direction with a size | Wind, water flow, force | Arrows, with the scale in the legend | `arrows` |
| Movement too small to see | Bridge, tower, machine frame | Drawn larger, with the factor on the page | `bend` |
| Crowded area | Pipe module, plant room, cable duct | Frame and pipes inside the box. A part that comes too close to a sensor or source is left out | `pipeModule`, `reach` |
| A change | Scaffold, new wall, moved machine | See-through box in the change color, with a label. Draw removed items as a dashed outline | `scaffold` for scaffolds |
| Invented surroundings | Steel structure, racks, trees | Only on free ground, clear of everything real and of every result. No room means none | `freeSpot` |
| Results | Alarms missed, rooms too hot, late orders | One mark for each place, showing the worst of all cases there. An unknown result is an error, never "fine". The legend says whether it counts places or cases | `worstAt` |
| Close-up | The leak and its detectors, a queue, a cracked beam | From the side where the fewest of them stand behind something | `clearestView` |

- **Labels that matter** use `must: true`: they move until they are free, with a line back to their point. Quiet labels give way.
- **The switch between "Detailed" and "As calculated"** keeps its choice from screen to screen, and the line below it says what is shown, such as "The shapes are illustrative. The calculation uses the boxes."
- **Time** gets a slider, a play button, the time in words, and the speed of playback. Nothing starts by itself. Options are compared at the same moment.
- **Directions:** a small cube or a row of buttons with top, north, east, south and west. It also works by keyboard.
- **Placing something by clicking** also works by typing the position, and shows the position while the pointer moves. Escape cancels.
- **On a phone,** the legends stand below the picture, never on top of it.
- **None of this is a calculation.** The view draws results that tested code produced, and says so when one is missing.

## Keep it fast

- Merge parts that share a material, and use instances for things that repeat, such as pallets or bolts. Aim for under 60 draw calls and a first picture within 2 seconds on an ordinary laptop.
- Draw only when something changes. A still model must not use the processor.
- 12 to 16 sides for small pipes, 32 to 40 for large vessels. Drop the small parts when hundreds of items are far away.
- Limit pixel density to 2, use one shadow map, and free geometry, materials and textures when the view closes.
- Keep three.js in the project, with its license. Do not load it from a public server in a product.

## Who does what

| Person | Their part |
|---|---|
| Frontend Engineer (Alex) | Builds the model and the view |
| Cinematographer (Gordon) | Films and still pictures from the finished model: shots, light, camera, export |
| Domain Engineer (Sheila) | Which positions, limits, units and result words the view must show, and where the calculation stops. The model behind it follows `simulation.md` |
| Builder (Benjamin) | Delivers clean items: name, type, position, size and unit, checked for overlaps and swapped axes. Keeps calculations on the plain shapes |
| Researcher (Mike) | Real sizes, typical layouts and reference pictures, with sources |
| UX Adviser (Donna) | What the view must answer, and whether a plan or table would do it better |
| Reviewer (Louis) | Compares ten positions and heights with the source, north included, and proves that the dressing changes no result |
| Security Reviewer (Samantha) | Size limits on imported models, and what happens with broken or huge files |

## Check it

Take pictures at phone and desktop width from the overview, the plan and one low angle, and of the plain view. Look at them next to a picture of the real thing or the target, name the three clearest differences, and improve at least twice. Then check: nothing floats or sinks into the ground, no flickering surfaces, labels readable, no page errors, the draw calls (`renderer.info.render.calls`), and that the calculation gives the same result with the detail on and off.

For a working view, also check by script, not only by eye:

- Every drawn item lies inside its box, and no illustrative part comes too close to a sensor, a source or a result.
- From many directions and at both widths, no two visible labels overlap, and every label that matters is visible while its point is in the picture.
- The marks and the legend's counts match the results in the data, unknown ones included.
- What spreads or moves has the same place, size and value as the calculation at five chosen times, and nothing is drawn where nothing is known.
