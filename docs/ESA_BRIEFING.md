# ESA Briefing — PW26_SAS-03 (End Semester Assessment)

Deck: `docs/PES_ESA_DECK.pptx` (42 slides, about 76 MB with three embedded videos; on the
Desktop as `5_ESA_Deck.pptx`). Speaker notes on every slide name the presenter, give the
script, the numbers behind the slide and likely questions with answers. Open it in
**Presenter View**.

## How the four evaluation criteria map to the slides

| Criterion | What the panel looks for | Slides | Lead |
|---|---|---|---|
| **a. Project Demonstration** | Successful execution under demonstration conditions; module-wise functionality; integration | 16 live-loop plan · 17 both app recordings · 18 execution under demo conditions · 19 data set creation · 37 project video (2:30) | Khushee drives the phones, Vidisha narrates |
| **b. Presentation** | Objectives, research gaps, research frontiers, methodology, implementation | 3 abstract · 4 objectives and research gap · 5–15 architecture, modules, five algorithms (four flowcharts) · 32–33 research frontiers | Vidisha, Kanak, Khushee, Kaustubh |
| **c. Depth of Understanding** | Technical justification, architecture and algorithms, code interpretation, individual contribution, critical analysis | 24–26 ablations and tuning · 27 interpretation and justification (with code locations) · 28 critical analysis · 29 individual contributions | Kaustubh, Kanak, Vidisha; each member answers for their own code |
| **d. Results and Discussion** | Results with graphs and tables, comparative analysis, interpretation, findings, limitations | 20 results against estimates · 21 comparison with baselines · 22 survey validation · 23 fairness, limits, implications | Kaustubh, Vidisha |

Other sections the template asks for: 30–31 other domains (Vidisha) · 34–38 documentation:
report, IEEE paper, target venues, project video, A3 poster (Kanak, Kaustubh, Khushee) ·
39–41 references.

**Code interpretation.** `docs/DEFENSE_NOTES.md` has a walkthrough per member with file and
line numbers: `run_prediction` and `guard` (Kanak), `compute_behavioral_features` and
`save_chat` (Kaustubh), `PassiveMonitorService.checkForegroundGame` and the voice pipeline
(Khushee), `AlertTriage` and notification routing (Vidisha). Be ready to open your file.

## Timing

Spoken total is about 24 minutes (22 if the optional slides are skipped), plus video. Do not
play all 7 minutes of the two recordings on slide 17: either do the live demo there, or play
the short cuts in its notes (child 0:36–2:16, parent 1:00–1:50). Play the 2:30 project video
on slide 37 in full: the template asks for it.

## Demo-day checklist (details in `DEMO_RUNBOOK.md`)

1. **Morning:** reseed the demo family with `backend/seed_demo.py` (runbook § "Health check +
   (re)seed"); phones charged, both apps signed in, monitoring notification visible.
2. **T−30 min and T−2 min:** wake the cloud backend — GitHub → Actions → *keep-backend-warm* →
   *Run workflow* (a cold start takes about 40 s).
3. **On the presentation laptop:** open the deck in Slide Show and click each video once
   (slides 17 and 37) to check picture and sound. Bring the deck on a USB stick: at 76 MB it
   is too big to e-mail.
4. **Fallback:** if the live demo fails, play the project video (slide 37); it shows the same
   loop, recorded on real phones.
5. **Say up front:** the parent recording masks one offensive word in the chat analysis;
   the history on screen is seeded demo data; this is a screening aid, not a diagnosis.

## A3 poster

Corrected on 8 Dec 2026 and shown on slide 38 (`docs/esa/media/poster.pdf`; on the Desktop as
`7_A3_Poster.pdf`). The title reads **AI-Driven Gaming Addiction Screening System**,
Vidisha's name is spelt correctly, the load test reads 288 requests from 24 threads on a
development machine, the top-4 reasons sit on the dashboard, parent ratings feed a threshold
tuner the team applies by hand, and the 96.8% Hindi precision is for Devanagari. Every number
on it matches the result files. **Print it on A3 and bring it.**

## Status to state honestly if asked

- Report: 91 pages, all of the guide's corrections incorporated on 8 Dec 2026; her final
  sign-off is pending.
- IEEE paper: 6 pages, ready in conference format, guide as fifth author; not submitted;
  the AI-use note in the Acknowledgment is still to be decided.
- Never claim ethics approval, clinical accuracy or a diagnosis.
