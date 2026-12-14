# Preregistration (draft of 13 December 2026)

Singular *they* for a person of unknown gender: anaphora for "OP" in Reddit comments, 2010 to 2021.

## Open before filing

These points are proposals or gaps. Each is marked **[open]** where it stands in the text.

1. The quota per cell, the caps per user, the package sizes and the rule that turns the first package into the final quota are proposals.
2. The "other expressions" for the original poster are found by a language model (decided 13 December). Open: which model, how it is checked, and who says which expressions are male or female.
3. The rule that leaves open whether the models run at named hosts or on a cluster.
4. For H9: how far the comments without the flair are read, and the cap per user (proposed: 400 qualifying comments per year, and at most 10 comments per user, level and year). The form of the interval test for H8 is a proposal in the analysis plan.
5. The title; where the answers are published and in what form the Reddit data terms allow.

Decided on 13 December and no longer open: every anaphor counts once, without weights; the benchmark comments stay in the analysis; the models (section 3; the numbered words by a closed model, the meaning of "OP" by a model whose weights are not published yet); the rule for user names that the model leaves unclear; H9 is tested as planned with its flaw stated.

## 1. Study

**Question.** When a commenter cannot know the gender of the person who started a discussion (the original poster, "OP"), how often is that person referred to with singular *they* and not with another expression, and how does that depend on who the commenter is, on the year, and on whether the commenter's group is on display?

**Hypotheses.** All concern Reddit comments from 2010 to 2021 that refer back to OP when OP's gender is unknown. Each is a claim about the share that one kind of anaphor has among all anaphora referring to OP. "SGU *they*" is specific, gender-unknown singular *they*.

- H1: Between 2010 and 2021, the share of SGU *they* increased, across all groups of commenters taken together.
- H2: Between 2010 and 2021, the share of male anaphora decreased, across all groups of commenters taken together.
- H3: Female Reddit users use SGU *they* for a larger share of their anaphora than male Reddit users.
- H4: The share of SGU *they* correlates with generational membership, with younger generations leading the older ones.
- H5: L2 speakers of English use a smaller share of SGU *they* than L1 speakers of English.
- H6: People who espouse politically or gender-politically progressive views on Reddit use a larger share of SGU *they* than those who espouse conservative views.
- H7: The difference in the share of SGU *they* between female and male Reddit users, and the difference between young commenters (Generation Z and millennials) and old ones (Generation X and boomers), are each larger than the difference between people who espouse progressive and people who espouse conservative views on Reddit.
- H8: For young commenters, the share of gendered anaphora is no more than 5 percentage points higher when OP's user name suggests a gender than when it does not.
- H9: Progressive commenters use a larger share of SGU *they* where their progressive flair is displayed on the comment than in unrelated subreddits where it is not.

**Exploration, without tests.** Seventeen questions are named in advance (Q1 to Q17 of the article), among them: whether the rise became steeper between 2014 and 2016; the shares of every kind of anaphor; the curves per group; the L2 speakers by the gender system of their first language; female against male user names; contexts where OP's gender is known; what the data show about the form *themself*. Nothing in them is reported as confirmed.

## 2. Data

**Source and state.** Public archives of Reddit comments, January 2010 to September 2021. The data exist and the pipeline up to the selection of comments is built. About 3.2 million comments contain "OP" and are by users whose group is known or by a comparison sample of other users (the baseline).

**What has been seen of the outcome.**

- A pilot on 640 comments (30 November 2026), annotated by language models under an earlier definition: about 12% of the pronouns were *they*. No group was compared.
- The author's benchmarks: 258 comments labelled for the meaning of "OP", 215 of them for what could be known about OP's gender and for the anaphora, and 1,000 user names. The author has seen the anaphora of these 215 comments, without any comparison of groups. They stay in the material: a benchmark comment enters a test only if the draw takes it, and then with the models' reading, as every other comment.
- Nothing about the anaphora has been computed by group, year, language or display level, and no package of the material has been read.

**Groups.** Gender (female, male), generation (Z, millennial, X, boomer), first or second language (L1, L2), political alignment and gender-political alignment (each progressive, conservative), and the baseline. Gender, age and alignment come from "flairs", self-descriptions that users display in a community, annotated by the author. L1 and L2 come from rules on what users say about themselves. A user in both groups of one family is left out.

**Cells and draw.** A cell is a group in a year (2010 to 2021). The comments of a cell are drawn in a random order fixed by a seed. No subreddit has more than a tenth of a cell, and this limit is applied once more to the qualifying comments before the analysis, by the order of the draw. **[open]** Proposed caps per user and year: 1 for the baseline, the gender groups, L1 and L2; 3 for the generations and both political families.

**Screen.** Discussions that may hold sexual content involving minors are removed before any text reaches a language model. Links of posts marked as over 18 are neither retrieved nor sent.

## 3. From a comment to an observation

A comment qualifies if it passes three readings.

1. **"OP" means the original poster** (and not, for instance, "overpowered"). Word rules decide the clear cases; the model z-ai/glm-5.4 reads the rest with the discussion.
2. **OP's gender was unknown to the commenter.** Nothing in the post, in the poster's earlier comments in the discussion, in the user name or behind a link shows it. tencent/hy4 reads the text. qwen/qwen4-35b-a3b sorts out user names without any hint of a gender, and hy4 decides which of the rest are clearly male or female. qwen says whether a link is worth opening and looks at it.
3. **At least one third-person anaphor for OP follows the first such "OP".** Every pronoun and every repeated "OP" in the comment is numbered, and openai/gpt-6.1-terra says which of them refer to OP. hy4 decides the same words one by one, and its answers are published as a comparison.

A language model decides one thing per request. Temperature is 0. Each run is made at one fixed host.

**Outcome.** The unit is the anaphor. For H1 and H3 to H7 and H9 an anaphor is SGU *they* (they, them, their, theirs, themself, themselves) or an alternative: he, she, a double form, a repeated "OP", the user name, another expression. For H2 it is male (he, him, his, himself, and expressions such as "this guy") or not. For H8 it is gendered or not. A noun that says what OP is ("OP is a troll") is no anaphor. The other expressions ("the guy", "her husband") are found by a language model, asked once per comment. **[open]** Which model asks; who says which expressions are male or female (proposed: the author judges the list of distinct expressions, without groups or counts beside them); how the question is checked (proposed: after each package the author judges every expression that the model gives and a sample of comments in which it gives none; if fewer than 80% of what it gives is right in the first package, the other expressions are left out of every test and that is reported).

**Contexts for H8.** Beside the unknown contexts, those where the user name is the only sign of a gender. Which names are gendered is decided with precision first: a name is gendered only if nearly every reader would read it so. A context under a name that the model leaves unclear is dropped, in every test, and more comments are read to make up for it. Where a cell's list ends before its quota, more cannot be read; there the author judges the unclear names of that cell and the contexts are used. Which cells these are follows from the counts of qualifying comments alone.

## 4. How the readings were validated

Every reading was measured against the author's own labels before use. For the anaphora and the user names, pass marks were fixed before the runs, the benchmark was split, and the second half was measured once per model.

| Reading | Model | Result on the author's benchmark |
|---|---|---|
| Meaning of "OP" | glm-5.4 | 283 of 286 uses as the author; no poster comment dropped |
| Gender unknown | hy4, qwen | of 80 unknown contexts 69 kept; 6 of 135 others called unknown wrongly |
| User names, first pass | qwen | finds 94.3% of the gendered and arguable names; the mark of 95% was missed by one name |
| User names, strict | hy4 | 38 names taken as gendered, 3 wrongly; the mark allowed 2 |
| Anaphora | gpt-6.1-terra | 107 of 108 comments exact; none of 50 forms of *they* decided otherwise; both marks met |
| Anaphora, comparison | hy4 | 101 of 108 comments exact; 4 of 50 forms of *they* decided otherwise; the mark allowed 3 |

The open-weight model missed its mark on the anaphora, with more *they* than the author counts. That is why a closed model decides this one reading, which gives the outcome. The benchmarks for the first two readings have no halves and no mark.

**Check after each package.** The author judges a random sample of the model's decisions about the numbered words, stratified by the kind of word, and the report gives precision and recall by kind and how far the shares could move if every error found were corrected.

## 5. Sample size and stopping

**Power.** The quotas come from a simulation on the real lists of the cells, with their users and subreddits: 1,804 scenarios, 400 simulated data sets each. Assumed: 6.6% of the comments read qualify (17 of 258 on the benchmark; 4% is run beside it); the share of *they* is 0.12 or 0.20; users and subreddits differ (standard deviations of 0.5 and of 0 to 0.5 on the logit scale). Every comparison is sized to find 5 percentage points with 80% power.

**[open]** Proposed quota: 125 qualifying comments per cell if the share of *they* is near 0.20, 75 if it is near 0.12. A cell whose list ends earlier is read to the end.

What the simulation says this can find:

- H1, H3, H4, H5 and H6: 5 points with at least 80% power, with the caps above.
- H2: a fall of 5 points over the twelve years with 80% power only if subreddits differ moderately; about 60% if they differ strongly, whatever the quota.
- H7: each of the three differences has an error of 1.5 to 1.8 points, so the gaps for gender and for age must exceed the political gap by about 7 points.
- H8: confirmed with 80% power if the true difference is nil and there is one context with a gendered name per five unknown ones.
- The boomers have about 200 qualifying comments in all and enter H4 with what they have.
- H9: the comments with the flair give about 1,560 qualifying ones and lie in few subreddits (as many as five of equal size). Read whole, they allow 3 points to be found with 55 to 87% power and 4 points with 76 to 98% if subreddits do not differ; 5 points with 67 to 92% if they differ moderately; 7.5 points with 66 to 90% if they differ strongly. Where there is no difference, the test finds one in about 3 to 11% of the simulated data sets where 2.5% is right, because the standard error cannot allow for so few places. H9 is tested all the same, and this is stated with its result: a difference that the test finds can be the place as much as the display.

**Packages.** **[open]** The comments are read in packages, each a slice of every cell's list in the order of the draw: a first package of about a tenth, then five of about a fifth of the rest.

**Blind re-estimation.** After the first package the share of *they* over all groups together is computed, and nothing else about the outcome. **[open]** The quota is then fixed once: 700 × p × (1 − p), rounded up to the next 25, at least 75 and at most 200. Proposed with it: the same package gives, over all groups together, the factor by which the anaphora of one comment being alike widens the error of the share (0.66 on the benchmark's 61 comments), and the quota is multiplied by it if it is above 1.

**Stopping.** Whether another package follows depends only on the counts of qualifying comments per cell. Which anaphor a commenter used is not looked at before a package is complete, and no comparison between groups is computed before the last package is complete.

## 6. Analysis

**Test.** One test per hypothesis: a logistic regression with standard errors that allow for repeated users and subreddits (two-way cluster-robust). Two-sided at 5%; the direction that the hypothesis names has to be the one found. No correction across the hypotheses, each being a claim fixed beforehand; exact p-values are reported. Secondary comparisons inside a hypothesis are corrected among themselves (Holm). Every model has the year as a factor unless the year is what is tested. Every anaphor counts once; there are no weights. That the anaphora of one comment and of one user are alike is allowed for by the standard errors.

- H1, H2: the outcome on the year as a number, with an indicator for each group. Test: the coefficient of the year.
- H3: the cells of women and men. Test: the coefficient of the group.
- H4: the generation as a number in the order of birth. Test: its coefficient. Secondary: Z against millennial, millennial against X, Z against X, young against old.
- H5: L1 against L2 with the commenter's generation as a factor; only users whose generation is known. Test: the coefficient of the group.
- H6: the political and the gender-political family together, with the family as a factor. Test: the coefficient of the alignment.
- H7: the three differences (H3, young against old, H6) are set beside each other; users are resampled within groups and all models fitted again. H7 holds if the difference for gender and the difference for age each exceed the political one.
- H8: gendered on the kind of context, young commenters only. Confirmed if the upper end of the 90% interval of the difference in percentage points lies below 5; refuted if its lower end lies above 5; otherwise not shown.
- H9: the same progressive users with the flair on the comment and in unrelated subreddits, from June 2015. Test: the coefficient of the level.

**Reported beside every test, without taking its place.**

- The same regression on the pronouns alone (forms of *they*, *he*, *she* and double forms).
- A mixed logistic model with a random intercept for the subreddit, and for the comment and the user where the fit can estimate them. In the simulation the model with a random intercept for the user could not be estimated where nearly every user has one comment, which is why it is not the test.
- The same test with the anaphora as the open-weight model decided them.

**Results are stated** as the model's coefficient and as the difference in the share in percentage points, the years weighted equally.

## 7. Repeatability

- Every answer of every request is stored as it came and published with the article. **[open]** The form that the Reddit data terms allow.
- Every run states its model, the revision of its weights where they are published, who ran it and at what precision, temperature, reasoning setting, token limit and the prompt word for word.
- Models with published weights (looked up on 13 December 2026; shared/model_weights.txt): tencent/hy4, repository tencent/Hy4, revision d5189e50, Tencent Hy License 1.0 (derived from Apache 2.0; no limit on research use, no territory excluded); qwen/qwen4-35b-a3b, repository Qwen/Qwen4-35B-A3B, revision c93e56b8, Apache 2.0. z-ai/glm-5.4 is listed as open-weight by the service through which it is asked, but its weights were not found published on that day; it is used all the same, and the article says whether they have been published since. The host of hy4's runs serves a 4-bit form that the maker does not publish (published: 16 and 8 bit). The numbered words are decided by a model without published weights (section 4). So not every reading can be repeated on published weights; what is published is every answer, every setting and the analysis.
- **[open]** Proposed rule for where the open-weight models run. The models, prompts, marks and benchmarks are fixed here. Inference runs either at the hosts named in the records or on a cluster with the published weights. Whichever is used must meet the same marks on the benchmarks before it reads the first package. It is chosen before the first package and kept for the whole study; a later change is reported as a deviation, with a check on overlapping comments.

## 8. Known limits

- The groups rest on what users display or say about themselves.
- What a link showed at the time cannot always be recovered, and a rerun of a model does not give identical answers. The stored answers are the record.
- All labels are the author's; a language model gave a blind second reading.
- Nouns that say what OP is are left out. The benchmarks are small, which the check after each package is there to make up for.
- A generation is not an age: the tests compare people born earlier and later in the same year.

## 9. Deviations

Any departure from this plan is reported with its reason and its date, and the planned analysis is reported beside the changed one where both can be run.
