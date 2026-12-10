# Open questions to the author

First written on 2026-11-30, when the notes of every step were checked against the code and the data: 68 questions in three parts. Reviewed on 2026-12-08 and answered by the author the same day. The last one, which needed a disk and not an answer, was closed on 2026-12-09. Three new ones, C28 to C30, were added the same day, when the method of step 18 was decided; two of them were answered that evening. The numbers are those of 2026-11-30, so that the notes that refer to them still do; C26 and C27 were added on 2026-12-08, C28 to C30 on 2026-12-09. A question is answered when its answer stands in the notes it names; it is then taken out here and listed under "Closed".

## What remains

One question that the decision for the method of step 18 leaves (2026-12-09; `D-item-selection/18-op-knowledge/notes.txt`, "The method of this step" and "After the decision"). It does not hold up the annotation of step 19's benchmark; it has to be answered before step 18 is run on the material.

- C28 (the models of step 18): which model answers the questions about the text (`shown`, `username`, `refer`) and which one looks at the links (`link`). The author looks at it later (2026-12-09) and wanted models with open weights tested first: four of them read the benchmarks of steps 17b and 18 through fixed hosts in the night of 2026-12-09 (the notes of both steps, "models with open weights"). On step 18 none reads the text better than gpt-6.1-terra; tencent/hy4 without reasoning is as rarely wrong at a third of the price and keeps fewer contexts (69 of the author's 80 unknown against 75). On step 17b z-ai/glm-5.4 is level with terra and Sonnet, which reopens whether 17b stays with the subscription. What is known: the figures of the afternoon (70 of 75 "unknown" right with Sonnet) came from a run through the subscription that cannot be repeated; through the interface with a fixed host Sonnet reads the text with 74 of 87 right and gpt-6.1-terra with 75 of 82, at a third of the price; as the model that refers, terra looks at more links and keeps fewer contexts. Claude's proposal of the afternoon (Sonnet for the text) does not stand.

The last question of the first list, A12, was closed on 2026-12-09 (below).

---

## Closed

Each entry says where the answer stands. "The author" means the author's answer of 2026-12-08.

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
