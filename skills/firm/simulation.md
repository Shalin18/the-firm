# Models that move, change and predict

How to build a simulation, a dynamic model or a prediction in any field, and how to show it. `assets/simulation.py` has the calculations: plain Python, tested against known answers. `assets/motion.js` plays results back in 3D. `assets/motion-example.html` is a warehouse that uses both; `motion-example.py` made its data. Prove the result with `validation.md`.

## Is a simulation the right choice?

First try a formula, a table or a measurement. Simulate when things change over time, wait for each other, spread, or depend on chance, and when trying it for real is slow, costly or dangerous. A model is worth building only if its result can change a decision.

## The order of work

1. **The decision.** Who decides what, between which options, and which difference would change their mind? This sets how exact the model must be.
2. **One page before any code:** what is inside the model and what is not, the states, the inputs with units and real ranges, the rules or equations with sources, and what must be conserved: mass, energy, people, pallets, money.
3. **The simplest type that can answer it.** See the table. Add detail only when it changes the decision.
4. **A hand calculation** for one simple case. The model must reproduce it before it does anything else.
5. **Build it so that it can be repeated:** all inputs in one file, a fixed seed, the version of the data and the code stored with each result.
6. **Check the calculation:** conservation at every step, half the step size, extreme inputs, a second method.
7. **Calibrate on some measurements, test on others.** Split by time, site or machine. Compare with a plain rule, such as "same as yesterday". Report where it fails.
8. **Say how sure it is:** a range, not one number, the inputs that matter most, and where the model stops being valid.
9. **Compare the options under the same conditions:** the same demand, weather and seeds for each.

## Which type of model

| The question is about | Type | In `simulation.py` |
|---|---|---|
| Levels, speeds, temperatures or amounts that change smoothly | Rates of change, with events such as "tank empty" or "contact" | `solve`, `Event`; `stiff=True` when some parts react thousands of times faster; `wall=True` for a floor or end stop that nothing may pass |
| Waiting, sharing, capacity | Things that happen one after another, with chance | `Sim`, `Station`, `replicate` |
| Flow through pipes, ducts or wires | Balance in a network | `network` |
| Spread through a wall, soil, water or a pipe | Diffusion with a current, in one direction | `spread` |
| Shaking, resonance | Natural frequencies | `modes`, then `solve` for the movement |
| People, vehicles or animals that react to each other | Many simple actors with rules | Write the rules; `replicate` for the range. Compare the crowd's flow with measured flow |
| A value in the future, from its own past | Statistical forecast | `finance.py`: `forecast`, tested on past periods |
| Known physics with one unknown part | Physics first, and data only for the remaining error | `solve` and `fit`, tested with `score` |
| Money, returns, risk | Distributions and Monte Carlo | `finance.py`, and `finance.md` |

**Beyond this kit:** air or water flow in detail, stress in complicated shapes, fire and explosions in detail, weather, molecules. Use the field's proven software and a specialist. Never imitate it with a simplified picture. Say what the simple model leaves out.

## By industry

Examples to start from. The checks must hold whatever the software says.

| Industry | Typical question | Start with | Must hold | Show it as |
|---|---|---|---|---|
| Process, oil, gas, chemicals | How long until the tank overflows, the detector alarms or the reactor runs too hot? | `solve`, `network` | Mass and energy in = out + stored | Levels over time, detectors, spreading gas |
| Energy, batteries, grids | Does storage cover the evening peak? | `solve` with hourly data | Energy balance with losses, charge between 0 and 100% | Charge over time, flows on a map |
| Buildings, heating, ventilation | Comfortable and affordable in a heat wave? | `spread`, `network`, `solve` | Heat balance, air in = air out | Rooms colored by temperature |
| Structures, bridges, machines | Does it resonate, and how far does it move? | `modes`, `solve` | Forces balance; without damping, energy stays the same | Movement drawn larger, with the factor stated |
| Water, sewers, floods | Is there enough pressure at the far end? | `network`, `solve` | Flow in = flow out at every junction | Network colored by pressure, water depth on the ground |
| Warehouses, logistics, ports | Is a second dock or a fifth robot worth it? | `Sim` | Nothing disappears; mean number in line = arrivals x mean wait | Moving vehicles, crowded squares |
| Manufacturing | Where is the bottleneck? | `Sim` with breakdowns and changeovers | Output never exceeds the slowest step | Line with states, use of each machine |
| Hospitals, call centers, airports | How many staff for a wait under 15 minutes? | `Sim` with real arrival times | As in logistics; staff hours add up | Waiting time by hour, with its range |
| Traffic, stations, evacuation | How long until everyone is out? | Actors with rules, `Sim` for doors | People in = people out; door flow within measured values | Moving people, crowding on the floor |
| Vehicles, robots, drones | Can it stop, turn or reach in time? | `solve` with contact events | Speed, turn and grip limits; energy | Track with heading and speed |
| Environment, air, noise, soil | Where is the limit exceeded? | `spread`, or the regulator's own model | Mass balance, falls with distance | Map with the limit as a line, wind arrows |
| Mining, construction, heavy industry | Do trucks wait for the loader? | `Sim`, `solve` | Tonnes moved = tonnes loaded | Trucks on the site, state of each |
| Farming, food, cold chain | Does the product stay cold on the way? | `solve`, `spread` | Heat balance, water balance | Temperature along the route, field map |
| Health, epidemics, medicine doses | How does it spread, or leave the body? | `solve`, `fit` | People or amount add up | Curves with a range. Never a dose for a real patient |
| Finance, insurance | How bad can it get? | `finance.py` | Balance sheet balances | Distribution with the loss marked |

A field that is not here: ask what is stored, what flows, what waits, and what is random. Those four answers choose the type.

## Predictions

- **Lock the test away** before the first model, and split by time, so that the model never sees the future.
- **Name the horizon.** "Within 10% for the next 7 days, tested on the last 12 months" is a result. "Accurate" is not.
- **Give a range and test the range:** of the real values, about 9 in 10 must fall in a 90% range.
- **Refuse outside the known.** Inputs beyond the data that built the model get a warning or no answer.
- **Watch it in use:** compare each prediction with what happened, and set beforehand at which error it is calibrated again or switched off.
- **Causes are not patterns.** A pattern in past data does not say what happens when someone changes something. That needs known physics, rules or an experiment.
- **A live copy of a real thing ("digital twin")** is only that if it receives current measurements, corrects itself with them, and shows the age of its data. Otherwise call it a model.

## Showing it

- Play back stored results. The picture never calculates anything, and depends on time alone, so a jump, a film and a test show the same.
- `track` gives the place at a time and returns nothing where nothing is known. `movers` draws vehicles, robots or people; `field` colors a floor; `arrows` shows wind, flow or force; `bend` shows movement; `clock` plays and pauses.
- Show the time, the speed of playback, and which run it is. One run of a random model is an example: put the average and its range beside it.
- State what is not in the model, next to the result. State the factor when movement is drawn larger.
- The answer stands in words or a table first. The animation explains it.

## Who does what

| Person | Their part |
|---|---|
| Domain Engineer (Sheila) | Type of model, equations and rules with sources, what is conserved, valid range, known cases |
| Data and AI Specialist (Lola) | Input data, calibration, predictions, the locked test, watching it in use |
| Builder (Benjamin) | Repeatable runs, stored inputs and results, speed, limits on size and time |
| Researcher (Mike) | Published cases, measured data and typical values, with sources; which proven software the field uses |
| Frontend Engineer (Alex) | Playback, controls, comparison of options |
| UX Adviser (Donna) | Whether people read the range and the limits correctly |
| Planner (Katrina) | The options to compare, real shifts, calendars and capacities |
| Reviewer (Louis) | Half the step, second method, conservation, a held-back case |
| Security Reviewer (Samantha) | Extreme and hostile inputs, endless runs, results that look fine but are wrong |
| Cinematographer (Gordon) | Films with a true or stated time scale |

## Traps

- A step that is too large gives smooth, believable and wrong curves.
- Averages hide queues: a dock that is busy 95% of the time on average has long lines.
- Starting empty makes a system look faster than it is. Leave out the warm-up time.
- Many parameters fit anything. If the data cannot tell two apart, `fit` refuses: measure something else.
- Seconds and hours, gauge and absolute pressure, degrees and radians, power and energy.
- Changing the model until it gives the expected answer. Write down every change and its reason.
