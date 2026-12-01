# shadow_moses
Development of the first Metal Gears in my PhD project

The repository holds the data pipeline of a study on how Reddit commenters refer back to "OP" (the original poster of a thread) with pronouns and other anaphora, from January 2010 to September 2021, and how that differs between groups of speakers: by age, gender, political and gender-political stance (taken from the flairs users show beside their name), and by whether English is their first language.

## Where the documentation is
- `0-assets/main_study/decisions_taken.txt`: the decisions that concern the study as a whole, in the order in which they were taken, with an index of the later decisions at its end.
- `0-assets/main_study/<phase>/<step>/notes.txt`: one per step. What the step is for, what it reads and writes, how to run it, the decisions with their dates, and the figures of the last run. Step 8 keeps its notes in `3-discussion-threads/08-full-contexts/explanation.txt` and `3-discussion-threads/08-full-contexts/programmatic/notes.txt`.
- `summary.txt` (steps 10 to 14; step 12 also `summary_all.txt`): the figures of the last run, written by the scripts.
- Every script starts with a description of its inputs, outputs and command.

## Setup
- Python 3.11 to 3.14 and Poetry: `poetry install` in the repository root (`poetry.lock` is tracked).
- Run every script from the repository root as `poetry run python 0-assets/main_study/<phase>/<step>/<script>.py`. The scripts find their own files relative to their location and the folders of other steps through `0-assets/main_study/shared/steps.py`, the one place that says where each step is.
- Tests: `poetry run python -m unittest discover -s tests` (about a second; they need none of the large data).
- Of the dependencies, `pandas` and `matplotlib` are used only by the preliminary study in `0-assets/preliminary_study/`; `spacy` and its model `en-core-web-trf` by the preliminary study and by one comparison of step 16's pilot (`score.py senses`); `openai` is the client with which that pilot reaches OpenRouter (key in the environment variable `OPENROUTER_SHADOWMOSES_KEY`).

## Data that the repository does not produce
- The Reddit comment and submission dumps, and the tool otacon that extracts from them (a separate repository). Step 1 is such an extraction; step 8 has a second one for the texts of the discussions.
- An index of the subreddits by comment id, built with otacon outside this repository (step 8 reads it from `/Volumes/rdisk2`; described in `3-discussion-threads/08-full-contexts/programmatic/forest_recon_index.md`).
- The comment histories of the 735,803 users of `2-speakers/07-unique-usernames-and-subreddits/unique_usernames.txt` (416 files, 3.07 billion comments and submissions) on two external disks: `/Volumes/Limbo/reddit-OPsayerhistories` (2005-06 to 2021-05) and `/Volumes/dissertationhorse/OP_sayer_histories` (2021-06 to 2022-12). Steps 9, 11 and 12 read them; the paths are set in `2-speakers/09-native-speakers/scan_histories.py`.
- The annotation done by hand, which is tracked: `03a-grouping/grouped_flairs.xlsx`, `05-overlap-audit/overlap_audit.xlsx`, `10-discussion-users/new_flairs.xlsx` and `late_flairs.xlsx` (all in `2-speakers/`), and the `annotation/` folders of steps 9, 11, 12, 14, 15 and 16.

Large files that the steps write are not tracked (`.gitignore` lists them per step); each is written by the script that its step's notes name.

## The steps
The pipeline is in `0-assets/main_study/`. The folders of the steps are grouped by the kind of work they do:

```
0-assets/main_study/
  decisions_taken.txt, open_questions.md
  1-raw/                   01                      the extraction as it came
  2-speakers/              02 to 07, 09 to 13      who the speakers are: cleaning, groups, first language, statements
  3-discussion-threads/    08                      the data in a new structure: one discussion around every comment
  4-item-selection/        14, 15                  which comments count, by what they say (from here on the content, not the context)
  5-annotation/            16                      the anaphora
  6-analysis/                                      empty so far
  shared/, optional/                               code that several steps use; compressing the largest files
```

A step keeps its number for good. The numbers say in which order the steps were built, not in which phase they are. The order in which they run is the order of the list below: step 5 runs between 3a and 3b, and step 8 (phase 3) runs before steps 9 to 13 (phase 2), which read the discussions.

Until 2026-12-01 the steps lay in `0-assets/raw_data/main/<step>/` and the preliminary study in `0-assets/raw_data/preliminary/`. Logs, the briefs of the annotators and the records of past commands (also those in the otacon repository) name these old paths; they were left as they were written. A path `raw_data/main/NN-name/...` is now `main_study/<phase>/NN-name/...`.

1. `01-extraction_stage`: every Reddit comment that contains the word "OP" in capitals (otacon; external).
2. `02-filtering` (`filtering.py`): duplicates, bots by name, user pages and everything outside 2010-01 to 2021-09 removed (53,006,559 comments remain).
3. `03a-grouping` (`grouping.py`): the groups, from lists of subreddits and the annotated flairs.
4. `05-overlap-audit` (`derive_age_decisions.py`, `apply_decisions.py`; `overlap_audit.py` as the check): users whose flairs put them in groups that cannot both be true, decided one by one.
5. `03b-age-grouping` (`deduce_birthyear.py`, `group_by_generation.py`, `group_by_age.py`): birth years from age flairs; generations and young/old.
6. `04-cross-subreddit-data` (`cross_subreddit.py`): all other "OP" comments of the group users, from any subreddit.
7. `06-baseline-reduction` (`baseline_reduction.py`): a sample of 1,000,000 comments by everyone else, the baseline.
8. `07-unique-usernames-and-subreddits` (`extract_unique_entities.py`): the lists of users, subreddits and comments that the index and the histories were built from.
9. `08-full-contexts`: the discussion around every study comment (post, comments above, replies), as one readable text each. Also the bot filter.
10. `09-native-speakers`: for each user, whether English is their first language, by rules on what they say about themselves in their histories.
11. `10-discussion-users` (`discussion_users.py`): further users from flairs elsewhere in the discussions, and the final table of the groups, `data/user_groups.parquet`. Later steps take the groups from this table.
12. `11-pre-2012-history-check`: a check of the users whom only a rule for the years before flairs existed had put in a group. Its result is not added to the groups.
13. `12-statement-layer`: age and gender from what users say about themselves, as a layer beside the flair groups (`data/all/statement_layer.parquet`).
14. `13-display-test` (`find_display_discussions.py`): the comments and discussions for the test of whether a user refers to OP differently where their flair shows who they are.
15. `14-op-meaning`: the comments with "OP" by the users of the groups and their numbers per group and month; the sample in which the author says what each "OP" means, as the benchmark for the filter that takes out the "OP" that are not the original poster. The filter has not been built.
16. `15-op-knowledge`: what a commenter could know about the gender of OP when writing. So far only the workbook for the author's benchmark (`knowledge_benchmark.py`).
17. `16-anaphora-annotation`: the anaphora for OP. So far the workbook for the author's benchmark (`anaphora_benchmark.py`), and a pilot of 2026-11-30, made before the study's definition of anaphora was fixed (a reference sample annotated by Claude, language models and rules measured against it, a plan of yield and cost). The annotation of the material has not been run.

Beside the steps: `optional/` (compressing the largest files in place; no step depends on it), `shared/` (`large_files.py`, reading those files in either form; `steps.py`, where each step is), `0-assets/preliminary_study/` (the preliminary study: three years of sampled comments annotated with a language model), `1-article_src/` (the article).

## What cannot be reproduced from the repository alone
The extractions that need the dumps, the index and the history disks; the annotation by hand (kept in the tracked workbooks and `annotation/` folders); the samples for checking, which were drawn from the data as they were at the time (the key files are the record); and the figures that the notes mark as checked by hand.

## To Do:
- add LLM output to column
