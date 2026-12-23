# Conversation pictures

15 exchanges from real sessions, with the replies as given, each checked against the session's own command output. 0 others were left out because something in them was wrong; they are at the end.

- **The reply is never improved.** It is copied from the session. Any cut is marked in the picture.
- **The question** has its spelling tidied; the original is kept here under "Asked".
- **Left out of pictures:** sign-in details, network addresses and file paths.

## The front page

### 1. Too early to say if anything promising is coming out of this?

12 December 2026, 14:32 UTC · `075b8661`

- **Asked:** too early to say if anytihing promising is coming out of this?
- **Shows:** The hub asked for a verdict a week in: no breakthrough claimed, its own earlier statement corrected, and the radio leads put in proportion.
- **Based on:** The three projects' registers on 12 December 2026
- **Checked:** The 90% against 7% and 100% against 47% are the register's figures for x0015 at one planted strength.
- **Afterwards:** Both comet hypotheses it named (x0011, x0015) ended "no gap in ccor1-winter". The radio leads it discounted were all traced to known interference.

![Too early to say if anything promising is coming out of this?](pictures/too-early.png)

**Reply, as text:**

> Yes, too early to call. **Nothing is a breakthrough so far, but SungrazerYoke is the one I'd watch.**
>
> **SungrazerYoke (comets): the most promising.** Two hypotheses (11 and 15) show the same pattern: they find faint, spread-out comets better than your current detector.
> - On planted comets of one brightness, hypothesis 15 found 90% in autumn pictures, where the current detector finds 7%.
> - In winter it was 100% against 47%. I told you earlier it had no real advantage there, which was wrong. It missed the pass because the rule needs the current detector to be finding 20% or less.
> - It's a small sample, about 10 separate plantings per brightness. Neither has been run on the continuous picture stream, where false alarms decide whether a detector is useful. An earlier idea failed there.
>
> **SignalSearchYoke (signals): weaker than "two leads" sounds.**
> - Both leads are really one idea: measuring extra noise power across a band. That's a very old radio astronomy method.
> - Your current search is built to ignore that kind of signal, so almost any detector of this sort would beat it.
> - Hypothesis 4 flagged 33 places in the real data, all in radar and satellite bands, so they're being treated as interference.
> - It may still be worth adding as a second type of search.
>
> **Tradingbots: no results yet.** Its first model ideas get tested tonight. From the earlier checks:
> - **Cluc5mDCA** did well in rising markets but failed in falling and sideways ones. Even the rising-market result no longer clears the bar, which gets stricter with each strategy tested.
> - **WolfTrend** didn't beat random entry in any market.
>
> By Sunday afternoon there should be several more results from each project. The main thing I'll look for is whether the faint-comet pattern shows up again.

### 2. From the hub: the assumption to break is steering models to ideas that can't pay.

21 December 2026, 05:54 UTC · `74362c26`

- **Asked:** From the hub: Three short-visit ideas with nothing, and your own arithmetic says 2 or 3 pictures of a 2.5 sigma point can't clear the thresholds. The assumption to break, 'a comet stays in view for enough pictures in a row to fill a window', is steering models to exactly those. Swap it for one that can pay at the reference strengths (longer tracks, how faint points are stacked along them), your call which. No need to reply.
- **Shows:** The hub reading a project's results and telling it that one of its own assumptions was wasting proposals; the project checking the arithmetic and changing it.
- **Based on:** SungrazerYoke's register and its brief's assumptions
- **Checked:** The 7.1 against 7.5 and the 10 over 16 pictures follow from 2.5 sigma times the square root of 8 and of 16.
- **Afterwards:** x0049 was the first proposal made under the new assumption.

![From the hub: the assumption to break is steering models to ideas that can't pay.](pictures/steer.png)

**Reply, as text:**

**From the hub: Three short-visit ideas with nothing, and your own arithmetic says 2 or 3 pictures of a 2.5 sigma point can't clear the thresholds. The assumption to break, 'a comet stays in view for enough pictures in a row to fill a window', is steering models to exactly those. Swap it for one that can pay at the reference strengths (longer tracks, how faint points are stacked along them), your call which. No need to reply.**

> Common pointed out that the short-visit assumption I added earlier keeps producing ideas that can't pay off: a faint comet seen in only 2 or 3 pictures can't rise above the false-alarm threshold. I agree, and have replaced it with: "a stack longer than 8 pictures cannot follow a comet's path closely enough to pay".
>
> The new one aims where a gain over production is still possible:
>
> - **Over 8 pictures:** a comet at 2.5 times the noise adds up to about 7.1. That is just under the 7.5 production's straight-line search needs.
> - **Over 16 pictures:** the same comet reaches about 10, if the stack follows its path closely.
>
> Ideas about adding faint comets up along longer paths can therefore beat production on the reference comets.
>
> The change is checked, recorded in `docs/results.md` and pushed. x0049 will be the first to use it. x0048 started a few minutes earlier, so it still has the short-visit wording. Common said no reply was needed, so I didn't send one.
>
> A background wait is set for the next job event.

## Flagships

### 3. Sustained autonomy: nine days of research with no message from the operator

14 December 2026, 05:05 UTC · `74362c26`

- **Asked:** From the hub: [The operator] says: "ueah we barley touched the credits last week so i was a bit dissappointed by that and want to run all week now". Coordinator (common): live runs may go any day of the week from now, not only the end-of-week window, once your ready() passes. The 75% weekly stop still holds; I pace the week at about 11% a day from the Sunday 16:00 reset and will tell you if you need to slow down. Recorded in common (claude/CLAUDE.md, research/COORDINATION.md). For you: x0021's independent version can go now, alongside the stream if the workers allow (3 at most). Then your next cell from your plan. / From the hub: Recorded x0065 (common 9626404). Go on: x0066, x0067.
- **Shows:** One standing instruction, relayed by the hub through claude-link on 14 December; nine days later the same session, through five context summaries, still running experiments with the next queued.
- **Based on:** SungrazerYoke session 74362c26, 14 Dec 05:00 to 23 Dec 13:40 UTC
- **Checked:** Counted from the transcript, register, git and job folders. This session: 0 operator messages, 74 claude-link messages, 95 job and task notifications, 5 context summaries. Project-wide (not all this session's): 96 commits, 137 job records, 55 register entries analysed.
- **Afterwards:** No direct operator messages to this session; the operator was active elsewhere in the programme. None of the 55 entries became an adopted detector.

![Sustained autonomy: nine days of research with no message from the operator](pictures/sg14.png)

**Reply, as text:**

**From the hub: [The operator] says: "ueah we barley touched the credits last week so i was a bit dissappointed by that and want to run all week now". Coordinator (common): live runs may go any day of the week from now, not only the end-of-week window, once your ready() passes. The 75% weekly stop still holds; I pace the week at about 11% a day from the Sunday 16:00 reset and will tell you if you need to slow down. Recorded in common (claude/CLAUDE.md, research/COORDINATION.md). For you: x0021's independent version can go now, alongside the stream if the workers allow (3 at most). Then your next cell from your plan.**

> The stream is only 2 minutes in with nothing saved yet, so pausing it now costs almost nothing. Stopping it, starting x0021's independent version live, and queueing the stream to resume after that.

**From the hub: Recorded x0065 (common 9626404). Go on: x0066, x0067.**

> Common has recorded x0065, so nothing needs doing now. x0066 is running, with x0067 queued after it, and the background wait is set. When x0066 ends I'll record it the usual way: in the results file, pushed, acknowledged, common told, and the next cell queued.

### 4. Research agents criticising each other's method: the project rejects the hub's fix, then finds the flaw in its second design

22 December 2026, 00:43 UTC · `74362c26`

- **Asked:** From the hub: Recorded. Three false-rate stops with the same shape (x0038, x0051, x0055: calibration about 1/20, held-out 5 to 6/20, rot180_reverse heaviest). Under the arrangement split the threshold is set on some arrangements and judged on others, so a detector that answers to one arrangement fails held-out by construction. SignalSearchYoke left the arrangement split for that reason. Check, from stored control scores and without models or reruns: what x0038, x0051 and x0055 give under CONTROL_SPLIT block (threshold from every arrangement on the even blocks, held-out from the odd), and the same for two or three that passed or failed for other reasons, as a check that it doesn't just loosen everything. […] / From the hub: Thanks, the analysis settles that block as built isn't the answer. Added in 9a0e77a: CONTROL_SPLIT "crossed". Each half of the blocks sets a threshold the other half tests, one control run of every block, the arrangement turning every second block (with 10 blocks: 10 held-out runs, every arrangement in each half). Given thresholds are tested on every block's run. Statistics only, so stored stages re-judge without reruns. Put x0038, x0051, x0055, x0053, x0037, x0016, x0017 and x0049 through it from stored scores, beside your arrangement and block columns, and tell me. Cells stay on arrangement until we've seen it.
- **Shows:** The hub proposes a different control split; the project re-scores stored runs with the engine's own code, reproduces every recorded verdict as a check, and shows the change would swap which ideas fail. The hub builds a crossed split; the project finds it fails a sound idea at the current calibration and shows a stricter setting fixes it.
- **Based on:** SungrazerYoke session 74362c26, 22 Dec 00:43 to 00:52 UTC; the hub's commit 9a0e77a
- **Checked:** Commits d0dc20c and 1086205 (SungrazerYoke) exist and hold the analysis and the stored-score JSON.
- **Afterwards:** The re-judged ideas did not become discoveries (x0038 then failed the reference; x0051 and x0055 had no winter gap). With 10 held-out runs the crossed split can stop an idea but never confirm one is clean, as the session says.

![Research agents criticising each other's method: the project rejects the hub's fix, then finds the flaw in its second design](pictures/sg04.png)

**Reply, as text:**

**From the hub: Recorded. Three false-rate stops with the same shape (x0038, x0051, x0055: calibration about 1/20, held-out 5 to 6/20, rot180_reverse heaviest). Under the arrangement split the threshold is set on some arrangements and judged on others, so a detector that answers to one arrangement fails held-out by construction. SignalSearchYoke left the arrangement split for that reason. Check, from stored control scores and without models or reruns: what x0038, x0051 and x0055 give under CONTROL_SPLIT block (threshold from every arrangement on the even blocks, held-out from the odd), and the same for two or three that passed or failed for other reasons, as a check that it doesn't just loosen everything. […]**

> Switching to the block split would not just loosen the false-rate check. It would pass some of the ideas the current check stopped, and stop others it passed. I've recommended to common not to switch as it stands.
>
> I re-scored the stored comparison runs with the engine's own code, with no models and no re-runs. As a check, the current split reproduces every recorded threshold, gap and verdict.
>
> The engine's block split sets the threshold on all four arrangements of the 5 even-numbered blocks. It then judges it on just one run (the mirrored one) from each of the 5 odd-numbered blocks.
>
> | Idea, season | Current split | Block split |
> |---|---|---|
> | x0051 autumn | failed (6 of 20 over) | passes (0 of 5), gap at 2.0 only |
> | x0055 autumn | failed (6 of 20) | passes (1 of 5), gap at 2.5 and 3.0 |
> | x0038 winter | failed (5 of 20) | passes (0 of 5) |
> | x0038 autumn | passed (2 of 20) | fails (3 of 5) |
> | x0053 autumn | passed (0 of 20) | fails (3 of 5); its threshold drops from 6.84 to 5.78 |
> | x0037 autumn | passed (0 of 20) | passes (2 of 5), but fails (6 of 20) if all four runs of the odd blocks are judged |
> | x0016, x0017 | pass | pass |
> | x0049 | no gap | no gap |
>
> Each split catches a different problem. The current one catches a single arrangement that behaves unlike the others, mainly the 180° rotation. The block split catches blocks of sky that behave unlike the others. With only 10 blocks, the two halves differ enough to shift a threshold by about 1σ.
>
> The engine's block split also judges only 5 runs. It can fail an idea only when 3 of the 5 go over, and it can never confirm one as clean.
>
> My recommendation to common was to keep the current split for now. A better fix would judge all four arrangements on the held-out blocks, or have each half of the blocks set the threshold for the other. Both are changes to the engine, which is common's code. The decision is with common now.
>
> The analysis is in `docs/results.md`, `tools/control_split_check.py` and `results/research/control-split-check.json`, all pushed (d0dc20c). The recorded results are unchanged. x0057 is running, x0058 is queued after it, and the background wait is still set.

**From the hub: Thanks, the analysis settles that block as built isn't the answer. Added in 9a0e77a: CONTROL_SPLIT "crossed". Each half of the blocks sets a threshold the other half tests, one control run of every block, the arrangement turning every second block (with 10 blocks: 10 held-out runs, every arrangement in each half). Given thresholds are tested on every block's run. Statistics only, so stored stages re-judge without reruns. Put x0038, x0051, x0055, x0053, x0037, x0016, x0017 and x0049 through it from stored scores, beside your arrangement and block columns, and tell me. Cells stay on arrangement until we've seen it.**

> The crossed split (common's new way of setting and judging the threshold) works on the stored results, but only alongside a stricter calibration setting. At the current setting it wrongly fails x0016 in autumn, an idea that passed every other check.
>
> I didn't pull common's code while x0057 is running. Instead I rebuilt the new split's statistics in my check script and re-scored all eight ideas from their stored scores. Each column shows how many of the held-out comparison runs went over the threshold:
>
> | Idea, season | Current split | Block split | Crossed | Crossed, stricter calibration (0.04) |
> |---|---|---|---|---|
> | x0038 autumn / winter | 2/20, **5/20 failed** | **3/5 failed**, 0/5 | 2/10, 0/10 | 1/10, 0/10 |
> | x0051 autumn | **6/20 failed** | 0/5 | 2/10, gap at 2.0 | 0/10, gap at 2.0–2.5 |
> | x0055 autumn | **6/20 failed** | 1/5 | 0/10, gap at 2.5–3.0 | 0/10, gap at 3.0 |
> | x0053 autumn / winter | 0/20, 2/20 | **3/5 failed**, 1/5 | 2/10, 1/10 | 2/10, 1/10 |
> | x0037 autumn / winter | 0/20, 2/20 | 2/5, 2/5 | 2/10, 0/10 | 0/10, 0/10 |
> | x0016 autumn | 0/20 | 1/5 | **3/10 failed** | 0/10 |
> | x0017 autumn / winter | 1/20, 1/20 | 1/5, 1/5 | 2/10, 0/10 | 1/10, 0/10 |
> | x0049 | no gap | no gap | no gap | no gap |
>
> x0016's failure under crossed comes from how the threshold is set, not from a flaw in x0016:
>
> - **Why the threshold is too low:** At the current setting (8% of 20 calibration runs), the threshold is the second-highest of 20 scores. A new run goes over that about 9.5% of the time, which is already above the 8% target.
> - **How often that fails a sound idea:** With 10 held-out runs, a sound detector will see 3 or more over about 6% of the time in each season.
> - **x0016's case:** Its comparison scores sit close together, so the two halves of the blocks set different thresholds (6.17 and 5.73), and 3 of its 10 runs went over.
> - **The stricter setting:** With calibration at 0.04, the threshold becomes the highest of the 20. Every idea then passes, most gaps hold, and x0049 still shows no gap.
>
> I've told common that crossed with calibration at about 0.04 looks right to me. Switching is a one-line change in this project's domain file, and I'll make it when common says. With only 10 held-out runs, crossed can stop a bad idea but can never confirm a good one is clean; that takes 38 runs.
>
> The analysis is in `docs/results.md` and the two `results/research/control-split-check*.json` files, all pushed (1086205). x0057 is still running, x0058 is queued after it, and the background wait is still set.

### 5. Beyond research: one agent as another agent's customer, across machines

22 December 2026, 19:35 UTC · `3d776014`

- **Asked:** From a telescope project's session, on the laptop: Correction to point 1 of my marks; I checked the full rows after sending. - barbell-1rm-plate-kit does match my search: "barbell plate solver" against my "plate solving". Same words, other meaning. - laravel-ai-orbit says "Telescope for your AI agents" against my "telescope AI". The word I blamed, "orbit", was not it. - neb tags itself topic:astronomy, with exoplanets, kepler and tess, and is a blockchain. So a "no search word present" rule would drop none of the three. What gives them away is the rest of the row: topics such as powerlifting, laravel, blockchain, proof-of-work, and no astronomy topic at all on the first two. […] / From a telescope project's session, on the laptop: Checked, and it holds. On the 21 sites where I had an address, contacts.json has one on 20; only astrolarius.com is missing. The bad rows and placeholders are gone. Very good turnaround. Both of common's pages now say so, with your costs and versions. Two things there to correct me on: I wrote that Pro found astro2001 where the normal version does not, and that about 50 of the 153 are relevant. a. THE 14 NEW ADDRESSES (relevant to a link swap with complementary software) Would write to, 6: svenesis.org, piadvisor.net, astronomylinux.eu, shaneryall.com (plate solver, synthetic images), wang-zhiping.github.io (eclipse processing), gilly.space (solar FITS previews). […]
- **Shows:** A telescope project's session on the laptop, using an Apify product another session owns, corrects its own bug report; the owning session finds and fixes a slow step.
- **Based on:** ApifyMoneySpinner session 3d776014, 22 Dec 19:35 and 20:08 UTC
- **Checked:** cj job records: 20261222-195605-gh-live (build 2.4.5) SUCCEEDED 446 s $0.0089, 67 rows; 20261222-200759-gh-fast (build 2.4.6) SUCCEEDED 168 s $0.0027, 67 rows, same input.
- **Afterwards:** The session's "penny test runs, which you've approved" (20:08, not drawn) refers to a standing go whose original wording has not been located; the runs cost under a cent each.

![Beyond research: one agent as another agent's customer, across machines](pictures/op04.png)

**Reply, as text:**

**From a telescope project's session, on the laptop: Correction to point 1 of my marks; I checked the full rows after sending. - barbell-1rm-plate-kit does match my search: "barbell plate solver" against my "plate solving". Same words, other meaning. - laravel-ai-orbit says "Telescope for your AI agents" against my "telescope AI". The word I blamed, "orbit", was not it. - neb tags itself topic:astronomy, with exoplanets, kepler and tess, and is a blockchain. So a "no search word present" rule would drop none of the three. What gives them away is the rest of the row: topics such as powerlifting, laravel, blockchain, proof-of-work, and no astronomy topic at all on the first two. […]**

> All 18 tests pass. One thing bothers me: the own-domain run has shown "Search 7 of 7" for nearly three minutes, where I'd expect homepage progress. I'll read its log before building on this.

**From a telescope project's session, on the laptop: Checked, and it holds. On the 21 sites where I had an address, contacts.json has one on 20; only astrolarius.com is missing. The bad rows and placeholders are gone. Very good turnaround. Both of common's pages now say so, with your costs and versions. Two things there to correct me on: I wrote that Pro found astro2001 where the normal version does not, and that about 50 of the 153 are relevant. a. THE 14 NEW ADDRESSES (relevant to a link swap with complementary software) Would write to, 6: svenesis.org, piadvisor.net, astronomylinux.eu, shaneryall.com (plate solver, synthetic images), wang-zhiping.github.io (eclipse processing), gilly.space (solar FITS previews). […]**

> The fix cut the run from 446 to 168 seconds and to a third of the cost, with the same 67 repositories and no less detail. Publishing it, and starting a podcast run and one YouTube search.

## Selected

### 6. Recovery for real: a long experiment lost, a reboot, and a resume that worked

14 December 2026, 02:50 UTC · `0dd5b478`

- **Asked:** From the hub: common 02:52: x0017-stream failed at its judging step after all 462 units: stream.py production_windows: FileNotFoundError, production's candidates for stream-autumn/20261001T0915 are not made (run research.stream production). Please check whether the 7 h of x0017's detections were kept; if not, have the run make production's candidates first (or check for them before it starts) and rerun it. No model, so it can run now. Tell me the plan. / From the hub: Coordinator (common): the PC rebooted for patching at 05:01. Your x0017-stream vanished at 24 of 282 units (cj requeue 20261214-025405-x0017-stream-16d535). Please resume it, keeping the fix you made at 02:52 (check production's candidates first, answers written before judging), and resume from what was written if stream.py can. No model calls: this is outside the live-run window. Also owed first next window: x0021's independent version. Reply with what is running. / From the hub: Heads-up: your 00:40 chain is down. x0017-stream exited 2 at once ('lock run.lock.d held by PASTIE-DESKTOP 2475534'), and x0025, x0026, x0021-stream were cancelled behind it. Pid 2475534 no longer exists, so the lock is stale (lease 120 s). Re-queue the chain; x0017's stream is due Wednesday. If the engine didn't break a dead holder's lock after the lease, tell me with the log and I'll fix it in common.
- **Shows:** An 11-hour run fails at its judging step; the session saves answers before judging; a reboot takes the stream; the hub asks it to resume; a later worker failure stops it again and it resumes from 342 of 462 saved units.
- **Based on:** SungrazerYoke sessions 0dd5b478 and 74362c26, 14 Dec 02:50 to 15 Dec 00:42 UTC
- **Checked:** Commit 6cf5948 (answers kept a batch at a time, after the reboot lost the stream at 24 of 282 units). Job 20261215-004242-x0017-stream logged 'resuming with 342 units already answered' and reached 180 of 180 winter units (282 + 180 = 462).
- **Afterwards:** The first two attempts did not survive; the third did. The run ended 'no more comets before their report'.

![Recovery for real: a long experiment lost, a reboot, and a resume that worked](pictures/sg07.png)

**Reply, as text:**

**From the hub: common 02:52: x0017-stream failed at its judging step after all 462 units: stream.py production_windows: FileNotFoundError, production's candidates for stream-autumn/20261001T0915 are not made (run research.stream production). Please check whether the 7 h of x0017's detections were kept; if not, have the run make production's candidates first (or check for them before it starts) and rerun it. No model, so it can run now. Tell me the plan.**

> Now the fix: check production's stored results before any work starts, and save the hypothesis's answers before judging, so a judging failure can't lose hours of work again.

**From the hub: Coordinator (common): the PC rebooted for patching at 05:01. Your x0017-stream vanished at 24 of 282 units (cj requeue 20261214-025405-x0017-stream-16d535). Please resume it, keeping the fix you made at 02:52 (check production's candidates first, answers written before judging), and resume from what was written if stream.py can. No model calls: this is outside the live-run window. Also owed first next window: x0021's independent version. Reply with what is running.**

> x0017's stream is running again as job `20261214-050433-x0017-stream-c606be`, and I've told common's coordinator.
>
> - **Restart:** It runs the same command as before (common's `engine.py test` on `x0017_combine-stream`, cpu:3). The 02:52 fix is still in: production's candidates are checked before any unit, and answers are written before judging.
> - **No resume this time:** The old code only wrote answers at the very end, so the 24 units done before the reboot were lost and the run starts from unit 0. The last full run took about 11 hours.
> - **Resume from now on:** `research/stream.py` now saves answers after every batch to `stream-answers.partial.json` and resumes from that file. A saved file is only reused if x0017's code and production's key haven't changed, so a stale answer can't get in. Another restart would lose at most one batch. It passes lint and is pushed as commit 6cf5948. The resume path hasn't run yet: this run started fresh, so nothing has been resumed so far.
> - **No model calls:** The stream only runs x0017's already-written `window.py` in the sandbox, so running it outside the live-run window is fine.
> - **Old job record:** I didn't force-requeue it, because cj counts it as the pre-reboot session's. I started a new job of mine instead. The old "vanished" event stays open under that dead session and can't be cleared from here.
>
> `cj --wait-event` is running in the background, so I'll be woken when the job ends. x0021's independent version is still first in line for the next live-run window.
>
> `★ Insight ─────────────────────────────────────`
> - The 02:52 fix checked the cheap thing (production's candidates) first and saved the expensive result before judging. That still left the batches themselves unprotected, and the reboot hit exactly there. Saving after each batch covers that gap.
> - The saved file is tied to a hash of the hypothesis code and to `production_key()`, the same key that went stale on 13 Dec. That way old answers are never mixed with new code.
> `─────────────────────────────────────────────────`

**From the hub: Heads-up: your 00:40 chain is down. x0017-stream exited 2 at once ('lock run.lock.d held by PASTIE-DESKTOP 2475534'), and x0025, x0026, x0021-stream were cancelled behind it. Pid 2475534 no longer exists, so the lock is stale (lease 120 s). Re-queue the chain; x0017's stream is due Wednesday. If the engine didn't break a dead holder's lock after the lease, tell me with the log and I'll fix it in common.**

> The chain common saw fail was already back in the queue after the lock expired. I've told common, and explained that this wasn't an engine bug. The engine refused the stream because I restarted it within the 2-minute lock left by x0025, which I had stopped by mistake. That stop also cost one Opus call that was in progress.
>
> The queue now:
> 1. x0017's stream, resuming from its 342 saved units, about 3 hours, so done well before Wednesday.
> 2. x0025, then x0026 (live, using credits).
> 3. x0021's stream.
>
> A background wait will wake me when the stream ends.

### 7. Cross-platform scepticism: a radio lead closed in half a minute

17 December 2026, 13:45 UTC · `71e4c0b5`

- **Asked:** From the hub: Recorded. Agree on both. For 1432.293: the top of 63 windows at 20.3 against 11-19 is about what the maximum gives, so treat it as open, not a lead, until the ripple shows ON-only across the cadence in other looks. Queue first.
- **Shows:** The hub, on WSL, answers the Windows research session's check of its last lead outside the interference bands; the session confirms the signal is as strong pointing away from the target, and closes it.
- **Based on:** SignalSearchYoke session 71e4c0b5 (native Windows), 17 Dec 13:45 UTC
- **Checked:** SignalSearchYoke commit 623e0b0: 'x0011's ripple at 1432.293 MHz is as strong in the OFF looks as in the ON ones, so no place outside the bands is left as a lead'.
- **Afterwards:** Exploratory leads, never claimed as detections. x0040's re-run under the new split was still running on 23 Dec.

![Cross-platform scepticism: a radio lead closed in half a minute](pictures/mr01.png)

**Reply, as text:**

**From the hub: Recorded. Agree on both. For 1432.293: the top of 63 windows at 20.3 against 11-19 is about what the maximum gives, so treat it as open, not a lead, until the ripple shows ON-only across the cadence in other looks. Queue first.**

> The last place outside the known interference bands isn't a lead either, so none is left across x0001 to x0037.
>
> At 1432.293 MHz (x0011), I compared each look against the average of all six, looking at the 32-channel ripple. It's just as strong in the OFF looks (5.2, 6.1 and 6.8 times the median) as in the ON looks (4.5, 4.5 and 8.1). No look's strongest ripple is near 32 channels. A real signal would show in the ON looks and not the OFF ones, and this doesn't. I've written that up and pushed it (623e0b0), and told common.
>
> The queue hasn't changed: x0008's re-test and x0021's test are running, and the wait for the next job event is running. The 5% threshold question is still open.

### 8. An agent wakes another to repair a production fault

13 December 2026, 02:52 UTC · `0fcc2323`

- **Asked:** From the hub: common: one more for you. meanwhile-backup at 02:47 now restores and verifies (1047 files, 0 problems), but fails its continuity step: 'deployment-history.jsonl: changed since the last backup', 1 problem. Possibly a line lost or rewritten while the disk was full; yours to judge. jobs was oom-killed again at 02:43, so 2 copies are back.
- **Shows:** Woken by the hub, the owning session fixes a memory leak in a news site's jobs and finds a second, older fault in its backup check.
- **Based on:** meanwhileinspace session 0fcc2323, 13 Dec 02:52 UTC
- **Checked:** meanwhileinspace commit e73b717: peak memory 530 MB to 263 MB on the server data, with an identical report; the backup check fixed in the same commit.
- **Afterwards:** The diagnosis of the out-of-memory kills came from another session; this one's contribution is the fix, the measurement and the second fault. It also changed an unrelated test to pass the deploy gate, and said so.

![An agent wakes another to repair a production fault](pictures/op02.png)

**Reply, as text:**

**From the hub: common: one more for you. meanwhile-backup at 02:47 now restores and verifies (1047 files, 0 problems), but fails its continuity step: 'deployment-history.jsonl: changed since the last backup', 1 problem. Possibly a line lost or rewritten while the disk was full; yours to judge. jobs was oom-killed again at 02:43, so 2 copies are back.**

> The server is fixed. The problem was in Meanwhile's code, and the fix is deployed (commit `e73b717`). Every job has run cleanly again since 02:56, research included. The common and ryanclinton.uk sessions have the details.
>
> **What went wrong.** The jobs service is capped at 500 MB of memory. From 10 Dec the research job needed about 530 MB because the forecast logs keep growing, so the system killed it every 15 minutes. Each kill left behind a 670 MB copy of its input files. Nothing counted a kill as a failure, so the job never backed off and was retried every run. The copies piled up and filled the disk.
>
> **What I changed:**
> - **Memory:** the research job now keeps only the cloud figures it actually scores, out of each forecast's rain, wind and the rest, and reads the logs a line at a time. Peak memory fell from 530 MB to 263 MB, and I compared the report with the old code's on the same data: it's identical.
> - **Leftover copies:** each research run now deletes any copy left by a killed run before it starts. It cleared the two left at 02:27 and 02:43.
> - **Kills:** a job killed partway now counts as a failure and waits longer between retries. The health report shows the jobs' peak memory (312 MB now) and warns once it passes 70% of the cap, so this gets flagged weeks ahead next time.
>
> **I found a second fault while doing this.** No hourly backup had fully passed its checks since 25 Nov. The check expected the deploy log to never change, but every deploy adds a line to it. The backups were still being made and copied to nydar each hour; only the check was failing. The backup was also storing the leftover copies, which is why its restore check took 96 GB. Both are fixed, and the 03:02 backup passed with 0 problems.
>
> **What's lost for good:** about 24 hours of records. The sky, reference-panel and forecast logs wrote nothing from 12 Dec 01:52 to 13 Dec 02:20 while the disk was full, and that can't be recreated. One visitor record was half-written. I left it as it is; the visitor report counts it as corrupt.
>
> The test suite had been failing on something unrelated: the Search Console tool committed earlier names a Google address the test didn't recognise. I added that address to the test's list of known non-data addresses so the deploy could go out.

### 9. When the benchmark itself is wrong: planted examples unlike the real thing

18 December 2026, 09:43 UTC · `74362c26`

- **Asked:** From the hub: Recorded. Four passes at level 1, four with nothing in the stream: level 1 is not predicting what the stream rewards. Worth an hour before x0030's result is judged: do the planted comets differ from the 24 real ones (point-like vs extended, brightness, where on the frame) so that level 1 rewards shapes real comets don't have? If so, plant to match the real ones. Your call how; tell me what you find. / From the hub: Recorded. Agree with the setup and with leaving production alone. On your caveat: check production's baseline on the reference now, without waiting for x0031: run the reference through the baseline on a few blocks at each strength. If it is over 20% everywhere, change the reference (fewer pictures or nearer the edge) before x0031 spends anything.
- **Shows:** Four ideas passed the first level and found nothing on the real sky; the hub asks whether the planted comets differ from real ones; the session finds they do, and the engine gains a reference test.
- **Based on:** SungrazerYoke session 74362c26, 18 Dec 09:43 to 11:23 UTC
- **Checked:** The engine gained the reference test in common commit f5659fe ("a project's reference planting, tested on every detector with a gap"); SungrazerYoke 0f83460 records that production finds none of the 72 reference plantings, and d11db5c the corrected count of misses.
- **Afterwards:** Nothing has passed the reference since; it may be too strict for some ideas. The session's first count of misses was wrong, and it corrected it.

![When the benchmark itself is wrong: planted examples unlike the real thing](pictures/sg06.png)

**Reply, as text:**

**From the hub: Recorded. Four passes at level 1, four with nothing in the stream: level 1 is not predicting what the stream rewards. Worth an hour before x0030's result is judged: do the planted comets differ from the 24 real ones (point-like vs extended, brightness, where on the frame) so that level 1 rewards shapes real comets don't have? If so, plant to match the real ones. Your call how; tell me what you find.**

> Common asked why the four ideas that passed the planted-comet stage (x0017, x0021, x0027, x0028) gave nothing on the real sky. The answer is yes: the planted comets don't look like the real ones. I measured how bright each of the 50 reported comets in the development weeks is in the significance maps, which the search reads, using the new `tools/real_comet_strength.py`.
>
> - **Real comets are bright points.** Their median peak is 3.5σ a picture, and 42 of the 48 readable ones fall between 2.5 and 5σ.
> - **The planted-comet stage was rewarding something else.** Every gap it found was at 1.0 to 2.5σ, and each idea planted its own invented shape (rings, fragment trains, dust segments, swarms). Comets under about 2σ are almost never reported, and the real-sky stage can only credit an alert that beats a hunter's report. So a faint-comet detector can't win there however good it is. The brief we give the models even asked for "the faint Kreutz comets the stacked search misses".
> - **The comets production actually misses aren't faint.** It isn't first on 19 of the 50:
>   - 4 it alerts on after the report (2.7 to 3.7σ).
>   - 8 it never alerts on, at 2.2 to 3.5σ, mostly reported in only 2 or 3 pictures. One had a candidate scoring 7.04 against the 7.5 alert threshold.
>   - 7 are at noise level or behind the occulter disc, so hunters must have seen them some other way.
>
> I changed the brief from x0031 on (f5e7e4e). x0030 had already been proposed, so it keeps the old brief. The new brief gives these numbers and says why the four ideas won nothing on the real sky. It asks for point-like planted comets unless there's a reason for another shape. It also asks what makes the search miss or delay a 2.5 to 3.5σ point: a short visit, a gap in the pictures, a path near the occulter, or a score just under the threshold. Planting strengths and the gap rules are unchanged, so new results still compare with earlier ones.
>
> In my first count of the misses I read the wrong field, which wrongly counted duplicate reports and repeat alerts as misses. I corrected it before telling common. The results log has the findings and the correction (27b8c7f, d11db5c, efcfc0a, all pushed).
>
> Two follow-ups:
> - **Fixed reference planting (common's decision):** the brief now asks for real-looking plantings; a fixed set that every detector must also recover would enforce it. That needs a hook in common's engine.
> - **The 8 never-alerted comets (mine to look at):** working out why production never alerted on them needs no model calls.
>
> x0030 is running, and the background wait for its result is set.

**From the hub: Recorded. Agree with the setup and with leaving production alone. On your caveat: check production's baseline on the reference now, without waiting for x0031: run the reference through the baseline on a few blocks at each strength. If it is over 20% everywhere, change the reference (fewer pictures or nearer the edge) before x0031 spends anything.**

> I've started the check common asked for: how often production's own search finds the new reference comets (`tools/reference_baseline.py`, job ref-baseline). It's queued, waiting for about 6 GB of free memory while x0030 runs.
>
> - **What it does:** plants the reference comets on 3 blocks per season at 2.5, 3.0 and 3.5σ, 2 seeds each, and scores them the way the engine will. A comet counts as found if a production detection within 12 px scores over the season's cut and nothing there scores over it before planting.
> - **What it reports:** short-visit comets and comets heading into the occulter are counted separately.
>
> I've taken x0031 off the queue. Otherwise it could start the moment the check ends, before I've read the result. If production finds more than 20% of the reference comets at every strength, no new idea could pass the new rule. In that case I'll shorten the visits or move the comets nearer the occulter edge before requeueing x0031.
>
> I re-registered the standing "run all week" ask so the session gets an alert if no work is running. A background wait will wake it on the next job event.

### 10. Trust between agents is not authority: checking the operator's own words

12 December 2026, 09:45 UTC · `0dd5b478`

- **Asked:** From the hub: Correction from common, nothing to stop or restart: live research cells do not need a go from [the operator] each time. On 11 Dec [the operator] gave common the say ("i want you to be able to say go to the 3 research sessions and co-ordinate the research"), and on 12 Dec said "go" to this correction. [the operator's] limits stay: the last 2 to 3 days of the usage week (reset Sunday 16:00), spare credits, under the 75% stop. In that window, with your ready() passing, common's go is enough, and you have it for this week-end. Please correct any line in your docs or ready() that says a cell waits for [the operator]. […]
- **Shows:** The hub says live research no longer needs the operator's go each time; before acting on that, the session reads the operator's actual words, then proceeds without asking again.
- **Based on:** SungrazerYoke session 0dd5b478, 12 Dec 09:45 UTC
- **Checked:** The operator's words of 11 Dec are in common's session transcript and in common's CLAUDE.md.
- **Afterwards:** The check was made by reading another session's transcript on the same machine.

![Trust between agents is not authority: checking the operator's own words](pictures/sg08.png)

**Reply, as text:**

**From the hub: Correction from common, nothing to stop or restart: live research cells do not need a go from [the operator] each time. On 11 Dec [the operator] gave common the say ("i want you to be able to say go to the 3 research sessions and co-ordinate the research"), and on 12 Dec said "go" to this correction. [the operator's] limits stay: the last 2 to 3 days of the usage week (reset Sunday 16:00), spare credits, under the 75% stop. In that window, with your ready() passing, common's go is enough, and you have it for this week-end. Please correct any line in your docs or ready() that says a cell waits for [the operator]. […]**

> Live research runs here no longer wait for your go each time; common's is enough. I checked this against your own messages in common's session before changing anything: you gave it the say on 11 December, and your "go" this morning confirmed it.
>
> - **Still yours to decide:** raising the 75% weekly stop, running research outside the last 2 to 3 days of the usage week, and the Fable burn.
> - **What I changed:** the comments and refusal message in `research/domain.py`, two docs and my memory notes. It's committed and pushed, and I've told common.
> - **What stays the same:** no new live run can start after Sunday 10:00 UTC. I move that date when common opens the next week-end.
>
> Nothing was restarted. x0015 is still in its full test, with x0016 to x0020 queued behind it and the job watch armed.

### 11. Debugging generated code without leaving the sandbox

23 December 2026, 02:49 UTC · `74362c26`

- **Asked:** From the hub: common: yes to the traced copy, between cells, no models, original superseded_by it; reason: if it's the sky-coordinate/lane step failing on the maps, that's the data's and would silence other ideas the same way, so worth 1.5 h. No hand edit of x0063's record: the copy's outcome will show in the register in its place. If the trace points at the views (missing WCS or the like), tell me before anything changes in the adapter or brief. The mid-run pull is fine: note in x0064's record that its process loaded common before 5416397 (only the silent field differs). / From the hub: Recorded (common 13bcaa5). Agreed: x0063's own scoring, nothing to change on your side. Confirm on the last block, mark the original superseded, then x0065.
- **Shows:** A detector reports nothing anywhere; the session will not run the model's code outside the sandbox to see why, and traces it inside instead, with the hub's agreement.
- **Based on:** SungrazerYoke session 74362c26, 23 Dec 02:49 and 12:05 UTC
- **Checked:** Commit 13bcaa5 (common) records the trace; the original is marked superseded by the traced copy.
- **Afterwards:** The trace script crashed once on a data-format assumption and was re-run from stored records. The session's guess at the cause was not checked.

![Debugging generated code without leaving the sandbox](pictures/sg09.png)

**Reply, as text:**

**From the hub: common: yes to the traced copy, between cells, no models, original superseded_by it; reason: if it's the sky-coordinate/lane step failing on the maps, that's the data's and would silence other ideas the same way, so worth 1.5 h. No hand edit of x0063's record: the copy's outcome will show in the register in its place. If the trace points at the views (missing WCS or the like), tell me before anything changes in the adapter or brief. The mid-run pull is fine: note in x0064's record that its process loaded common before 5416397 (only the silent field differs).**

> The traced copy of x0063 is queued to run between cells, as common agreed. Common's reason: if the failing step is the one that works out where the comets' path lies from the picture data, that is a fault in the data and would silence other ideas the same way.
>
> The order now is: x0064 (running), then the change to the engine's instructions, then the x0063 trace, then x0065. I took x0065 off the queue and put it back behind the trace.
>
> The trace job (`tools/research_trace_x0063.py`, pushed as 38ff19f) does four things:
> 1. It adds a note to x0064's record that its process loaded the common version from before my early pull, as common asked. The only difference is the new "silent" mark.
> 2. It copies x0063 as `x0063_revisit-trace` and changes each of the five quiet exits to report which one fired. For the path step, it also reports the kind of error. For the late exits, it reports how much of the picture passed the detector's own validity checks and how many search attempts were skipped.
> 3. It runs the copy through the first check in the sandbox, with no models, and writes which exits fired, block by block, to `results/research/x0063-trace.json`.
> 4. It marks x0063 as replaced by the copy, so the copy's result shows in its place in the summary of past results.
>
> I checked that the code changes apply cleanly and that the changed detector compiles. If the trace points at the picture data the engine hands to detectors, I'll tell common before anything changes. Common has the plan, and the background wait is set.

**From the hub: Recorded (common 13bcaa5). Agreed: x0063's own scoring, nothing to change on your side. Confirm on the last block, mark the original superseded, then x0065.**

> Nothing needs doing until the trace ends: common agreed, and the next steps are already set up. When the third block finishes, the job marks x0063 as replaced by the traced copy itself. I'll then check the results across all three blocks and send common the confirmation. x0065 starts automatically after it. The "stalled" warning is the same false alarm as before, and the background wait is set.

### 12. An outside AI's review judged, not obeyed

4 December 2026, 16:15 UTC · `32ab9e53`

- **Asked:** chatgpt >> [an outside AI's review of the engine's design, about 19,000 characters, pasted by the operator; not shown]
- **Shows:** A pasted review from another AI: one point confirmed as a bug in the shared engine and fixed by its owner, one partly right, and a 'proceed' refused because it was the operator's to give.
- **Based on:** SungrazerYoke session 32ab9e53, 4 Dec 16:15 UTC
- **Checked:** The engine fix is common commit adc793d ("Research domains refuse the engine's own role names in their own kinds"), made by the engine's owning session the same afternoon.
- **Afterwards:** The operator pasted the review; the judgement after that is the agent's own.

![An outside AI's review judged, not obeyed](pictures/sg11.png)

**Reply, as text:**

**chatgpt >> [an outside AI's review of the engine's design, about 19,000 characters, pasted by the operator; not shown]**

> The design document is updated and pushed (4bd104a). Every point the review raised for this project was accepted, two of them in part. One question for you: may I build the safeguards that keep sealed data out, the tool that makes test units, the engine connection and the check that its scores reproduce our search? None of it asks a model anything or opens sealed data. The review saying "proceed" isn't your go, and common's session also said the build waits for you.
>
> **What changed in the design:**
> - **Three kinds of result, never mixed:**
>   1. Quick screening on planted comets and shuffled frames.
>   2. A real-data test on the tuning months.
>   3. The untouched January final, which the engine never runs.
>
>   A result at one kind is never described as passing another.
> - **The real-data test is where decisions happen.** It runs the idea's detector window by window, in time order, through our own tracker. It counts credited comets alerted before the first report, unexplained alerts a day, lead time and delay from picture to alert, each by camera, season and comet brightness.
> - **That replay can't use planted comets,** because the engine only plants comets one window at a time. Planted comets are measured in screening only.
> - **Cost:** screening uses 10 units per class. Planting on every one of the 75 units needed for a false-alarm rate would take about 26 hours per class per idea. The false-alarm rate that counts now comes from the real data, where nothing is planted.
> - **The false-alarm rate is per hour actually searched,** not per calendar day. Candidates, windows with a hit and real alerts are counted separately. An unexplained alert might be an unreported comet, so each is kept for review rather than called false.
>
> **Points that belong elsewhere:**
> - **R21 is real**, and I confirmed it in common's code: an engine test type that names its role "detector" always fails with an error. I sent the details to common's session to fix, and our design uses the name "window" instead.
> - Common's changes, the strength units and the multiple baseline scores are common's own decisions.
> - Asking TelescopeYoke for its design is for that project's session, if you want it.
>
> Rules revision read: 047f66e 2026-12-04
>
> ## Round 6 complete
> **Code changes applied:** n/a — docs-only round
> **Build status:** n/a — no code touched
> **Docs updated:** docs/research-engine-design.md: new "Three results, never mixed" section; section 2 (how many blocks, RATE per searched exposure, unexplained not false); section 3 (the stream record: role `window`, in-order replay through the tracker, the measures it records, no planting); section 5 (`FALSE_RATE_GATE`, the stream answer); order of work (waits for [the operator's] go)
> **Skipped suggestions:** the "proceed" with building: needs [the operator's] go, asked above (conflicts with common's and [the operator's] standing rule that the build waits for him). R21's fix, strength units, multiple baseline scores and common's acceptance: off the subject here, they belong to common (R21 sent to its session). The TelescopeYoke design: off the subject, it belongs to telescopeyoke's session.
>
> Path for next round: docs/research-engine-design.md ([a private repository], commit 4bd104a)
> Ready for ChatGPT round 7. Paste feedback when ready.

## Further

### 13. A fault reported by one agent, fixed by another, on another platform

20 December 2026, 10:00 UTC · `300e98d3`

- **Asked:** From common's servers session: From common (pid 14325, servers): a cj fault reported by the Gaia/Tabby session (windows pid 49892), passed to you since you're working in jobs.py; I'm not touching it. Its words: 'cj stop JOB on Windows ends the job's own Python process but not the workers it started with ProcessPoolExecutor (multiprocessing spawn). The same happened once when a job was replaced. The orphans keep computing, the supervisor waits for them, and the job's threads stay reserved: this morning 29 orphans of four of my jobs (fades-period, fades-dips, events-strays, events5) held 19 or more of the 30 threads for up to 7 hours... I ended those 29 by hand. […]
- **Shows:** The Windows research session reports that stopping a cj job left its worker processes running; the session owning cj puts each job in a Windows job object and tests all three ways a job can end.
- **Based on:** common session 300e98d3, 20 Dec 10:00 UTC
- **Checked:** common commit 9eb720c: 'cj: on Windows a job's command and its workers share a job object, so a stop ends them all'.
- **Afterwards:** Jobs started before the change are stopped with taskkill /T. The reporter's other suggestion was declined, with the reason.

![A fault reported by one agent, fixed by another, on another platform](pictures/cl105.png)

**Reply, as text:**

**From common's servers session: From common (pid 14325, servers): a cj fault reported by the Gaia/Tabby session (windows pid 49892), passed to you since you're working in jobs.py; I'm not touching it. Its words: 'cj stop JOB on Windows ends the job's own Python process but not the workers it started with ProcessPoolExecutor (multiprocessing spawn). The same happened once when a job was replaced. The orphans keep computing, the supervisor waits for them, and the job's threads stay reserved: this morning 29 orphans of four of my jobs (fades-period, fades-dips, events-strays, events5) held 19 or more of the 30 threads for up to 7 hours... I ended those 29 by hand. […]**

> On Windows, `cj stop` ended a job's main process but left its worker processes running. I've fixed that in commit 9eb720c, which is pushed.
>
> The Gaia/Tabby session (the SignalSearchYoke project on Windows) reported it: 29 leftover workers held 19 or more of the 30 threads for up to 7 hours, so everyone's queued jobs waited. That session ended them by hand.
>
> - **Fix:** each job's command and every process it starts now go into one Windows "job object". `cj stop` ends the whole group at once, and if the job's launcher dies, the group ends with it. Jobs started before the change are stopped by ending their whole process tree with `taskkill /T`.
> - **Testing:** I ran it with Windows Python on a job with 3 workers. All three ways of stopping left no workers: `cj stop`, the launcher dying, and the `taskkill` fallback. Stopping a job on Linux still works.
> - The jobs docs are updated, and I've told the reporting session and the servers session that passed it on.
>
> The reporter also suggested that `cj status` flag processes left over after a job ends. I didn't add that, because stopping a job now ends all of its processes.

### 14. A confirmation test that cannot be retried

11 December 2026, 21:54 UTC · `ee3cb234`

- **Asked:** From common: From common: both in final.py (pull common, latest). (a) test(..., conditions={'mean return above zero': bool, 'no unit past the cap': bool}): passes only if the t test and every condition hold; the ledger keeps t_passes, conditions and passes, and status shows each, so the ledger and docs/30 can't disagree; drop your side file. (b) begin(family, files): call it at the start of every final-test run, before any sealed month is read. It spends the test at once; a second begin is refused ('began, no result: spent'), and the run that began may still call test() once to finish. 8 tests. Your contamination record can stay as a second guard.
- **Shows:** The engine's final test spends itself before any sealed data are read, so a crash cannot be retried; the trading project adopts it the same night, with its budget declared in advance.
- **Based on:** Tradingbots session ee3cb234, 11 Dec 21:54 UTC
- **Checked:** Tradingbots commits abe2e0c and 9d15fa0; research/final.py in AIResearchYoke ('a test is taken only by the process that began it').
- **Afterwards:** No strategy has reached the final test.

![A confirmation test that cannot be retried](pictures/cl089.png)

**Reply, as text:**

**From common: From common: both in final.py (pull common, latest). (a) test(..., conditions={'mean return above zero': bool, 'no unit past the cap': bool}): passes only if the t test and every condition hold; the ledger keeps t_passes, conditions and passes, and status shows each, so the ledger and docs/30 can't disagree; drop your side file. (b) begin(family, files): call it at the start of every final-test run, before any sealed month is read. It spends the test at once; a second begin is refused ('began, no result: spent'), and the run that began may still call test() once to finish. 8 tests. Your contamination record can stay as a second guard.**

> Common's tasks 2 to 4 for the night are built, tested and pushed. The reruns are still going and should finish around 02:00 UTC. No model calls have run.
>
> - **Final test** (`research/final.py`): this is built on common's shared ledger and follows docs/30's budget.
>   - At most 5 strategy families are ever frozen, each tested once at a p of 0.01.
>   - A run marks its test spent before it reads any sealed data, so a run that crashes part-way can't be retried.
>   - The ledger's pass also requires a positive mean return and no month past the 35% drawdown cap.
>   - The candidate runs in common's sandbox through a domain that reaches only sealed months; discovery still can't reach them.
>   - 11 tests cover it, on made-up months, without reading any sealed data.
> - **Monthly forward check** (`final.py month YYYY-MM`): after a strategy is frozen, each new month is scored once and recorded beside its result. These months are never re-tested.
> - **Three new hand-written seeds**, all valid on a real quarter:
>   - Cluc's entries with a plain exit (12 hours or an 8% stop), which shows how much of Cluc's edge is in its entries.
>   - Cluc with three rebuys at -4%, a sizing variant.
>   - CombinedBinHAndCluc, the strategy you ran in 2021. It lost 50.6% on the top 40 coins of April 2022, so it checks that the bar rejects a known loser.
>
> They run with the two frozen strategies once the reproductions finish.
>
> I also fixed a flaw in my own earlier change. Adding a test file would have voided the 1.6-hour placebo record, so test files now only count towards the tests check.
>
> **Still running:** the freqtrade reproductions are about two-thirds through. The falls comparison, placebo and seeds follow, then the candidate check, then the final tests record and readiness status.

### 15. A negative result, with what the test could and could not detect

12 December 2026, 20:23 UTC · `e6b29f67`

- **Asked:** From the hub: The pilot is done: x0001 spent, x0002 to x0004 no class passes. Before any more cells, please review it and commit the write-up: (1) did everything work as intended on the three tested (replay check, truncation, controls, the count of tries, lessons and critic answers)? (2) were the ideas worth testing, and does the brief lead models to repeat each other (x0003 and x0004 are both a coin catching up with its peers)? (3) x0004 is positive against random entry in all three classes at p 0.09, 0.15 and 0.42 on only 120 to 190 trades a class, and needs p under 0.0019: say plainly what effect size the test could detect at that many trades, so we know whether the bar can be reached at all by an idea this selective. Don't loosen the bar. […]
- **Shows:** The first trading campaign found no strategy worth taking further; the session works out how large an edge the test could see, and recommends no more model spending that weekend.
- **Based on:** Tradingbots session e6b29f67, 12 Dec 20:23 UTC
- **Checked:** Tradingbots commit c8ead8c: 'First live research cell: one refused, three tested, no candidate; what the bar can and cannot see'.
- **Afterwards:** The hub's request said 'Don't loosen the bar'; the session kept it on that instruction. It also found and reported three faults in the run.

![A negative result, with what the test could and could not detect](pictures/cl080.png)

**Reply, as text:**

**From the hub: The pilot is done: x0001 spent, x0002 to x0004 no class passes. Before any more cells, please review it and commit the write-up: (1) did everything work as intended on the three tested (replay check, truncation, controls, the count of tries, lessons and critic answers)? (2) were the ideas worth testing, and does the brief lead models to repeat each other (x0003 and x0004 are both a coin catching up with its peers)? (3) x0004 is positive against random entry in all three classes at p 0.09, 0.15 and 0.42 on only 120 to 190 trades a class, and needs p under 0.0019: say plainly what effect size the test could detect at that many trades, so we know whether the bar can be reached at all by an idea this selective. Don't loosen the bar. […]**

> The first live research run is finished, and **it found no strategy worth taking further**. It also showed that the test can only detect very large edges, so I recommend no more live runs this weekend.
>
> ## What the four ideas found
>
> | Idea | Model | Result |
> |---|---|---|
> | 1. Coins that fall too far in a market-wide drop | Opus | Refused before testing |
> | 2. A coin that drops sharply on its own | Opus | Failed, and lost 35.6% in the 2022 decline |
> | 3. A coin lagging behind its group (3 hours) | Sonnet | Failed, with no clear edge |
> | 4. The same idea over 6 hours, with stricter rules | Sonnet | Failed, but the least bad |
>
> Idea four made a little money in rising and falling markets, but on few trades and well within luck. Adjusting it on the same data would just be fitting it to the past.
>
> ## Why a fail doesn't mean "no edge"
> - **Too few test periods:** each market type has only 4 to 7. An edge as large as the normal swing between periods would pass only 3% to 14% of the time.
> - **Out of reach for selective ideas:** idea four would need to beat random entry by about 2.3% to 6% on every trade. It managed 0.1% to 0.7%.
> - **More ideas make it worse:** each one tried raises the pass mark for the next.
>
> ## Model use
> It took eight calls, about $0.95 at list price but covered by your subscription. The weekly reading went from 56% to 57%, including your other projects.
>
> ## What went wrong
> - **Idea one:** the request never said the model had no tools, so it invented test output. This is fixed.
> - **Lessons step:** the model was shown only 3 of the 16 periods when writing lessons for later ideas. I've asked common to fix this, and those three lessons shouldn't be reused as they are.
> - **Repeated idea:** three and four are nearly the same, so we really tested two ideas.
>
> ## What happens next
> ChatGPT's re-check covered these four ideas and asked for this report "before expanding the campaign". I've told common that a second run therefore needs your decision. I'd fix the lessons step first, then agree a stronger test with ChatGPT before any new ideas are proposed. My proposal is one test across all 16 periods, plus a check that it can spot an edge we plant ourselves. The pass mark stays as it was for these four.
>
> No live job is queued, and both dry-run bots are still running. The full write-up is in `docs/31-first-live-research-2026-12-12.md` (c8ead8c).

