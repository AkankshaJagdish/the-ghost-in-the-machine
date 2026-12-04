# Demo Script (target 2:52, window 2:45 to 2:55)

Narration is written for about 150 words per minute. Total: **432 words, about 173 seconds (2:52)**. The live site address is the placeholder token <LIVE_URL>; no deployment exists yet, so record against a local stack and do not show a public URL.

Rules: record only what you actually performed. Do not show `.env` values or any secret. If no LLM key is set, the story is a template, and the script says so. Do not call the Python orchestrator "Kiro Crew".

## Timecodes

| # | Time | Seconds | Words | Words per minute | Segment |
|---|---|---|---|---|---|
| 1 | 0:00 to 0:15 | 15 | 40 | 160 | Landing page |
| 2 | 0:15 to 0:49 | 34 | 85 | 150 | Upload the living room photo |
| 3 | 0:49 to 1:19 | 30 | 78 | 156 | Orbit, click the TV, sound |
| 4 | 1:19 to 1:44 | 25 | 56 | 134 | Second room |
| 5 | 1:44 to 1:59 | 15 | 38 | 152 | Reduced motion and mobile |
| 6 | 1:59 to 2:33 | 34 | 85 | 150 | Kiro artifacts |
| 7 | 2:33 to 2:45 | 12 | 31 | 155 | Tests |
| 8 | 2:45 to 2:52 | 7 | 19 | 163 | Close |
| | Total | 172 | 432 | 151 | |

Word counts are whitespace-separated tokens in the narration below, so they can be rechecked with `wc -w`.

## Narration

**1. 0:00 to 0:15: Landing page**

> Rooms are full of things that watch us. The Ghost in the Machine takes a photo of your room and haunts it. No stock scenes, no random props. Everything you are about to see is generated from that one photo.

**2. 0:15 to 0:49: Upload the living room photo**

> Here is a living room. A YOLO eleven nano model, exported to ONNX, runs on the CPU inside our backend image. It finds the sofa, the chair and the television, and reports a confidence score for each. Then our Haunting Engine places effects on those objects, not at random. YOLO only knows five kinds of furniture, so we say that plainly: windows, doors and mirrors never come from detection. Everything you see here was found in this photo. Watch the labels, and the confidence scores, in the response.

**3. 0:49 to 1:19: Orbit, click the TV, sound**

> The scene is fully interactive. Drag to orbit the room, or use the keyboard arrow keys. Click the television and its story beat appears. Each haunted object gets a line in a short ghost story, and the sound button toggles ambient audio. With no language model key set, the story comes from a template, and the interface says the tale is generic. Nothing is hidden. The same photo always gives the same objects, and the story names them.

**4. 1:19 to 1:44: Second room**

> Now a dining room. A different photo gives different objects: tables and chairs, a different set of effects and a different story. If a photo has none of our five supported objects, the app does not pretend. It shows a default haunted room and marks it clearly as a fallback, so you always know what happened.

**5. 1:44 to 1:59: Reduced motion and mobile**

> Accessibility matters here. With reduced motion switched on, the animation stops. On a phone sized screen the layout holds together, and when WebGL is missing, a text version of the scene still lets you read every story beat.

**6. 1:59 to 2:33: Kiro artifacts**

> We built this with Kiro's structure. Three specs describe vision, narrative and orchestration. Three steering files set the rules. Three hooks cover lint, tests and secret scanning. A local MCP server and a Power expose our asset library, and a Crew workflow defines the five stage pipeline, which a Python orchestrator runs. Property based tests with Hypothesis check the placement rules. One honest note: these ran in tests and scripts, and the next step is to exercise the hooks, Power and Crew inside Kiro itself.

**7. 2:33 to 2:45: Tests**

> One command runs lint, unit tests, the Hypothesis properties, the production build and a secret scan. It passes, and the repository lists exactly what we could not run. Nothing is hidden.

**8. 2:45 to 2:52: Close**

> The code is public. Repo files are MIT; the backend image is AGPL because of YOLO. Thanks for watching.

## Shot list and what to click

| # | Shot | Action |
|---|---|---|
| 1 | Landing page | Open the landing page. |
| 2 | Upload the living room photo | Click the call to action, choose the living room fixture, wait for the scene. Open dev tools and show the object labels in the /api/haunt response. |
| 3 | Orbit, click the TV, sound | Drag to orbit, press an arrow key, click the TV, read the beat, press the sound button. |
| 4 | Second room | Upload the dining room photo; point at the changed labels. Optionally upload the kitchen photo to show the flagged default room. |
| 5 | Reduced motion and mobile | Toggle reduced motion, then resize to a phone viewport. |
| 6 | Kiro artifacts | Show .kiro/specs/vision, a steering file, a hook, the MCP config. Only show what you actually did in Kiro on camera. |
| 7 | Tests | Show make lint test build scan finishing with exit code 0. |
| 8 | Close | Show the repo page and a card with the <LIVE_URL> placeholder. |

Fixtures: use `backend/tests/fixtures` photos (dining room and kitchen) and a living room photo you have rights to. The kitchen photo yields the flagged default room.

## Fallback if the live site cold-starts
<LIVE_URL> (once it exists) runs on Render free-plan services that sleep after 15 idle minutes, so the first request can take about a minute while both wake up.

1. Open <LIVE_URL> a few minutes before recording and run one upload to wake both services.
2. If the first request is slow, cut the wait in editing or narrate over a loading state ("Summoning..."), and do not claim it is instant.
3. If the site is down, record against the local compose stack (`docker compose up --build`, then `http://localhost:3000`) and say that it is local.
4. As a last resort, use the recorded screenshots in `docs/screenshots/` and say they are from a test run.
