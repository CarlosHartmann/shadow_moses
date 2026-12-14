# Open questions to the author

First written on 2026-11-30, when the notes of every step were checked against the code and the data: 68 questions in three parts. Reviewed on 2026-12-08 and answered by the author the same day. The last one, which needed a disk and not an answer, was closed on 2026-12-09. Three new ones, C28 to C30, were added the same day, when the method of step 18 was decided; two of them were answered that evening and the third on 2026-12-10. The numbers are those of 2026-11-30, so that the notes that refer to them still do; C26 and C27 were added on 2026-12-08, C28 to C30 on 2026-12-09. A question is answered when its answer stands in the notes it names; it is then taken out here and listed under "Closed". On 2026-12-14 a new list was added at the author's request: what is open before the material is sent through the language models (D1 to D9 questions, T1 to T10 things to do, P1 to P5 for a preregistration only).

## What remains

Added on 2026-12-14: what is open before the material is sent through the language models. The author is not sure whether the study is preregistered (D1), so the list has three parts: what has to be settled before any comment of the material is read, with or without a preregistration; what only a preregistration needs; and what is open without holding anything up. The proposals named here are Claude's and stand in the files named; none is decided.

The questions of 2026-11-30 to 2026-12-10 are all closed (below): C28, the last of the three that the method of step 18 left, was answered on 2026-12-10, and A12, the last of the first list, was closed on 2026-12-09.

### Before any comment of the material is read

To decide (the author):

- D1. Is the study preregistered? Either way D2 to D7 have to be fixed before the first package is read: they say what is read and when the reading ends, and by the author's rule nothing about the outcome may steer that (decisions_taken.txt, "How much is annotated, and how"). If there is no preregistration, what stands in its place has to be said. Proposed: the plan, the quotas and the analysis scripts (T8) as they are in the repository on the day before the first package, as a tagged commit that is pushed, so that its date is on record outside this machine; the article then says that the plan was fixed beforehand and not registered.
- D2. The quota per cell, the caps per user and year, and the packages. Proposed (D-item-selection/16-packages/notes.txt, "What it points to" and "What the reading costs"): caps of 1 for the baseline, the gender groups, L1 and L2, and of 3 for the generations and both political families; a quota of 125 or 75 qualifying comments per cell; a first package of a tenth, then five of a fifth of the rest. Nothing of it is written down as a setting: there is no quotas.tsv and no plan.tsv, and design.USER_CAP is set for the baseline only.
- D3. The rule that turns the first package into the final quota. Proposed: 700 × p × (1 − p) with p the share of "they" of package 1 over all groups together, rounded up to the next 25, at least 75 and at most 200; and with it the factor by which the anaphora of one comment being alike widen the error, multiplied in if it is above 1 (F-analysis/preregistration_draft.md, section 5).
- D4. H9: how far the comments without the flair are read, and the cap per user. Proposed: 400 qualifying comments per year and at most 10 comments per user, level and year, which reads about 60,000 comments for about 210 US dollars (16-packages/notes.txt, "H9, the display levels").
- D5. The other expressions for the original poster ("the guy", "her husband"): which model asks, how it is checked, and who says which expressions are male or female. On the first half only gpt-6.1-terra finds the author's three expressions and gives no others, at 1.38 dollars per 1,000 comments asked; the benchmark has six such expressions in 215 comments, too few for a measurement. Proposed check and classification: preregistration draft, section 3 (E-annotation/19-anaphora-annotation/notes.txt, "Open after that").
- D6. Where the models run: at the hosts of the benchmark runs, on the university's cluster, or at Helmholtz Blablador (T1). Proposed rule: whichever it is has to meet the same marks on the benchmarks before it reads the first package, is chosen once and kept (preregistration draft, section 7). With it, asked on 2026-12-13 and not answered: whether qwen is tested with longer reasoning. That matters only if qwen is to take more of the reading on the cluster (for the meaning of "OP" it has 267 of 285 at low reasoning, glm-5.4 has 283 of 286).
- D7. The sum and the go. The ceiling on record is 1,000 US dollars, able to rise to 3,000 (decisions_taken.txt, 2026-12-08). The estimate is now about 850 to 1,940 dollars with the reserve, and about 1,050 to 2,350 with H9 (funding_brief.md). Open: which sum holds, whether the run waits for funding, and the key that pays. The key for tests has an allowance of 60 dollars, of which about 44.50 are spent; a full run needs the author's explicit go and a budget of its own.
- D8. Whether the study needs an ethics review or a data management statement at the author's institutions. Nothing in the repository records one. Comments of Reddit users are sent to commercial hosts, and a journal may ask. Claude's question, for the author to check.
- D9. What the runs keep beside the answers, given how the answers are to be published. Every answer is to be published (decided 2026-12-12), and a public copy needs the user names hashed (B11, C12, below). The runs can store everything and the form of publication can follow later, if the author agrees to that order.

To do:

- T1 (the author). Helmholtz Blablador: how access works and which models are offered. From its public pages, read on 2026-12-13 (https://sdlaml.pages.jsc.fz-juelich.de/ai/guides/): the interface needs a key; of the models that were benchmarked here it offers only Mistral Large 4, not hy4, glm-5.4 or qwen4-35b-a3b; the limit is 20 requests a minute from outside; its operators ask to be told before heavy experiments; the models behind its short names change, and nothing is said about a fixed seed. Mistral Large 4 on the benchmarks, at its own host: the meaning of "OP" 280 of 286; the text of step 18 72 of 80 unknown contexts kept and 8 called unknown wrongly; the strict question on names misses its mark; the anaphora meet both marks on the first half. To ask the operators: whether a run of this size is welcome, and whether a model's revision and precision can be fixed and stated. The same for the university's cluster: how a visitor gets access, and that it runs the 35B Qwen model but nothing larger (the author, 2026-12-13).
- T2. Runners for the material. So far there are only the scripts that ask the models about the benchmarks (op_meaning_models.py, op_knowledge_models.py, op_knowledge_links.py, name_models.py, anaphora_models.py). Needed for each of the steps 17, 18 and 19: a script that reads a package, sends only comments that passed the screen of step 14, asks one thing per request at one fixed host, stores every answer as it came with all its settings (decisions_taken.txt, 2026-12-12), goes on where it was cut off, stops at a budget, and writes the files that package_counts.py reads. With them: the word rules of 17a over the material, the contexts with a gendered user name as the only sign for H8, and tests.
- T3. The runners on the benchmark comments, before the first package: they have to give what the benchmark runs gave, and the run measures price, time and refused requests per 1,000 comments under real conditions. These comments have been seen, so nothing new about the outcome is learned.
- T4. After D2 to D4: quotas.tsv, plan.tsv and design.USER_CAP; the lists of the two display levels of H9 in the draw (so far they exist only for the simulation, power_levels.py); then package 1 is drawn (draw_packages.py).
- T5. The script for the blind re-estimation, written and tested before package 1 is read: it gives the share of "they" over all groups together, the factor of D3 and the yield, and nothing else. The counts per cell that decide on a further package are there (package_counts.py).
- T6. The check after each package: the draw of the sample and a page on which the author judges the model's decisions about the numbered words (proposed: 50 words of each kind among those counted and 50 among those not counted) and the other expressions that the model gives.
- T7. The user names in the runs: the first pass and the strict question over the authors of the posts, and a page for the names left unclear in the cells whose list ends before the quota (about 2,500 to 4,500 names for the author to judge; 16-packages/notes.txt).
- T8. The analysis as scripts, before any outcome exists: the test of each hypothesis as the analysis plan has it, the limit of a tenth per subreddit on the qualifying comments, the resampling for H7, the interval for H8, the mixed model beside. Run on the simulated data of power.py and committed before package 1. Without a preregistration this is what shows that the analysis was fixed beforehand.
- T9. On the day of the run: the prices and limits of the hosts, how long package 1 takes (about 26,000 comments, more than 50,000 requests), the revision of the weights of each model on record, and whether the weights of glm-5.4 have been published by then (shared/model_weights.txt).
- T10. If a model, a host or a precision changes before the run (D6): its measurement on the benchmarks first. The second halves have been measured once per model; a further model on them is a second use and is stated as such.

### Only for a preregistration

- P1. Where it is filed and whether it is public at once; the title.
- P2. The form of the interval test for H8, which is a proposal in the analysis plan.
- P3. Where the answers are published and in what form the Reddit data terms allow (see D9).
- P4. The article and the preregistration say the same. Open in the article, which is the author's to edit: H8 is about young commenters; the marks that were missed (the first pass and the strict question on names, hy4 on the anaphora); the further measurements on second halves; the flaw of H9; that the weights of glm-5.4 are not published; the reference Bjorkman 2017.
- P5. The points marked [open] in the draft are D2 to D6 and P1 to P3. When they are settled the draft is read once as a whole by the author and rendered again (F-analysis/preregistration_draft.pdf is the draft of 13 December).

### Open without holding anything up

- Two labels of the names benchmark that Claude noted for another look by the author: N0699 and N0753, both male for the author (D-item-selection/18-op-knowledge/notes.txt). A change would move the benchmark's figures by a name.
- D-item-selection/18-op-knowledge/benchmark_models.txt holds every combination of models and is very long; whether it is cut down.
- The fields at the end of funding_brief.md are the author's to fill in.
- The intermediate files of the steps are cleared at the end, on the author's word.

---

## Closed

Each entry says where the answer stands. "The author" means the author's answer of 2026-12-08.

Answered by the author on 2026-12-10:
- C28 (the models of step 18, and with it the model of 17b): 17b by z-ai/glm-5.4 at a fixed host; step 18 by gpt-6.1-terra for `shown`, `username` and `link` and by Claude Sonnet 5.5 for `refer`. Four models with open weights, hy4 with reasoning and hy4-flash at a fixed host were tested first. decisions_taken.txt; the notes of steps 17 and 18.

Answered by the author on 2026-12-09:
- C29 (which images are sent to a model): the links of posts marked over 18 are neither retrieved nor sent; those of posts in subreddits for teenagers that are not marked over 18 are, and the images are sent without a check of their own. Notes of step 18 ("The method of this step"; "After the decision" for what one such image held), decisions_taken.txt.
- C30 (the prompts of step 18): revised and scored again on all comments. The revised `username` is kept, the revised `shown` is not. Notes of step 18 ("After the decision"), decisions_taken.txt.

Answered by the author on 2026-12-08:
- A1 (four misspelled subreddit names in step 3a): not corrected; the author takes it as a very small limitation of the study, to be stated in its report. The counts and the reasons are in the notes of step 3a; decisions_taken.txt.
- A18 (how far the tumblrinaction flairs were read): to the 544th; the last mark is at the 417th. Notes of step 3a, decisions_taken.txt.
- B17 (the leftover table data/discussion_users.parquet of step 9): deleted. Notes of step 9.
- C1 (the control group of the statement layer and its users with a flair elsewhere): left to the analysis, if the control group is used at all; most likely it is not. Notes of step 11.
- C16 (why comments in the flair's own subreddit without the flair are in neither level): the subreddit's topic may itself show who the user is; they are used only if the power needs them. Notes of steps 11 and 12.
- C26 (level 2 without any flair): yes. Notes of steps 12 and 16, decisions_taken.txt.
- A2 (marks set by a pattern on the gender sheets): a visual aid; every suggested row was gone through by hand. Notes of step 3a, decisions_taken.txt.
- A3 (the ages on the age sheet): begun by the author with "X" marks, continued by Claude Code for the birth years, a part checked by the author without finding an error; model, date, instruction and the size of that part not recorded. Notes of step 3a, decisions_taken.txt.
- A4 (the criterion for deleting users in the overlap audit): decided user by user, reasons not recorded. Notes of step 5.
- A6 (six flairs with disagreeing rows): all six count; rows were copied by hand between sheets and appended again by the script. Notes of step 3a.
- A7, A8 (liberal_on_guns): stays in the baseline on purpose; the reason cell of the workbook is reworded. Notes of step 5.
- A9 (January or June 2015): the two dates differ on purpose. decisions_taken.txt.
- A10 ("too young"): it should read "too old". decisions_taken.txt.
- A11 (the run of the second attempt): started 2026-09-30 on this machine, about a week, otacon at c05875c; otacon, the "associated repository", joins its output into one file at the end. Notes of step 1.
- A13 (why the first attempt was given up): too few comments, so the recall had to be too low; the number was not recorded then and was counted on the disk on 2026-12-08 (502,451 comments, 0.86% of the second attempt). Notes of step 1, decisions_taken.txt.
- A15 (reasons for three rules of step 2): Reddit before 2010 too small and too uniform; "Mod" accounts are helper accounts with canned messages; lower-case "bot" left out to spare ordinary names. Notes of step 2.
- A16 (the Gender report sheet): a one-off script that was not kept. Notes of step 5.
- A19 (51 or 54 flairs put back): 51 leaves out the flairs that only mention testosterone. decisions_taken.txt.
- A20 (the nine earliest backups): copied by hand. Notes of step 3a.
- A21, B1 (the subreddit list of the index): the merge used unique_subreddits.txt as after 2026-10-17 (34,475 subreddits, the present file); indexed_subreddits.txt was not updated and stays as the fixed input of step 6. Not an error: every subreddit of a study comment is in the index, and no seed is missing from it. Notes of steps 6, 7 and 13, forest_recon_index.md.
- A22 (what is tracked): step 4's quarterly_statistics.xlsx is tracked now; annotation_backup/ of step 3a stays tracked. Notes of steps 3a and 4, .gitignore.
- A24 (runtimes): not recorded for steps 2, 6 and 7. Notes of those steps.
- B3 (the history files on Limbo): compressed in place by the author on 2026-11-11 and 12 with one-off scripts. Notes of step 8.
- B4 (the code of the history extraction): otacon b3c2a23, changed while the run was going (2026-10-22 to 28). Notes of step 8.
- B5 (who annotated new_flairs.xlsx and late_flairs.xlsx): Claude, spot-checked by the author; tumblrinaction checked as a whole by the author, who set the cut-offs; how late_flairs.xlsx was made is not recorded. Notes of step 9.
- B6 (which precision figures to report): those of the second test, before the last three rules. Notes of step 8.
- B7 (three undated passages): 2026-10-27. Notes of steps 8 and 13.
- B8 (the watchdog): a shell loop of the assistant for that night, not kept. Notes of step 13.
- B9 (the one-off queries of step 9): not kept. Notes of step 9.
- B11, C12 (labels, keys and user names): lists/labels.tsv and the two keys of step 8 are tracked now; a public copy of the repository would need the user names hashed. Notes of step 8, .gitignore.
- B12 (the history scan and renamed files): left as it is. Notes of step 8.
- B13 (the otacon order and report): copied into otacon_order/ in step 13's folder. Notes of step 13.
- B14 (four rules of step 8 that differ from the rule list): kept. Notes of step 8.
- B15 (the annotator's standards): copied into the notes of step 8.
- B16 (evaluation and tests for step 8): evaluate_tests.py and tests/test_native_speakers.py; they give the figures of the notes. Notes of step 8.
- B19 (dev_sheet.txt and test_sheet.txt): the text given to the annotator; kept. Notes of step 8.
- C2 (which rules the test of step 11 measured): those of commit 99a54a8. Notes of step 11.
- C3 (the replaced evidence of the slice): done by Claude Code, command not recorded; the author thinks the second check was made before it. Notes of step 11.
- C4, C5, C6 (step 10: the commands of the samples, the missing workbooks, the rule version of 528dcfd): confirmed. Notes of step 10.
- C7 (the blind annotators): Claude Opus 5.5; what they were told beyond the guides is not recorded. Notes of steps 10 and 11.
- C8 (who fixed the pilot's plan): proposed by Claude, agreed by the author. Notes of step 11.
- C9 (who set the thresholds of step 10): the author's judgment after discussion with Claude. Notes of step 10.
- C10 (the pilot's summary): kept as summary_pilot.txt. Notes of step 11.
- C11 (three logs): kept. Notes of steps 10 and 11.
- C13 (the second scan of the 313 sample users): an ad-hoc script that was not kept. Notes of step 11.
- C14 (two figures of step 10): counted again, 24,120 and 48,176; they stand. Notes of step 10.
- C15 (two users without a row): not looked into; nothing rests on them. Notes of step 11.
- C18 (leftovers): the README's "To Do" line is removed; the other three stay.
- C23 (dependencies): kept; the README says what uses them.
- C25 (what cannot be reproduced): the README's list is complete.
- C27 (pilot_review.xlsx): no longer used; a record of the pilot. Notes of step 19.

Closed by Claude on 2026-12-08, by counting or because it was answered already:
- A5 (why the extraction has the same comment more than once): counted on the whole file. The dump of September 2017 holds the comments of two stretches of time twice, as two records retrieved at different times (15,538 IDs), and one comment of 2018-01-01 eleven times. It is a property of the dumps, not of the extraction; step 2 keeps the record retrieved first. In the notes of steps 1 and 2.
- A17 (where the generation bounds come from, and why young and old are cut at 1980/1981): the bounds are those of the Pew Research Center (Dimock 2019), and the cutoff is the bound between Generation X and the millennials, which is how the author defined young and old for H4 on 2026-12-08. Added to the notes of step 3b. Whether the article cites Pew for it is the author's to say.
- A23 (the command for the tests): `poetry run python -m unittest discover -s tests`, as the README has it; by the author's rule every script and test is run in the repository's environment.
- B2 (a sentence for the notes of step 7): merged into B1.
- B10 (3,863 or 3,864 tumblrinaction rows): counted. The sheet has 3,864 rows for tumblrinaction; one of them (row 3817) has an empty flair cell. 3,863 flairs is right: 60 marked, 3,803 unmarked, which are the flairs of late_flairs.xlsx. Added to the notes of step 9.
- B18 (an Excel lock file in step 8's annotation folder): it is no longer there.
- C19, C20, C24 (README: the research question, what the repository does not produce, the other folders): the README has them since 2026-11-30, written from the notes. If the author wants another wording, the README is the place. The commit of the history extraction stays open as B4.
- C21 (README, step 13: the order of the bot detection and the rendering): the notes of step 13 give the order since 2026-11-30 (detect_bots.py before render_discussions.py) and say why.
- C23, part b (step 8 is run with `poetry run python`): yes; the notes of step 8 were corrected on 2026-11-30.
- From the list of 2026-11-30, "the pilot of step 19": what "gender unknown" means (the main goal is the contexts where nothing shows the gender; weak signs are "unclear"; decisions_taken.txt, 2026-12-01 and 2026-12-07), whether an "OP" who is the author of a linked post counts (no: it is another person; 2026-12-01), and whether and with what budget the annotation is run (in packages sized by a power calculation, up to 1,000 US dollars and the end of February 2027, a ceiling that can rise to 3,000 dollars and by two months; 2026-12-04 and 2026-12-08). What is left of it is C27.

Closed by Claude on 2026-12-09, when the author had attached the volume of the dumps:
- A12 (the file list and checksums of the dumps): taken with `A-raw/01-extraction_stage/dump_checksums.py`. `dumps_comments.tsv` (229 files, RC_2005-12 to RC_2024-12) and `dumps_submissions.tsv` (235 files, RS_2005-06 to RS_2024-12) in that folder give the size, the time of change and the SHA-256 checksum of every dump on the disk. Notes of step 1; the notes of step 13 point to them.

During the review of 2026-11-30:
- A14 (which statistics count the further occurrences of "OP" as anaphors): a repeated "OP" is one of the anaphora of the study and is counted in step 19 (the author, 2026-12-01; decisions_taken.txt, "What the study counts").
- C17 (runtime of step 12's script): about 40 seconds; notes and script agree.
- C22 (the anaphora step had no notes): it has them (E-annotation/19-anaphora-annotation/notes.txt).
