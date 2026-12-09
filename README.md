# shadow_moses
Development of the first Metal Gears in my PhD project

The repository holds the data pipeline of a study on how Reddit commenters refer back to "OP" (the original poster of a thread) with pronouns and other anaphora, from January 2010 to September 2021, and how that differs between groups of speakers: by age, gender, political and gender-political stance (taken from the flairs users show beside their name), and by whether English is their first language.

## Where the documentation is
- `0-assets/main_study/decisions_taken.txt`: the decisions that concern the study as a whole, in the order in which they were taken, with an index of the later decisions at its end.
- `0-assets/main_study/<phase>/<step>/notes.txt`: one per step. What the step is for, what it reads and writes, how to run it, the decisions with their dates, and the figures of the last run.
- `summary.txt` (steps 9 to 12 and 15; step 11 also `summary_all.txt`): the figures of the last run, written by the scripts.
- Every script starts with a description of its inputs, outputs and command.

## Setup
- Python 3.11 to 3.14 and Poetry: `poetry install` in the repository root (`poetry.lock` is tracked).
- Run every script from the repository root as `poetry run python 0-assets/main_study/<phase>/<step>/<script>.py`. The scripts find their own files relative to their location and the folders of other steps through `0-assets/main_study/shared/steps.py`, the one place that says where each step is.
- Tests: `poetry run python -m unittest discover -s tests` (about a second; they need none of the large data).
- Of the dependencies, `pandas` and `matplotlib` are used only by the preliminary study in `0-assets/preliminary_study/`; `spacy` and its model `en-core-web-trf` by the preliminary study and by one comparison of step 19's pilot (`score.py senses`); `openai` is the client with which that pilot and step 15 reach OpenRouter (key in the environment variable `OPENROUTER_SHADOWMOSES_KEY`) and step 14 reaches OpenAI's moderation endpoint (`OPENAI_API_KEY`); `fast-langdetect` and `lingua-language-detector` are the two language detectors of step 15.

## Data that the repository does not produce
- The Reddit comment and submission dumps, and the tool otacon that extracts from them (a separate repository). Step 1 is such an extraction; step 13 has a second one for the texts of the discussions.
- An index of the subreddits by comment id, built with otacon outside this repository (step 13 reads it from `/Volumes/rdisk2`; described in `C-discussion-threads/13-trees-rebuild/forest_recon_index.md`).
- The comment histories of the 735,803 users of `B-speakers/07-unique-usernames-and-subreddits/unique_usernames.txt` (416 files, 3.07 billion comments and submissions) on two external disks: `/Volumes/Limbo/reddit-OPsayerhistories` (2005-06 to 2021-05) and `/Volumes/dissertationhorse/OP_sayer_histories` (2021-06 to 2022-12). Steps 8, 10 and 11 read them; the paths are set in `B-speakers/08-native-speakers/scan_histories.py`.
- The annotation done by hand, which is tracked: `03a-grouping/grouped_flairs.xlsx`, `05-overlap-audit/overlap_audit.xlsx`, `09-discussion-users/new_flairs.xlsx` and `late_flairs.xlsx` (all in `B-speakers/`), and the `annotation/` folders of steps 8, 10, 11, 17, 18 and 19.

Large files that the steps write are not tracked (`.gitignore` lists them per step); each is written by the script that its step's notes name.

## The steps
The pipeline is in `0-assets/main_study/`. The folders of the steps are grouped by the kind of work they do:

```
0-assets/main_study/
  decisions_taken.txt, open_questions.md
  A-raw/                   01                      the extraction as it came
  B-speakers/              02 to 12                who the speakers are: cleaning, groups, first language, statements
  C-discussion-threads/    13                      the data in a new structure: one discussion around every comment
  D-item-selection/        14 to 18                which comments count, by what they say (from here on the content, not the context)
  E-annotation/            19                      the anaphora
  F-analysis/                                      the analysis per hypothesis, as a proposal (analysis_plan.txt); nothing is run
  G-Visualization/                                 the figures of the article, made once the processing is through (no live dashboard: decisions_taken.txt, 2026-12-04); empty so far
  shared/, optional/                               code that several steps use; compressing the largest files
```

The numbers of the steps follow the phases. They are not the order in which the steps run; that is the order of the list below: step 5 runs between 3a and 3b, and step 13 (the discussions) runs after step 7 and before step 9, since steps 9, 11 and 12 read the discussions.

Until 2026-12-01 the repository was laid out and numbered differently, and whatever was written before keeps the old names: commit messages, logs, the briefs of the annotators and the records of past commands (also those in the otacon repository).
- The steps lay in `0-assets/raw_data/main/<step>/` and the preliminary study in `0-assets/raw_data/preliminary/`. A path `raw_data/main/NN-name/...` is now `main_study/<phase>/NN-name/...`. (In one commit, feb0492, the phase folders had the digits 1 to 6 instead of the letters A to F.)
- Six steps had other numbers. Old to new: 8 (`08-full-contexts`, with its files in a subfolder `programmatic`) is 13 (`13-trees-rebuild`); 9 is 8; 10 is 9; 11 is 10; 12 is 11; 13 is 12. The notes and scripts use the new numbers throughout, also where they report earlier work.
- Twice a step was put in at number 14, and the steps from there on moved up by one each time: on 2026-12-01 the step for the language of the comments (commits up to 78b3783 have the numbers before that), and on 2026-12-02 a screen for content that must not be sent to language models (commits up to dd25eaf have the numbers before that). The steps that are 17, 18 and 19 now (the meaning of "OP", the knowledge about OP, the anaphora) were 14, 15 and 16 at first and 15, 16 and 17 in between; the language step was 14 for a day.
- On 2026-12-05 the drawing of the packages was put in as step 16, and those three steps moved up once more, from 16, 17 and 18 to 17, 18 and 19 (commits up to 2fc3d8f have the numbers before that). The two parts of the step for the meaning of "OP" were 16a and 16b and are 17a and 17b.

1. `01-extraction_stage`: every Reddit comment that contains the word "OP" in capitals (otacon; external).
2. `02-filtering` (`filtering.py`): duplicates, bots by name, user pages and everything outside 2010-01 to 2021-09 removed (53,006,559 comments remain).
3. `03a-grouping` (`grouping.py`): the groups, from lists of subreddits and the annotated flairs.
4. `05-overlap-audit` (`derive_age_decisions.py`, `apply_decisions.py`; `overlap_audit.py` as the check): users whose flairs put them in groups that cannot both be true, decided one by one.
5. `03b-age-grouping` (`deduce_birthyear.py`, `group_by_generation.py`, `group_by_age.py`): birth years from age flairs; generations and young/old.
6. `04-cross-subreddit-data` (`cross_subreddit.py`): all other "OP" comments of the group users, from any subreddit.
7. `06-baseline-reduction` (`baseline_reduction.py`): a sample of 1,000,000 comments by everyone else, the baseline.
8. `07-unique-usernames-and-subreddits` (`extract_unique_entities.py`): the lists of users, subreddits and comments that the index and the histories were built from.
9. `13-trees-rebuild`: the discussion around every study comment (post, comments above, replies), as one readable text each. Also the bot filter.
10. `08-native-speakers`: for each user, whether English is their first language, by rules on what they say about themselves in their histories.
11. `09-discussion-users` (`discussion_users.py`): further users from flairs elsewhere in the discussions, and the final table of the groups, `data/user_groups.parquet`. Later steps take the groups from this table.
12. `10-pre-2012-history-check`: a check of the users whom only a rule for the years before flairs existed had put in a group. Its result is not added to the groups.
13. `11-statement-layer`: age and gender from what users say about themselves, as a layer beside the flair groups (`data/all/statement_layer.parquet`).
14. `12-display-test` (`find_display_discussions.py`): the comments and discussions for the test of whether a user refers to OP differently where their flair shows who they are.
15. `14-moderation-filter` (`comments_with_op.py`, `local_screen.py`, `moderation.py`, `screened_comments.py`): the comments with "OP" by the users of the groups, and a screen that takes out the discussions which may hold sexual content involving minors, before anything is sent to a language model: patterns on this machine first, then OpenAI's moderation endpoint for the candidates.
16. `15-language-filter` (`detect_language.py`, `review_language.py`, `target_comments.py`): the comments that are not in English are taken out (two language detectors name candidates, a language model decides, measured against the author's annotation in `language_benchmark.py`); what remains are the target comments, with their numbers per group and month. The run of the language model over the material has not been done, so no comment has been taken out for its language yet.
17. `16-packages`: the comments that go on to be read by a language model, drawn in packages with caps per user and per subreddit; how many are needed follows from a power calculation. So far the plan (`notes.txt`), counts of what the caps leave (`cap_counts.py`), the script that makes the lists of the cells and draws the packages (`draw_packages.py`, with the values in `design.py`) and the one that counts what is left after each step (`package_counts.py`); no package is drawn.
18. `17-op-meaning`: the sample in which the author says what each "OP" means, as the benchmark for the filter that takes out the "OP" that are not the original poster, and rules that decide the clear cases. The step is split: 17a, the rules on the comment alone; 17b, a language model with the discussion, tried with five models on the benchmark (`op_meaning_models.py`, `benchmark_models.txt`). No model is chosen and the filter has not been run.
19. `18-op-knowledge`: what a commenter could know about the gender of OP when writing. The benchmark is labelled by the author (`annotate_knowledge.py`, `annotation/op_knowledge_labels.tsv`), four ways of deciding the question with rules and language models were tested against it (`op_knowledge_models.py`; `op_knowledge_links.py` for a model that looks at the links of a post; `benchmark_models.txt`), and the method is decided (`notes.txt`): the text decides, and a post's link is looked at only where the text shows nothing and a text-only model says that looking may help. Which models read it is not decided, and the step has not been run on the material.
20. `19-anaphora-annotation`: the anaphora for OP. So far the page on which the author marks the benchmark (`annotate_anaphora.py`; the words that can be clicked are found by `anaphora_benchmark.py`), and a pilot of 2026-11-30, made before the study's definition of anaphora was fixed (a reference sample annotated by Claude, language models and rules measured against it, a plan of yield and cost). The annotation of the material has not been run.

Beside the steps: `optional/` (compressing the largest files in place; no step depends on it), `shared/` (`large_files.py`, reading those files in either form; `steps.py`, where each step is; `workbooks.py`, the workbooks for the author's annotation; `annotate.py` with `annotate.html`, the local page on which the author annotates; `openrouter.py`, asking a language model through OpenRouter, through one fixed host where a run names it; `claude_code.py`, asking a Claude model through the Claude Code command line on the author's subscription), `0-assets/preliminary_study/` (the preliminary study: three years of sampled comments annotated with a language model), `1-article_src/` (the article).

## What cannot be reproduced from the repository alone
The extractions that need the dumps, the index and the history disks; the annotation by hand (kept in the tracked workbooks and `annotation/` folders); the samples for checking, which were drawn from the data as they were at the time (the key files are the record); and the figures that the notes mark as checked by hand.
