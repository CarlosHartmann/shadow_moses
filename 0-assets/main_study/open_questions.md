# Open questions to the author (documentation review of 2026-11-30)

On 2026-11-30 the notes of every step were checked against the code and the data, and what could be verified was corrected in the notes (dated, in brackets where a sentence of the author was wrong or outdated; new material under "Added 2026-11-30"). What only the author can say, or has to decide, is collected here: 68 questions in three parts, each part with the most consequential first. A question is answered when its answer stands in the notes it names; this file can then be shortened or removed.

## The ones that matter most

1. Part A, question 1: four entries in the subreddit lists of step 3a are misspelled (actuellesbians, detrains, tradwives, true_aska_conservative), so r/actuallesbians, r/detrans, r/tradwife and r/True_AskAConservative were never group subreddits and their comments went to the baseline. Correct and rerun from step 3a, or leave and say so?
2. Part A, questions 2 and 3: how the "relevant" marks of the gender sheets and the ages of the age sheet were set (by hand, by pattern, by a language model), since the texts contradict each other and a methods section has to say it.
3. Part C, question 1: 15,737 of the 345,599 "known, not shown" baseline users carry a relevant gender or age flair somewhere in their history, outside what steps 3 to 9 and 13 read. Do they stay in the control group?
4. Part B, question 1: with which subreddit list the index of step 13 was built (six subreddits are in the index and not in indexed_subreddits.txt).
5. Part B, question 5: who annotated new_flairs.xlsx and late_flairs.xlsx.
6. Part A, question 4: the criterion by which 32 users were deleted in the overlap audit.
7. Part B, question 11 and part C, question 12: whether the L1/L2 labels and the annotation keys are to be tracked, and what to do about Reddit user names in tracked files if the repository becomes public.
8. Step 12 (B-speakers/12-display-test/notes.txt, last section): whether level 2 of the display test is restricted to comments without any flair, and why comments without the flair in the subreddit of the flair are in neither level (part C, question 16).
9. The pilot of step 19 (E-annotation/19-anaphora-annotation/notes.txt, "Open points"; the folder was 14-anaphora-annotation until 2026-12-01; several of these points were decided on that day, see decisions_taken.txt, "What the study counts"): the review of the pilot's reference (annotation/pilot_review.xlsx), what "gender unknown" means for the hypotheses, whether an "OP" who is the author of a linked post is a referent of the study, and whether and with what budget the full annotation is run.

## Answered or overtaken during the review
- Part C, question 17 (runtime of step 12's script): about 40 seconds since the summary was extended on 2026-11-30; notes and script now agree.
- Part C, questions 19 to 25 and part A, question 23 (what the README should say): README.md was rewritten on 2026-11-30 from the notes. Still the author's: the "To Do" line kept at its end, one line each on 0-assets/preliminary_study/ and 1-article_src/ if the present ones are wrong, and whether the dependencies used only by the preliminary study stay in pyproject.toml.
- Part C, question 22 (step 16 had no notes): it has them now.
- Part A, question 14 (which statistics count the further occurrences of "OP" as anaphors): answered by the author on 2026-12-01. A repeated "OP" is one of the anaphora of the study and is counted in step 19 (decisions_taken.txt, "What the study counts").
- Part B, question 2 (a sentence for the notes of step 7 on the six subreddits): the notes of step 7 now state that the six are in the index and were never added to indexed_subreddits.txt; the cause is part B, question 1.


---

## Part A: steps 1 to 7, README.md and decisions_taken.txt

Paths are relative to `0-assets/main_study/` unless they start with `/`. Passages of decisions_taken.txt are quoted, because its line numbers are changing in this review. The most consequential questions come first. Nothing below was written into the notes.

1. **Four misspelled entries in the subreddit lists of step 3a: correct them and rerun steps 3a-7 (and what follows), or leave them and say so?**
   - `B-speakers/03a-grouping/subreddit_lists/gender_female.txt` line 40 `actuellesbians` (the data have `actuallesbians`); `gender_political_conservative.txt` line 8 `detrains` (data: `detrans`) and line 9 `tradwives` (data: `tradwife`); `political_conservative.txt` line 11 `true_aska_conservative` (data: `True_AskAConservative`). None of the four entries matches a subreddit in `B-speakers/02-filtering/subreddits.txt`; each of the four near names does.
   - Why it matters: these four subreddits were never group subreddits. Their comments are in the baseline unless the author is in a group through another subreddit. In the 1,000,000-comment baseline sample of step 6 there are 383 comments from r/actuallesbians (106 with a flair) and 29 from r/detrans (9 with a flair), none from the other two; scaled to the whole baseline that is roughly 18,000 and 1,400 comments. gender_female has 51,868 comments in step 3a.
   - Five more entries match no subreddit in the data and have no near name: `age.txt` lines 8, 9 and 39 (`askmenover40`, `50something`, `teenagenation`), `gender_political_conservative.txt` line 5 (`superstraight`), `political_progressive.txt` line 24 (`unionsforsanders`). `political_progressive.txt` lists `socialism` twice (lines 1 and 32); that has no effect.
   - If the answer is "leave them": one sentence with the reason, which I would add to `B-speakers/03a-grouping/notes.txt` (e.g. "found 2026-11-30; not corrected because a rerun of steps 3a-8 and 13 is not worth it; analyses treat these subreddits as baseline").

2. **Which "relevant" marks on the gender sheets were set by a pattern and not by reading the flair, and were they checked by hand afterwards?**
   - From 2026-10-10 (commit fe76df7) to 2026-10-15 (deleted in 02248cc) the folder of step 3a held `auto_approve_flairs.py`. It wrote "X" into a column `automatically_approved` of the sheet `gender_female_or_diverse` for every flair that matched a list of patterns (amab, afab, mtf, ftm, hrt, she/her, nb, trans, "\d\d/? ?F", they/them and others; `git show 02248cc^:0-assets/main_study/3a-grouping/auto_approve_flairs.py`). grouping.py never read that column. According to the audit, in the backup of 2026-10-15 17:22 5,079 of the 6,397 relevant rows of that sheet also had the automatic mark, and after the split 913 of the 2,002 relevant gender_female rows; the column was then deleted. (I did not recount these three numbers.)
   - Why it matters: decisions_taken.txt ("3. The flairs are manually annotated according to the defined groups.") and the 03a notes describe the annotation as manual. If "relevant" was copied from the automatic column without reading the flairs, the method section has to say so.
   - Expected answer: e.g. "the automatic column was a suggestion; I went through every suggested row and set 'relevant' by hand", or the list of what was accepted unread.

3. **How were the ages on the "age" sheet of grouped_flairs.xlsx annotated?**
   - decisions_taken.txt: "LLM-annotated the ages because it became very tedious so I opted for it to convert my "X"-relevant tags to actual ages." `B-speakers/03a-grouping/notes.txt` (paragraph on the age sheet) says the columns are "annotated by hand and in the course of this study, not by the script". The sheet has 6,351 annotated rows of 18,571 (given_age 5,709, given_agerange 455, given_birthyear 122, given_generation 30, given_description 21, given_birthyear_range 16).
   - Needed: the model, the date, the prompt (or where it is kept), what was checked by hand afterwards and how much of it, and what the earlier "X" tags were (set by hand on which rows?).
   - Why it matters: every age group rests on this sheet, and the two texts contradict each other.

4. **What was the criterion for deleting users in the overlap audit?**
   - `B-speakers/05-overlap-audit/notes.txt`, "Why users were deleted": "when their flairs suggested that they had lied in non-minor ways". That is the whole criterion for 8 age deletions and (with "transitioned within the data timespan") 24 gender deletions; the rows of the Decisions and Gender report sheets carry no reason beyond "delete".
   - Why it matters: 32 users are removed from the groups and from the baseline on it.
   - Expected answer: a rule that a second person could apply (e.g. "ages that differ by more than N years with no order in time"), or a reason per user.

5. **Why does the extraction of step 1 contain the same comment more than once?**
   - `B-speakers/02-filtering/notes.txt` rule 1 explains duplicates by several hits in one comment. The second attempt ran with --firstmatch, and every record that passes the other rules has `_otacon_match_index` 0, yet 15,217 comment IDs occur more than once among those records (15,216 twice, one ID eleven times), and the rule removes 15,226 surplus records. I counted this on 2026-11-30 in a read-only pass and wrote the counts, not a cause, into the notes of steps 1 and 2. The five smallest duplicated IDs lie close together (dmehpt1, dmehptc, dmehpx5, dmehq8s, dmehq9s), which would fit one stretch of one dump having been extracted twice; I did not check that further.
   - Why it matters: it is the only unexplained property of the input, and a reader will ask whether the copies are identical.
   - Expected answer: e.g. "the same comments are in two dump files" or "the run was restarted and part of a month was written twice".

6. **Are these six flairs meant to be relevant?** Each stands on two or three rows of its sheet in grouped_flairs.xlsx, one row unmarked and the other(s) marked; the code counts the pair as relevant.
   - political_conservative: askgaybros "No Snowflakes" (rows 893 and 1889). political_progressive: askgaybros "18yo I'mWithHer" (rows 1687, 2316) and "Professional SJW" (rows 1936, 2317). gender_political_conservative: askgaybros "G et out of the LBT" (rows 1432, 2704, 3202) and "G out of the LBT" (rows 1433, 2705, 3203). gender_political_progressive: askmen "MGTOW/TRP is stupid af" (rows 5550, 6058).
   - Expected answer: yes for all six, or the ones to unmark (which would need a rerun from 3a).
   - Related: how did the same pair get onto several rows (the script never appends a pair that the sheet already has)? Expected: "rows copied by hand from another sheet".

7. **liberal_on_guns: is it intended that this user stays in the baseline?**
   - The user has the decision "none" for the political family (barred from both political groups). `B-speakers/04-cross-subreddit-data/cross_subreddit.py` (lines 152-165) removes from the baseline only users with "none" for the families gender and age.
   - Expected answer: "intended" (the user is merely unclear, not unreliable), or "should be removed as well".

8. **The reason cell for liberal_on_guns on the Decisions sheet of `B-speakers/05-overlap-audit/overlap_audit.xlsx` reads "Unclear flairs, remove all X from annotation workbook".** The notes of step 5 say that flair annotations are left untouched and that earlier flair-level clears were reverted. Should the cell read "Unclear flairs; barred from both political groups (user-level decision)"? I did not change the workbook.

9. **From which date is the flair on a comment taken to be the one at the time of writing: January 2015 or June 2015?**
   - decisions_taken.txt, age arithmetic of 2026-10-17, and `B-speakers/03b-age-grouping/notes.txt`: "From January 2015 on". decisions_taken.txt, decision of 2026-11-26 on the display test: "Only comments from June 2015 on". An earlier paragraph says "from about 2015 on". The review has added "(... June leaves a margin.)" to the entry of 2026-11-26.
   - Expected answer: confirm that the two steps differ on purpose and that the added sentence gives the reason, or name the one date.

10. **decisions_taken.txt, age arithmetic of 2026-10-17: "(before, users of 2012-2014 came out 1-3 years too young)". Should this read "too old"?**
    - A flair "16" on a comment of 2012 gave the birth years 1995-1996 before the change and gives 1998-1999 now (counted from 2015). Before the change the user therefore came out three years older than now, not younger.
    - Expected answer: "yes, too old (birth years 1-3 years too early)".

11. **Step 1: when, on which machine and with which version of otacon was the second attempt run, and how did its output become the file second-attempt.jsonl?**
    - `A-raw/01-extraction_stage/otacon_command_second-attempt.txt` gives the command only. Not recorded anywhere: the otacon commit, the date and the runtime, the machine, how the output written under `--output /Volumes/rdisk2/redditdata/output/project3/all_OPs` (one file per month?) became one file of 58,755,574 lines, and whether the second run overwrote the output of the first (both commands name the same --output).
    - Both command files end with "See associated repository for the output of this command." Which repository is meant? The output is tracked neither here nor in otacon.
    - I wrote none of this into the new `A-raw/01-extraction_stage/notes.txt`.

12. **Step 1: which dumps were searched?**
    - `/Volumes/rdisk2/redditdata/comments`: the source (Pushshift monthly comment dumps?), where they were obtained, which months they cover, and a file list or checksums if there is one.
    - Why it matters: the extraction cannot be repeated without this. From the data I could establish only the period: 2006-01-18 to 2021-10-31, with October 2021 complete.

13. **Why was the first attempt (spaCy, "OP" not tagged as adjective) given up, and how large was its output?**
    - decisions_taken.txt: "This proved insufficiently precise as the resulting dataset was much too small." That mixes precision with yield; `A-raw/01-extraction_stage/otacon_command_first-attempt.txt` says spaCy "had a high precision when recognizing the adjectival use". No size is given anywhere.
    - Expected answer: the real reason in one sentence (too few comments? too slow? too many "OP" lost?) and the number of comments.

14. **`A-raw/01-extraction_stage/otacon_command_second-attempt.txt`, under --firstmatch: "further occurrences will be considered in the statistics as anaphors and thus do not go ignored".** Which statistics, in which step? Expected answer: e.g. "in the annotation of step 16, later mentions of OP in the same comment are counted as repeated references".

15. **Step 2: the reasons for three rules.** decisions_taken.txt gives a reason for removing October 2021 (whole quarters) and "u_" subreddits (user pages). None is given for:
    - removing everything before January 2010 (47,581 comments);
    - removing authors whose names end in "Mod" or "Moderator" (402 of the 2,399 excluded names);
    - matching "Bot" only with a capital B (the note of 2026-10-29 in `B-speakers/02-filtering/notes.txt` says lower-case "bot" is missed; was the capital meant to spare names like "abbot"?).

16. **How was the Gender report sheet of `B-speakers/05-overlap-audit/overlap_audit.xlsx` made?** No script in the repository writes it (190 rows; columns Decision, user, group, subreddit, flair, years posted (comments), relevant (annotation), also annotated in other gender sheet), and derive_age_decisions.py and apply_decisions.py need the workbook to exist. Expected answer: e.g. "by a one-off script, since removed, from the Evidence sheet of the first audit; column A filled in by hand".

17. **Step 3b: where do the generation bounds come from, and why is the young/old cutoff 1980/1981?** The only hint is a code comment ("Pew-style definitions", `B-speakers/03b-age-grouping/deduce_birthyear.py` line 34). Expected answer: the source (e.g. Pew Research Center, with year) and one sentence on the cutoff (e.g. "young = Millennials and Generation Z").

18. **How far were the tumblrinaction flairs read: 417 or 544?** decisions_taken.txt: "I had a look at the first 544 flairs and ended it there." `B-speakers/03a-grouping/notes.txt` and the notes of step 9: the first 417 of 3,863, up to "But sweaty, you can be lesbian and like girl dick" (57 marked), which is what the workbook shows; according to the audit the 544th flair of the block ("Cobra-kin. I wasss once a man-kin") is unmarked. Expected answer: "read to 544, last mark at 417", or "417 is right".

19. **decisions_taken.txt, refinement of 2026-10-17: "(51, e.g. "NB on T", ...) were put back into gender_female".** The audit compared the backups of 21:55:34 and 21:56:16 and found +54 and -1 pairs in gender_female. Does 51 leave out the flairs that only mention testosterone? Expected answer: yes or the corrected number.

20. **What made the nine earliest files in `B-speakers/03a-grouping/annotation_backup/` (2026-10-09 and 2026-10-10)?** The only code that writes to this folder, apply_decisions.py, first appears on 2026-10-15 (commit 911eb46). Expected answer: e.g. "copied by hand" or "an earlier version of grouping.py".

21. **Was a second subreddit list ever handed to the indexing process?** `B-speakers/07-unique-usernames-and-subreddits/notes.txt` says of indexed_subreddits.txt "update it whenever a new list is handed off". The file has not changed since 2026-10-17 and equals the list of 2026-10-16. `C-discussion-threads/13-trees-rebuild/explanation.txt` says the six subreddits of subreddits_not_yet_indexed.txt "were indexed later" and, since this review, that all nine of their comments are in the index although the six names are not in indexed_subreddits.txt. So that file is not the complete list of what the index holds. Expected answer: the date and the list of the second indexing (and whether indexed_subreddits.txt should get the six names), or "no second hand-off; the six were in the index because ...". It matters for step 6 too, which samples the baseline only from the subreddits of this file.

22. **Should `B-speakers/04-cross-subreddit-data/cross_subreddit_data/quarterly_statistics.xlsx` be tracked in git, and should `B-speakers/03a-grouping/annotation_backup/` stay tracked?**
    - The step-4 workbook is cited as evidence in the notes of step 5, but its whole folder is gitignored; the statistics workbooks of 3a and 3b are tracked.
    - annotation_backup/ of step 3a is tracked (32 workbooks, about 50 MB; every run of apply_decisions.py adds one), while the same kind of folder in steps 5 and 9 is gitignored.
    - The notes now say what is tracked and what is not; nothing was changed in .gitignore.

23. **Is `poetry run python -m unittest discover -s tests` the command you use for the tests?** The README now gives it. Expected answer: yes.

24. **Runtimes that were never recorded: step 2 (filtering.py), step 6 (baseline_reduction.py; less than twelve minutes on 2026-10-17, from file times) and step 7 (extract_unique_entities.py).** The scripts print them on the console only. If you remember them, or want them measured, say so; I did not rerun anything. For step 2, a read-only pass with the same rules took 12 minutes on 2026-11-30.

---

## Part B: steps 8, 9 and 13, optional/

All paths are under `0-assets/main_study/`. Line numbers are those of the files after tonight's edits. The most consequential questions come first. Where I expect a particular answer, it is given, so that a word is enough.

### Facts only you can supply

1. **Which subreddit list was the index filtered with?**
   - Where: `C-discussion-threads/13-trees-rebuild/notes.txt`, section "The index and the subreddits it covers" (until 2026-12-01 in explanation.txt); `C-discussion-threads/13-trees-rebuild/forest_recon_index.md:11, 58, 93, 104`; `C-discussion-threads/13-trees-rebuild/notes.txt:84`.
   - What is unclear: forest_recon_index.md says the index is limited to the 39,867 subreddits of `B-speakers/07-unique-usernames-and-subreddits/indexed_subreddits.txt` (merge finished 2026-10-20, "do not rebuild"). That section says the six subreddits ClassicMoviePosters, NichirenBuddhism, SeattleHistory, fightingillini, letters and seattlehobos "were indexed later". On disk: none of the six names is in indexed_subreddits.txt, yet all nine study comments from them were found in the index (status "ok" in `work/forest/seed_map`). The merge logs on rdisk2 (`index_merge*.log`) do not record the list, and the index folders are dated 2026-10-19 and 20.
   - Why it matters: the notes cannot say which subreddits the index covers, so "a comment is missing because its subreddit is not indexed" cannot be told from "missing from the dumps".
   - Wanted: was the final merge run with a newer list than indexed_subreddits.txt (which file, which date), or was the index extended later? Expected answer: "the merge of 2026-10-18 to 20 used unique_subreddits.txt as it was after the changes of 2026-10-17, and indexed_subreddits.txt was not updated".
   - I wrote the observation into the three files as a bracketed note, without a cause.

2. **A sentence for the notes of step 7 (answered in part, see the list at the top).**
   - Where: `B-speakers/07-unique-usernames-and-subreddits/notes.txt` (at the time of writing lines 15, 28 and 32; another reviewer is editing that file tonight) and `subreddits_not_yet_indexed.txt`.
   - What: line 28 says the index "covers the 39,867 subreddits of indexed_subreddits.txt", and subreddits_not_yet_indexed.txt still lists the six subreddits as "still to be indexed". Both conflict with the finding in question 1: their nine comments are in the index.
   - Proposed sentence, once question 1 is answered: "The six subreddits of subreddits_not_yet_indexed.txt are in the index all the same (all nine of their study comments were found by step 13); the file shows the difference between two lists, not what is missing from the index."
   - Wanted: yes or no, and whether subreddits_not_yet_indexed.txt should be regenerated or kept as it is.

3. **When and how were the history files on Limbo compressed?**
   - Where: `B-speakers/08-native-speakers/notes.txt:27` and the warning at line 102.
   - What is unclear: the scan of 2026-10-28 read uncompressed `.jsonl` files in `/Volumes/Limbo/reddit-OPsayerhistories/`. Today all 186 + 192 files there end in `.jsonl.zst`, with modification dates of 2026-11-11 and 12. Nothing in the repo records this.
   - Why it matters: it is the reason why `scan_histories.py run` must not be given again with the existing database (it would count 378 files twice). I documented the warning; the date and the tool are missing.
   - Expected answer: "2026-11-11 and 12, with zstd, the uncompressed files were removed afterwards" (or: "they are the staging copies from dissertationhorse/limbo_backup_staging moved back").

4. **How were the sayer histories extracted: command and commit?**
   - Where: `B-speakers/08-native-speakers/notes.txt:26`.
   - What I could write: they come from the otacon repository, `past_commands/run_resumable_sayer_histories.sh`.
   - What is missing: the otacon commit that the extraction ran with, and the dates of the run (the file names show 2026-10-22 to 2026-10-28). Without them the input of steps 8, 10 and 11 cannot be traced to code.
   - Expected answer: a commit hash (the otacon log has `0de47ae adapted to fetching OP-sayer histories`) and "2026-10-22 to 2026-10-28".

5. **Who annotated new_flairs.xlsx, and how was late_flairs.xlsx made?**
   - Where: `B-speakers/09-discussion-users/notes.txt:9, 10, 47, 48`.
   - What is unclear: the notes do not say who annotated new_flairs.xlsx down to the cut-offs (you, an assistant, or an assistant with your review), who applied the tumblrinaction rule of 2026-11-17 to the 3,803 flairs of late_flairs.xlsx (940 marked relevant), and how that workbook was produced: no script in the repo lists these flairs.
   - Why it matters: these annotations decide the membership of gender_political_conservative for 265 users, and a methods section has to name the annotator.
   - Expected answer: one sentence each, e.g. "new_flairs.xlsx: annotated by Claude following the conventions of grouped_flairs.xlsx, spot-checked by me" and "late_flairs.xlsx: written by a one-off script from the unmarked tumblrinaction rows of grouped_flairs.xlsx, judged by Claude with the written rule".

6. **Which figures of the second L1/L2 test are the ones to report?**
   - Where: `B-speakers/08-native-speakers/notes.txt:117` ("28% L1, 12% L2 and 61% ambiguous", weighted precision L1 0.92, L2 0.87, overall 0.90; "These are the figures to report").
   - What is unclear: `evidence/test2_slice_labels.tsv` was rewritten at 19:23 on 2026-11-16, after the three rules of "End of testing", and now has 27.6% L1, 11.1% L2 and 61.3% ambiguous. The precision figures are weighted by the counts per basis on the slice; I could not tell whether those weights were taken before or after the rewrite.
   - Wanted: confirm that the precision figures to report are those of the rules as they stood during the second test (before the three last rules), and that the "12%" is that earlier state. Expected answer: "yes".

7. **Dates of three undated passages.**
   - Where: `C-discussion-threads/13-trees-rebuild/notes.txt:11-23` (the definitions of mention, seed, initial mention and discussion); `B-speakers/08-native-speakers/notes.txt:88` ("Left out on purpose") and `:91` ("Not used").
   - Why it matters: every other decision in these notes carries its date.
   - Expected answer: "2026-10-27" for all three (the day the forest pilot ran and the L1/L2 rules were drafted).

8. **What was the watchdog of the forest build?**
   - Where: `C-discussion-threads/13-trees-rebuild/notes.txt:58`; the last line of `work/forest_run.log` ("watchdog: no progress for 20 min, stopping the build").
   - What is unclear: no such script is in the repo. I wrote that it is not a script of the repo.
   - Expected answer: "a shell loop the assistant started for that night; not kept".

9. **Are the one-off queries behind the unscripted figures of step 9 kept anywhere?**
   - Where: `B-speakers/09-discussion-users/notes.txt:81-87` (the list I added) and line 54 (agreement of the pre-2012 rule with the users' flairs: 155 / 48, 33 / 14, 23 / 4).
   - Why it matters: these figures carry the decision of 2026-11-18 to drop the pre-2012 rule, and they cannot be made again from the repo.
   - Expected answer: "no" (then the notes are complete as they stand), or a path.

10. **3,863 or 3,864 tumblrinaction rows?**
    - Where: `B-speakers/09-discussion-users/notes.txt:47` ("that block (3,863 flairs ...)").
    - What: the audit counted 3,864 tumblrinaction rows with 60 marked on the gender_political_conservative sheet of grouped_flairs.xlsx; the notes say 3,863 flairs (57 + 3 marked, 3,803 unmarked). The difference may be one duplicate row. I did not change the notes.
    - Expected answer: "one flair occurs twice on the sheet; 3,863 distinct flairs is right".

### Decisions of substance (not applied; yours to take)

11. **Commit the L1/L2 labels and the annotation keys?**
    - Where: `B-speakers/08-native-speakers/lists/labels.tsv` (21 MB, gitignored) and `B-speakers/08-native-speakers/evidence/test_key.tsv`, `test2_key.tsv` (gitignored).
    - Why: step 14 (`D-item-selection/14-moderation-filter/comments_with_op.py`) reads labels.tsv. To make it again one needs evidence.sqlite3 (6.5 GB, gitignored), which needs the 4.5 TB of histories on two external disks and about 14 h of scanning. The two keys (uid to author, predicted label and basis) are needed to evaluate the committed workbooks test_sample.xlsx and test2_sample.xlsx; without them the reported precision cannot be recomputed from a clone.
    - Options: (a) commit labels.tsv and move the two keys to `annotation/` and commit them; (b) leave as is and rely on the backup of the machine.

12. **Make the history scan safe against renamed input files?**
    - Where: `B-speakers/08-native-speakers/scan_histories.py:93` (a file's key is its name), `:360` (unknown keys are inserted as not done).
    - What: with the Limbo files now ending in `.jsonl.zst`, `run` on the existing database would scan 378 files again and double the counts in users, flairs and rule_counts. I only documented the warning (notes and docstring); a fix is a change of logic (e.g. keying a file by its name without `.zst`), which I was not to make.
    - Options: (a) leave it, the scan is finished; (b) change the key.

13. **Copy the otacon order and report into this repo?**
    - Where: `C-discussion-threads/13-trees-rebuild/notes.txt:30-36`.
    - What: the text extraction is documented in `/Users/uni/Documents/GitHub/otacon/past_commands/forest_text_extraction/ORDER.md` and `REPORT.md`, which have uncommitted changes there (the update of 2026-11-16). I summarised the facts in the notes. Copies of the two files in `C-discussion-threads/13-trees-rebuild/` would make the step readable without the other repo.
    - Options: (a) copy both files and commit the changes in otacon; (b) leave the summary in the notes as the record.

14. **Rules of step 8 that are collected or matched differently from what the rule list says: keep as they are?**
    - Where: `B-speakers/08-native-speakers/notes.txt:55` (B5), `:81` (E4), `:64` (C2), `:109` (native_unspec).
    - What: B5 ("non-native") and E4 (type of school) have no parser in claims.py, so their hits never enter a label; native_unspec claims are produced and used by no rule; C2 matches nothing when "a" or "an" follows the preposition, so "I grew up in a small town in Texas" is not an origin statement. All four are now stated in the notes.
    - Why it matters: changing any of them changes labels and would put the two tests out of date.
    - Expected answer: "keep as they are; documented is enough".

15. **Should the annotator's standards be written into the notes?**
    - Where: `B-speakers/08-native-speakers/notes.txt:124-129`.
    - What: the guidance in the notes is the draft of 2026-10-27 and allows L1 on residence. The standards you applied in the two tests are only in the "guide" sheet of `annotation/test2_sample.xlsx`. I marked the old guidance as superseded and pointed to the sheet; I did not copy the sheet's text, since it is yours.
    - Options: (a) copy the guide sheet into the notes; (b) the pointer is enough.

16. **Tests and an evaluation script for step 8?**
    - Where: `B-speakers/08-native-speakers/` and `tests/`.
    - What: no test covers patterns.py, claims.py, places.py, decide() or the sampling and resume logic of the scan, and no script draws the samples or computes the precision figures (now stated at `notes.txt:120`).
    - Options: (a) add an evaluation script that reads the two workbooks and the keys and prints the figures of the notes, plus tests of decide(); (b) leave it.

### Files to remove or keep (I removed nothing)

17. `B-speakers/09-discussion-users/data/discussion_users.parquet` (2026-10-30, 31 MB, 3,158,747 rows, old columns admitted_groups and pending_groups): no script writes or reads it any more. Remove? Expected answer: "yes". It is described at `B-speakers/09-discussion-users/notes.txt:91`.

18. `B-speakers/08-native-speakers/annotation/~$test_sample.xlsx` (an Excel lock file of 2026-11-03, 165 bytes, gitignored). Remove? Expected answer: "yes".

19. `B-speakers/08-native-speakers/evidence/dev_sheet.txt` and `test_sheet.txt` (2026-10-30): I described their content (the evidence of the sampled users as text) at `notes.txt:121`. Were they what the annotator read for the development sample and for building test_sample.xlsx, and should they be kept? Expected answer: "yes, the text given to the annotator; keep".

---

## Part C: steps 10, 11 and 12, and the repository as a whole

Paths are relative to 0-assets/main_study/ unless they start with README or pyproject. Line numbers are those of the files after the edits of 2026-11-30. The most consequential questions come first. Each can be answered on its own.

### Steps 10 and 11

1. **B-speakers/11-statement-layer/notes.txt L74 (control group).** Of the 345,599 "known, not shown" baseline users, 15,737 carry a relevant gender or age flair somewhere in their history outside the comments that steps 3-5 and 9 read (gender 9,405, age 9,835; 13,823 of them for a family that the layer settles for them; counted on 2026-11-30 with decide_groups.flair_groups). The purpose of the control group is "users whose age or gender is known from statements but who never show it in a flair". Do these users stay in the control group, are they to be dropped from it, or is this left to the analysis? The notes now state the count and that they are counted among the 345,599; they do not state a decision. Expected answer: one of "stay", "drop", "decide in the analysis".

2. **B-speakers/11-statement-layer/notes.txt L52 (which rules the test measured).** The notes now say that the rules as tested (gender 118 of 120, age 119 of 120) are statements.py and decide_groups.py of commit 99a54a8 (2026-11-25 16:50 UTC). This holds only if statements.py was not changed between the drawing of the test sample (2026-11-18 22:49 UTC) and that commit, as the same paragraph says; git has no commit in between, so it cannot be checked. Is that so? Expected answer: yes. If no, the sentence about 99a54a8 has to be taken out.

3. **B-speakers/11-statement-layer/notes.txt L100 (point 9 of "Scripts") and L71 ("Checks").** (a) With which command or query was data/evidence/claims.parquet of the slice replaced by the rows of data/all/evidence/claims.parquet on 2026-11-26? No script does it, and the notes now say "the command was not recorded". (b) Was the second check of L71 ("their 37,070 rows of the layer are the same in both tables") made before that replacement, i.e. against a slice table computed from find_evidence.py's own output with the final rules? Today the check holds by construction, because both tables are computed from the same rows; the notes now say so. If it was made before the replacement, it was a real comparison of the two ways of collecting the evidence and the notes should say that. Note: data/evidence.log (the last find_evidence.py run on the slice) ended at 19:37 UTC on 2026-11-25, and statements.py was last changed at 19:39 UTC.

4. **B-speakers/10-pre-2012-history-check/notes.txt L61 (the commands that drew the samples).** The commands were not recorded. From the description in L63-68 they would be: `check_sample.py make dev --low 0 --high 0.5 --per-cell 10`; `check_sample.py make dev2 --low 0 --high 0.5 --per-cell 7 --exclude dev`; `check_sample.py make test --low 0.5 --high 1 --per-cell 10`. The key files agree with the ranges (dev 155 users, fractions 0.0001-0.4937; dev2 86 users, 0.0064-0.4893, none of them in dev; test 107 users, 0.5002-0.9907). Are these the commands? Expected answer: yes. They would then be added to the notes as a record, with the warning not to run them.

5. **B-speakers/10-pre-2012-history-check/notes.txt L61 (the missing workbooks).** `make` always writes annotation/NAME_sample.xlsx, but annotation/dev_sample.xlsx and dev2_sample.xlsx are not in the folder and were never committed. Were they deleted on purpose (the annotators worked from data/NAME_sheet.txt and wrote NAME_sample.tsv)? It matters because their absence switches off the only overwrite guard of `make`. Expected answer: deleted on purpose because the annotation is in the .tsv files.

6. **B-speakers/10-pre-2012-history-check/notes.txt L65 and L77 (rule versions).** Commit 528dcfd (2026-11-18 16:22 UTC) lies between the drawing of the test sample (13:06 UTC) and the end of the author's annotation (test_sample.xlsx saved 18:32 UTC), and L68 says no rule was changed in that time. Is the statements.py and decide_groups.py of 528dcfd the version of L65, "the rules as they stood then" (development 2: 176 of 176; development 1: 401 of 412)? If yes, the notes can say that this one earlier version is in git. Expected answer: yes.

7. **Who the blind annotators were (B-speakers/10-pre-2012-history-check/notes.txt L63-64; B-speakers/11-statement-layer/notes.txt L34).** Which Claude model annotated the development samples (step 10: five and three annotators; step 11: four), and what were they told beyond the guide text that is in check_sample.py (GUIDE) and check_layer.py (DEV_GUIDE)? Neither is recorded anywhere, and the sheets they saw (data/*_sheet.txt) are gitignored and cannot be written again.

8. **B-speakers/11-statement-layer/notes.txt L20-27 (who fixed the plan).** "Pilot (planned 2026-11-18)" and "Criteria, fixed before the run" (0.97 for gender, 0.97 for age, 0.95 agreement with flairs) do not say who fixed them. Later decisions are marked "the author's decisions" or "on the author's word". Were the plan and the criteria fixed by the author, or proposed by Claude and agreed by the author? Expected answer: one sentence.

9. **B-speakers/10-pre-2012-history-check/notes.txt L10-22 (who decided, and why these thresholds).** "Decisions (2026-11-18)" does not say who decided; only "What the result is used for" says "decided with the author". Reasons are given for the minimum of two comments and for the age limits, but not for: 5 statements for every one of the other gender, 10 for every one of the other political side, 75% of the age statements, and 30 letters and digits for a repeated line. Who set these, and on what grounds (e.g. looked at on the development sample, or set by judgement)?

10. **B-speakers/11-statement-layer: the pilot's summary as a file.** The figures of "Pilot: what was run" are those of summary.txt as committed in 99a54a8; the summary.txt in the folder was overwritten on 2026-11-26. The notes now point to `git show 99a54a8:0-assets/main_study/B-speakers/11-statement-layer/summary.txt`. Do you want that summary kept as a file of its own (e.g. summary_pilot.txt) instead of a git reference? I did not create a file.

11. **B-speakers/10-pre-2012-history-check/data/find_evidence.log.** It is the redirected output of the run of 2026-11-18 13:06 UTC (214,782 pieces of evidence) and does not describe the present claims.parquet (216,439). The notes now say so (L27). Keep the log or remove it? The same question for B-speakers/11-statement-layer/data/evidence.log (run of 2026-11-25, 2,236,637 pieces; the present table has 456,830 rows) and data/all/decide.log (first decide run, superseded by summary_all.txt two minutes later).

12. **User names in tracked files.** annotation/*_key.tsv and conflicts.tsv of step 10, annotation/*_key.tsv of step 11 and B-speakers/09-discussion-users/pre2012_rule_users.tsv contain Reddit user names and are tracked in git. If the repo is to be made public, this needs a decision (keep, hash, or untrack).

13. **B-speakers/11-statement-layer/notes.txt L116 ("Rules fixed after the test": the second scan of the 313 sample users).** How were the histories of the 313 users of the development and test samples "scanned again with the final rules" on 2026-11-25? The notes now say "the command was not recorded". Expected answer: the command, or "an ad-hoc script that was not kept".

14. **B-speakers/10-pre-2012-history-check/notes.txt L91.** "the users of this step would have added about 24,000 there and about 48,000 (1%) from 2012 on": no script or file gives these two figures ("about 37,000" is 8,124 + 28,775 from B-speakers/09-discussion-users/notes.txt). Where are they from, and should they stay?

15. **B-speakers/11-statement-layer/notes.txt L22 (users without a row in step 9's table).** Of the 82 users of the slice without a row in B-speakers/09-discussion-users/data/user_groups.parquet, 78 are users of the pre-2012 rule whose groups were taken away and 3 are in step 9's conflicts.tsv; 1 is in neither file (among all users: 1,872 = 1,847 + 23 + 2). Who are the 2 remaining users? Low importance; the notes state the counts.

### Step 12

16. **B-speakers/12-display-test/notes.txt L10 (finding 13-1).** Level 2 takes only comments in unrelated subreddits; comments in the subreddit of the user's flair that do not carry it are in neither level (117,087 for gender). L10 states the decision but not the reason, and B-speakers/11-statement-layer/notes.txt (end of "Display levels") names exactly those comments as "the controls to look at". What is the reason for leaving them out?

17. **B-speakers/12-display-test/notes.txt L22 against find_display_discussions.py L26 (finding 13-4).** The notes say the script takes "about 20 seconds", the docstring says "(a few minutes)". Which is right?

### The repository and the README

18. **Leftovers (finding R-5).** Keep and explain in the README, or remove: the "To Do" line of README.md; 0-assets/preliminary_study/ (48 files of the preliminary study); A-raw/01-extraction_stage/otacon_command_first-attempt.txt (the abandoned first attempt); the empty package src/shadow_moses/.

19. **README: research question.** One sentence on the research question and on the state of the project, for the first paragraph.

20. **README: what the repo does not produce.** (a) Where does the tool otacon live (the notes say "see associated repository")? (b) How is the index of subreddits by comment id built (step 13, scan_threads.py reads 200 files, 108.7 GB)? (c) How were the "OP sayer histories" on the two disks extracted?

21. **README: step 13.** Is render_discussions.py run again after detect_bots.py?

22. **README: step 16.** 14-anaphora-annotation/ appeared on 2026-11-30 and has no notes. One line on what it does, for the list of steps.

23. **README: setup.** (a) spacy, en-core-web-trf, pandas, openai and matplotlib are imported only by the scripts in 0-assets/preliminary_study/: keep them as dependencies or move them to an optional group? (b) The README draft says every script is run with `poetry run python ...` from the repo root, but B-speakers/08-native-speakers/notes.txt uses `python3`: is `poetry run python` right for step 8 as well? Expected answer: yes.

24. **README: other folders.** One line each on 0-assets/preliminary_study/ and 1-article_src/ (the article, Quarto).

25. **README: "What cannot be reproduced from the repo alone".** The draft lists: the extractions that need the dumps, the index and the history disks; the hand annotation; the samples for checking (drawn from the data as they were at the time; the key files are the record); the figures that the notes mark as counted by hand. Is the list complete?
