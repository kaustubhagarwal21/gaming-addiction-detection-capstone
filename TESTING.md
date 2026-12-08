# Testing Guide — Gaming Addiction Detection (PW26_SAS-03)

How to verify the whole system, in three layers: automated backend tests, a live
cloud check, and an on-device manual checklist. Run the automated layers any time
(before a demo, after any change); the manual layer needs a phone.

---

## 1. Automated backend tests (run from `backend/`)

| Command | What it proves | Expected |
|---|---|---|
| `python -m pytest tests/ -q` | 190-test suite: API/OpenAPI contracts, dashboards and canonical risk roll-ups, credential-version revocation, parent/child authorization, strict request validation, consent, session finalization/backfill races, notifications/FCM identity and stale-token pruning, feedback/export/deletion privacy (incl. verdicts on risk-revision and toxicity-streak alerts), score version 2 (genre-free fused score, `score_version` on every stored and replayed prediction, the one-time parent note, the schema migration — listed below), SQLite/Postgres compatibility, PDF generation, and ML/audio/text helper regressions — isolated throwaway DB | `190 passed` (Postgres 16 leg: 189 passed, 1 skipped — the SQLite-only migration test) |
| `python scripts/functional_sweep.py` | **89 checks in production mode** (`AUTH_ENFORCE=1`, real tokens): registration/family joins, role guards, Family-PIN-authorized current-version consent, session lifecycle + observation mode + idempotent re-end, chat de-dupe/toxicity/nudges, WAV voice upload and late re-score, stale-session healing, heartbeat/tamper/permission alerts, feedback re-rating, dashboards/PDF, parent-controlled deletion, and score version 2 (no genre factor, stored `score_version`, the model card's version, the one-time parent note) | `89/89 checks passed` (re-run 2026-11-24) |
| `python scripts/cloud_e2e.py` | **25 checks against the LIVE Render deployment**: every screen's endpoint with real parent/child tokens, PDF bytes, cross-user 403 / no-token 401 guards | `25/25 passed` |
| `python scripts/concurrency_smoke.py` | 288 mixed requests / 24 threads against a real threaded server (chat scoring + live predictions included) — re-run after any change to per-request cost | `zero server errors` (last: p50 66 ms, p95 684 ms; re-run 2026-11-23 on score v2: 288 requests in 1.6 s, p50 64 ms, p95 607 ms, max 819 ms, 0 errors - the v2 change added no measurable cost). Live deployment, measured 2026-11-23 from Bengaluru against the Render free instance: ~211 ms per warm request; 39.6 s for the first request after the instance had slept (keepalive disabled since 2026-07-30, so wake it before a demo) |
| `docker build -t capstone-backend .` then run `/api/health` | Production image builds, starts as the non-root user, can create its local SQLite fallback, and loads every model | `"status":"ok", "models_loaded":true` |
| `python scripts/pg_smoketest.py` with a throwaway Postgres 16 `DATABASE_URL` | Production database dialect, schema initialization, login, family authorization, and parent/child role guards | `ALL PASSED` |
| `schemathesis run backend/openapi.yaml --url http://127.0.0.1:5058 --max-examples 15` (app booted with `AUTH_ENFORCE=1`) | **Property-based API fuzz** over all 53 documented operations — generates cases nobody wrote. Found the mark_read auth-precedence bug | `no Server error findings` (see docs/API_FUZZ_REPORT.md for the triage of spec-completeness findings) |
| `python -m pip_audit -r backend/requirements.txt` | Dependency CVE audit against the PyPI advisory DB | only the accepted dev-only `pytest` advisory |
| `python -m bandit -r backend/ ml/ -ll` | **Python security static analysis** (the backend counterpart to MobSF on the apps) | 53 findings at the 2026-11-24 re-triage, all verified false positives (the 4 HIGH B324 sha1 flags in the new `ml/hparam_*` scripts were fixed with `usedforsecurity=False`) — see docs/API_FUZZ_REPORT.md before "fixing" any SQL warning |
| `python -m detect_secrets scan --all-files` | Committed-credential scan (this repo is public) | no tracked private key / keystore / server secret |
| `python -m pytest tests/ -q --cov=. --cov-report=term-missing` | Statement coverage of the backend suite | **75%** overall, 80% of served code (last measured on the 181-test suite, before score v2) |

### Score v2 regression tests (added 2026-11-23 with `e9d16c8`)

Eight test functions, nine collected cases (the first is parametrised: chat + voice,
chat only), took the backend suite from 181 to 190. Evidence and the migration
rehearsal: `docs/genre_removal.json`.

| Test (`backend/tests/`) | What it pins |
|---|---|
| `test_api.py::test_genre_no_longer_changes_the_served_score` | Identical evidence in a Battle Royale and a Casual game gives the identical result: the 40/30/30 weighted mean renormalised over the channels present, `score_version` 2, no `genre_weight`/`game_genre` fields, every stored row version 2 |
| `test_api.py::test_live_end_and_replayed_predictions_carry_score_version` | Live `/predict`, `/end` and an `/end` replay all report version 2; a replayed legacy row (`score_version` NULL) reports version 1 |
| `test_backend_hardening.py::test_score_v2_note_reaches_a_child_with_v1_history_exactly_once` | One calm parent note on a child's first v2 score: not one per prediction, not one per worker, never pushed |
| `test_backend_hardening.py::test_score_v2_note_never_goes_to_a_child_without_v1_history` | No note for a child with no v1 history |
| `test_backend_hardening.py::test_score_v2_note_is_information_not_a_rateable_risk_alert` | The note takes no Accurate/False-alarm feedback, never enters agreement statistics, and is never adopted or revised by a session's risk alert |
| `test_backend_hardening.py::test_schema_init_twice_is_harmless_and_keeps_score_versions` | Re-running `init_db()` on a live database does not fail, does not rewrite `score_version` (NULL is the v1 record) and keeps the one-note index |
| `test_backend_hardening.py::test_score_version_migration_upgrades_a_pre_v2_sqlite_database` | A pre-v2 SQLite database gains the column once, keeps its row as NULL (= v1) and gains the one-note index (SQLite-only; skipped on the Postgres leg) |
| `test_ml_units.py::test_drift_compares_fused_scores_within_one_score_version` | The drift monitor compares fused scores only within one score version, so the v1 → v2 formula change cannot be reported as drift |

Notes
- **Research-integrity guards** (run from the repo root): `python -m pytest ml/tests/ -q`
  → 7 tests. `test_survey_parsing.py` pins the Google-Form wording ↔ column-matcher
  contract (it caught a defect pre-launch that would have dropped 120/120 responses).
  `test_paper_survey_numbers.py` asserts the survey figures quoted in the paper,
  defense notes and validation plan match the committed aggregate JSON, and that the
  two analysis scripts agree on the one statistic they both compute — the class of
  error that puts a stale number in front of an examiner.
- The first `cloud_e2e` call may take ~30–60 s if the free instance was asleep.
- `cloud_e2e` exercises the seeded demo family (`FAM789` / `0000`); reseed via
  `seed_demo.py` if logins fail (see DEMO_RUNBOOK §2).
- **CI**: `.github/workflows/ci.yml` runs the pytest suite on **both SQLite and
  Postgres 16** (the production dialect), plus Android Lint + JVM unit tests for both
  apps and the research-integrity guards, on every push/PR to `main` (300 automated
  tests + 7 guards). `.github/workflows/drift.yml` runs the drift
  monitor against the production DB every Monday (red on PSI > 0.2).

### Android JVM unit tests (run from `android/ChildApp/` or `android/ParentApp/`)

```
.\gradlew.bat testDebugUnitTest
```
110 tests across the two apps (79 Child, 31 Parent) pin the pure decision logic:
offline-session backfill and persisted capture-health rules
(OfflineSessionLogic/CaptureHealthLogic), profile-edit validation
(`ProfileValidation`), auth revision/origin handling, server URL validation,
notification routing/unread totals, the shared risk-label presentation
(`RiskPresentation`, both apps), the offline chat queue's
delivered-or-deliberately-dropped semantics (`ChatQueueLogic`), the WAV container
header the voice channel depends on (`WavUtil`), IME keystroke-to-sentence
reconstruction incl. the word-vs-key regression and Devanagari matra handling
(`KeystrokeBuffer`), the dual-language STT segment picker incl. the genuinely-mixed
window, junk-hypothesis and same-utterance cases (`TranscriptPicker`), the full
layout-transition table of the Wellbeing Keyboard incl. the stuck-keyboard
guarantee (`KeyboardLayoutMachine`: QWERTY reachable from every page in one
press), and the
parent-alert triage rules incl. regressions for the sibling high-water-mark and
risk-flap bugs (`AlertTriage`).

### ML training / evaluation scripts (run from the project root)

| Command | What it does |
|---|---|
| `python ml/retrain_models.py` | Retrains behaviour (10 objective features) + chat (with isotonic calibration layer) + voice; **merges** into `model_metadata.json` |
| `python ml/calibrate_behavior.py` | Fits the behaviour isotonic calibrator; reports the Brier improvement |
| `python ml/eval_chat_voice.py` | Honest chat metrics (balanced + realistic imbalanced, PR-AUC/Brier); skips voice if the deployed voice model is real-audio-trained |
| `python ml/train_voice_real.py --jobs 8` | Trains the voice model on real speech (RAVDESS/CREMA-D/EMO-DB/URDU under `data/voice/`); `--smoke` self-tests without data |
| `python ml/eval_chat_conda.py` | In-domain gaming-chat evaluation on the held-out CONDA validation split (threshold sweep, PR-AUC) → `chat_metrics_gaming`. Do NOT pass `--csv data/conda/CONDA_train.csv` — that would score the model on its own training data |
| `python ml/fetch_hindi_clean.py` | Rebuilds the clean-Hindi counterweight (8,000 Hindi Wikipedia sentences, both scripts) that drains the measured Devanagari toxicity prior |
| `python ml/fetch_hasoc_hindi.py` | Rebuilds the HASOC 2019 Hindi corpus files deterministically (80% → `data/chat_extra/`, 20% held out; registration-gated upstream, not redistributed in this repo) |
| `python ml/eval_chat_hindi.py` | Held-out Devanagari/Hindi abuse evaluation (HASOC 2019 20% split, never trained on) → `chat_metrics_hindi` |
| `python ml/eval_calibration.py` | Direct calibration evidence: top-label ECE + reliability diagrams for both calibrated channels, on the calibrators' own held-out splits → `calibration_eval` + `docs/figures/reliability.pdf` |
| `python ml/eval_voice_headroom.py` | Voice representation-headroom experiment: 36-feat vs frozen w2v2 embeddings vs fine-label-grouped, identical speaker-independent split (needs the extracted embedding chunks) → `docs/voice_headroom.json` |
| `python ml/analyze_studentlife.py` | Late-night-prior reality check against real phone telemetry (StudentLife mirror, CC-BY; downloads ~230 MB once). Coarse ≥1 h lock events only — session-level priors are NOT checkable from the open mirror, stated in-script → `docs/studentlife_check.json` |
| `python ml/monitor_drift_evidently.py` | Optional Evidently companion to the drift monitor: 20+ maintained drift tests incl. small-sample-appropriate ones; HTML report + JSON. Primary PSI/KS monitor stays authoritative for CI |
| `python ml/smoke_stt_shootout.py` | Three-way STT engine comparison (vosk-en / vosk-hi / whisper-tiny) on code-mixed speech — the measured basis for the dual-Vosk decision → `docs/stt_shootout.json` |
| `python ml/smoke_spoken_hindi.py` | Offline spoken-Hindi chain smoke test (gTTS → Vosk Hindi STT → served pipeline); de-risks the future Hindi-recogniser swap. Needs `pip install vosk gtts`, ffmpeg, and the vosk-model-small-hi-0.22 download (see docstring) |
| `python ml/tune_from_feedback.py` | Converts parent-feedback verdicts into conservative threshold recommendations (`threshold_tuning.json`) + labelled CSV export |
| `python ml/analyze_reflections.py` | Correlates daily risk vs next-day mood/sleep/energy self-reports (Spearman) |
| `python ml/ablation_studies.py` | One-component-at-a-time ablations for all three channels (bootstrap 95% CIs) → `docs/ablation_results.json`; `--only chat\|voice\|behaviour` re-runs a section |
| `python ml/hparam_behaviour.py [--jobs 16]` | **Research script** (hyperparameter study; never writes `backend/models`): leakage-free CV search over 120 RandomForest configs on the training data only, test split touched once (deployed vs CV-best, paired bootstrap) → `docs/hparam_behaviour.json`. CV-best (unlimited depth, min leaf 1) gains +0.0113 [+0.0063, +0.0165] test accuracy **on simulated labels** — reported, not adopted: the deployed depth-6 / min-leaf-20 is deliberate regularisation, and adopting the larger model would need re-validation and a fairness re-audit |
| `python ml/hparam_chat.py` (`--in-domain-only` re-runs only the CONDA-only selection variant) | **Research script**: 14 configs selected on a slice of the training data, CONDA_valid scored once → `docs/hparam_chat.json`. The selection pick (C=8) is *worse* on CONDA_valid than the deployed C=1, −0.0100 [−0.0167, −0.0035] PR-AUC, so C=1 stands; data and representation matter more than C |
| `python ml/hparam_voice.py [--jobs N]` | **Research script** (never touches `backend/models`): first reproduces the ablation's 0.5622, then GroupKFold(5) over the training speakers for 54 configs, test touched once → `docs/hparam_voice.json`. CV-best vs deployed +0.0021 [−0.0117, +0.0154]: no detectable gain |
| `python ml/make_figures.py` | Regenerates the paper's figures (PR curve, confusion matrices) into `docs/figures/` |
| `python ml/analyze_igds.py` | IGDS9-SF open dataset (n=11,191): severity base rate + toxicity-involvement vs IGD severity (chat-channel premise validation) |
| `python ml/eval_behavior_survey.py data/survey/responses.csv` | **The external construct-validity endpoint.** Our own IGDS9-SF survey (134 raw / 104 usable) → severity totals, local prevalence with Beta CI, hours-vs-severity baseline, behaviour-model score ↔ IGDS9-SF Spearman ρ with bootstrap CI, and a data-driven RISK_T1/T2 suggestion → `docs/survey_validation.json`. Caseness metrics stay withheld below 10 disordered-range respondents *by design*. `--selftest` runs it on a synthetic 150-row export |
| `python ml/eval_survey_extras.py data/survey/responses.csv` | Everything paper §6.6 reports beyond the headline: incremental validity over the screen-time baseline (paired bootstrap on Δρ + partial ρ), per-feature and volume-vs-pattern composites, chat-channel premise, genre Kruskal-Wallis + resampled power curve (the p = 0.598 null behind score v2's genre removal), straight-line robustness, derived-proxy honesty check → `docs/survey_extras.json` |
| `python ml/eval_asr_fairness.py --transcribe` then `--report` | ASR accent-fairness audit on Svarah (AI4Bharat, 6,656 clips / 117 speakers, CC BY 4.0; HF-login-gated download — recipe in the script docstring): WER **and** benign-speech toxicity-alert FPR through the exact served STT→scorer chain, stratified by language family / primary language / gender → `docs/asr_fairness.json`. Transcription is resumable (`SHARD`/`N_SHARDS` split the clips across workers) |
| `python ml/analyze_fusion_sensitivity.py` | Stress-tests the fusion priors on stored pilot predictions (weight simplex sweep, genre-effect sweep, threshold sweep) after proving exact replication of served scores, each row with the formula that served it (the genre factor only for `score_version` NULL = v1 rows; a v2 row has none to scale); reports the v1/v2 row counts. The genre sweep's ×0.0 point is exactly the v2 score (34.4% of 131 pilot session bands changed). Writes `docs/fusion_sensitivity.json` |
| `python ml/calibrate_thresholds_prevalence.py` | Prevalence-anchored RISK_T2 calibration (IGDS9-SF disordered-range rate), population-gated below 10 children |
| `python ml/analyze_voice_shadow.py` | Offline evaluation of the voice domain-shift mitigations (abstain-margin sweep, BBSE prior correction) on shadow-logged probability vectors from live pilot audio |
| `python ml/monitor_drift.py` | Score-distribution drift monitor (PSI + KS, band shares, modality-presence rates) — recent window vs reference; the pilot-phase health check. Published demo children (ids 1, 3) are excluded by default (`DRIFT_EXCLUDE_USERS`) because every reseed rewrites them; near-constant references use tolerance-band PSI bins so mass arriving from zero can't report as "stable" (regression-tested — the 2026-08-24 red run's chat row was exactly this false negative). Fused scores are compared only within one score version (the recent window's newest), so the v1 → v2 formula change cannot be reported as drift; channel scores are unaffected (`test_drift_compares_fused_scores_within_one_score_version`) |

---

## 2. Live deployment health

- `https://gaming-addiction-api.onrender.com/api/health` → `"models_loaded": true`.
- After a deploy, confirm the Render dashboard's latest deploy is your commit.
- Watch for Render **memory-limit emails**: heavy voice load is capped now
  (serialised audio analysis with bounded queueing + 4 gunicorn threads + worker
  recycling at ~500 requests), so one of those emails appearing again is a regression signal.

---

## 3. On-device manual checklist

Use a real phone (emulators lack UsageStats/mic/accessibility realism). Install the
signed release APKs from `android/*/app/build/outputs/apk/release/app-release.apk`.

### Child app

- [ ] **Install + first launch** — onboarding shows, no crash. *(A launch crash on
      Android 12+ — IME settings SecurityException — was found on-device and fixed;
      any relapse here is critical.)*
- [ ] **Register** a child (leave family code blank) → family-code dialog appears;
      note the code.
- [ ] **Consent dialog** → I Agree → enter the Family PIN → server confirms the
      current consent version → permission chain walks through Usage access,
      Notification access, Accessibility, optional Device Admin, battery exemption,
      Wellbeing Keyboard (enable + select). Each "Skip" advances, nothing loops.
      Device Admin + battery come BEFORE the keyboard steps on purpose — they used
      to sit after, so skipping the keyboard hid the anti-uninstall offer entirely.
- [ ] **Home** shows "Hi, <name>", today-vs-goal progress, streak line, mindful
      break, "try instead" shuffle.
- [ ] **Settings (via parent-PIN gate)** → the **family code card** shows the code;
      tapping it copies to clipboard. (Accounts created before v1.1: log out and
      back in once so the app learns the code from the server.)
- [ ] **Parent-PIN gate**: menu → Logout → wrong PIN is rejected with a toast;
      correct PIN logs out AND raises a logout alert in the Parent app; the Parent
      dashboard stops showing "Monitoring active". Logging back in raises a
      "signed in — monitoring active again" alert and the strip turns green.
- [ ] **After logout, nothing captures**: open a game while logged out → no
      monitoring notification, no new session in the Parent app, typing captures
      nothing (the keyboard still types normally — it just records nothing).
- [ ] **Mira**: send "i cant stop playing" → typing indicator ("…") → craving-
      specific reply; Send button disabled while waiting (no double-send).
- [ ] **Daily check-in**: tap a face, sliders, submit → celebration dialog +
      check-in streak increments (once per day).
- [ ] **Auto session start**: open a real game (e.g. Roblox) → within ~10 s the
      monitoring notification appears; Parent app/status shows playing.
- [ ] **Typed chat capture**: with the Wellbeing Keyboard active, type a sentence
      into the game's chat → it appears in Parent → Chat Analysis (⌨️ tag).
- [ ] **Devanagari typing (v2.4.0-beta)**: tap the हिं key → Devanagari layout;
      type a Hindi word (consonants page + अआ vowels/matras page), matras render
      combined (कुत्ते not क ु त ् त े); ABC returns to QWERTY; captured Hindi
      text reaches Chat Analysis and is scored (dual-script model).
- [ ] **Hindi + English voice (v2.4.0-beta, parent-gated Settings toggle,
      default OFF)**: enable → next session speaks one Hindi and one English
      sentence near the phone → each yields ONE 🎙️ line in the correct language
      (never two lines for one utterance); watch CPU/battery — two Vosk models
      are resident. Toggle OFF → behaviour identical to v2.3.11.

### Device-metrics drill (quantified — run once per beta validation, ~20 min)

Server-side latency/memory are measured (concurrency smoke; OOM-hardening), but
**app CPU/RAM and data usage were not quantified on-device before this drill** —
the 23-day pilot is viability evidence only. (Battery attribution was not measurable
in the 2026-08-18 USB run; a direct reading followed on 2026-12-07, below.) This drill
closes that, with plain `adb` (USB debugging on; `adb devices` shows the phone):

```bash
# 0. Baseline reset (phone unplugged after this, screen use minimal)
adb shell dumpsys batterystats --reset
adb shell dumpsys netstats --reset   # ignore error if unsupported

# 1. Play a monitored game 15 min with voice toggle OFF, then:
adb shell dumpsys batterystats --charged com.pes.gamingdetector | head -60   # % drain attribution
adb shell dumpsys meminfo com.pes.gamingdetector | head -25                  # PSS RAM
adb shell top -n 1 -b | grep gamingdetector                                  # CPU snapshot

# 2. Reset again, repeat the same 15 min with the Hindi voice toggle ON.
#    The DELTA between runs is the dual-STT cost — the number the beta is gated on.

# 3. Data usage for the session (both runs):
adb shell dumpsys netstats detail | grep -A4 gamingdetector | head -20

# 4. Cold start (both apps):
adb shell am start -W com.pes.gamingdetector/.MainActivity | grep TotalTime
adb shell am start -W com.pes.parentmonitor/.SplashActivity | grep TotalTime
```

Results — **measured 2026-08-18** on a Samsung Galaxy M52 5G (Android 13, 4 GB-class
device), ChildApp 2.4.0-beta3 signed release build, two back-to-back 15-minute Roblox
sessions with the recorder active, per-minute sampling (`dumpsys meminfo` by PID,
`top`, `dumpsys cpuinfo` averaged, `dumpsys thermalservice`, `dumpsys netstats`).
Phone was on USB for adb, so `batterystats` power attribution reads 0 while charging;
the charging-safe proxy Android's own model derives drain from — averaged per-app CPU
time — is reported instead.

| Metric | Toggle OFF (English STT) | Toggle ON (dual Hindi+English) |
|---|---|---|
| Battery attribution, 15-min session | not measurable on USB (see CPU proxy) | not measurable on USB (see CPU proxy) |
| **CPU, averaged over the run** (`cpuinfo`) | **14.4 %** of one core | **51–72 %** of one core (**~4–5×**) |
| CPU, per-minute `top` samples | mean 14 %, bursts to 63 % | mean 41 %, bursts to 100 %+ |
| **ChildApp PSS RAM** (both processes) | **mean 288 MB, peak 301 MB** | **mean 399 MB, peak 419 MB** |
| Data sent per 15-min session | 7.16 MB up / 0.19 MB down (WAV segments) | same upload path; decoding is on-device |
| Battery temperature drift | 37.5 → 39.2 °C | 39.0 → 40.6 °C |
| OS thermal throttling (`thermalservice`) | none — Status 0 | none — Status 0 |
| ChildApp cold start (`am start -W`) | 569 ms true-cold / ~230 ms warm | (same binary) |
| *For scale: Roblox itself* | *215 % CPU* | *229 % CPU* |

Acceptance gate for the dual-STT toggle: toggle-ON battery attribution < 2×
toggle-OFF, RAM under ~400 MB on a 4 GB device, and no thermal throttling
notification during the session.

> **Gate outcome (2026-08-18): toggle OFF passes on every criterion; toggle ON
> FAILS two of three.** RAM peaks at 419 MB and sits on/over the 400 MB line for 8 of
> 15 minutes; the CPU cost is ~4–5× the single-model path (both recognisers decode
> every segment, plus the mixed-window comparison), well beyond the 2× bar. Thermal
> passes. This is the measured basis for keeping dual-STT **default OFF** and for the
> toggle's "uses more battery" wording; the release notes, `docs/DEFENSE_NOTES.md`
> (battery answer) and paper §9 quote these numbers.
>
> **Second finding the drill surfaced:** in *both* runs ChildApp PSS follows a
> sawtooth (272→301→277 MB; 374→419→387 MB). Category breakdown shows it is entirely
> **native heap** in the voice process (Dalvik flat at ~9 MB): Vosk's streaming
> recogniser holds an open utterance's decoding lattice until an endpoint, so memory
> grows through quiet stretches and is released when a pause closes the utterance —
> bounded, not leaked, but unbounded *between* pauses — **or so we hypothesised.**
> We tried the obvious fix (`Recognizer.reset()` at each 10 s segment boundary, API present
> in vosk-android 0.3.47) as a beta4 build and **re-measured: it did NOT flatten the curve**
> (post-warm-up slope +4.3 MB/min vs +2.1 baseline, same 29 MB swing). So the lattice
> hypothesis is at least incomplete — candidates are the WAV-upload buffers awaiting a
> slow server, or Vosk internals `reset()` does not touch. beta4 was **not shipped**; the
> reset patch stays on `main` as a harmless, *unverified* mitigation, and the growth is
> recorded as an open finding. Practical bound: sessions end and the process is torn down,
> so it never accumulates across sessions; within one long session it stays under the
> 400 MB gate in single-STT mode.

**2026-12-07 battery reading (child's phone unplugged, power saving on).** Read from Android's own
battery screens; the screenshots are kept with the report sources (report §8.8,
Figures 8.8–8.9). Child's phone unplugged and in Power saving mode, 7:27 pm → 8:28 pm:
battery 50 % → 36 %, the day's battery use 21 % → 33 %. By 8:28 pm Android attributed
Roblox 5.2 % (39 min on screen), Block Blast! 1.5 % (8 min), Sudoku 0.8 % (6 min) and the
ChildApp (listed as "Gaming Detector") 0.8 %, up from 0.2 % at 7:27 pm — the same share as
Sudoku and less than a sixth of Roblox's. Parent phone, 8:44 pm the same day: the ParentApp
(listed as "Guardian") 0.7 % with 9 min on screen. One evening, one phone of each kind, so
order of magnitude only; it complements the 2026-08-18 CPU proxy above, it does not
replace it.

- [ ] **Voice capture**: speak near the phone during the session → voice events +
      🎙️ STT lines appear (verified working on real hardware already).
- [ ] **Auto session end**: leave the game (Home / screen off) → ~25 s later the
      session ends with a risk notification; backend shows duration + risk.

### Parent app

- [ ] **Login** with family code + family PIN → child appears (multi-child families
      get the child picker).
- [ ] **Dashboard**: risk band + score with the day label ("Today · N sessions"),
      **live status strip** ("🟢 Monitoring active", "🎮 Playing X now · N min"
      during a live session), weekly hours, late-night count, trend chart, "Why
      this risk level" SHAP factors, signals-analysed ticks.
- [ ] **No notification loop**: with the dashboard open near a band boundary, the
      "Risk Level Changed" notification must NOT repeat every minute. *(This exact
      loop was found on-device — dashboard and poller used different risk
      definitions. The band-comparison notification was ultimately removed entirely:
      notifications now come only from durable alert rows, deduplicated by alert id.)*
- [ ] **Alerts**: friendly ages ("2h ago"); rate one Accurate/False alarm → buttons
      become a "thanks" line; the **agreement banner** appears at the top.
- [ ] **Send a nudge** (preset or custom) → notification pops on the child phone
      within ~12 s, exactly once.
- [ ] **Set a daily limit** → child Home switches to "of your X h daily limit";
      child gets a limit nudge.
- [ ] **Emotion Insights / Chat Analysis / Weekly Report / PDF** all load with the
      captured data; PDF opens/shares.
- [ ] **Switch child** (multi-child) → dashboard re-targets AND subsequent alert
      notifications are about the new child.
- [ ] **Tamper drill**: force-stop the Child app → strip stops claiming "playing"
      within ~10 min, the orphaned session auto-closes by ~12 min, and the offline
      alert lands at ~15 min (plus an instant FCM push). Suppressed during
      child-local night hours, 22:00–07:00, by design.

### Cleanup after testing

Parent app → Settings → **Remove child from family** (deletes the test account and
all its data; the child PIN stops working).

---

## What device testing already caught (fixed — watch for regressions)

1. **Launch crash on Android 12+** — reading `ENABLED_INPUT_METHODS` throws for
   target SDK > 33; now uses `InputMethodManager` (fix `85a4a51`).
2. **512 MB OOM under live voice load** — concurrent librosa analyses; now
   semaphore-capped + retuned gunicorn (fix `9baa9d8`).
3. **Repeating "Risk Level Changed" notification** — dashboard/poller fought over
   `lastRiskLevel` with different risk definitions (fix `6c7fcb8`).

4. **Round 2 (user field-testing)**: session stuck "running" after a swipe-away
   (heartbeat-aware close + one-open invariant), Device Admin never offered when the
   keyboard was skipped (chain reordered), uninstall alert dying with the process
   (synchronous send + FCM push), slow refresh/alerts (tighter polls + push).

These are exactly the class of issue only real-device testing finds — rerun
this checklist after any significant change.
