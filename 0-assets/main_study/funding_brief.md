# Funding brief: singular "they" for a person of unknown gender on Reddit, 2010 to 2021

State of 13 December 2026. Written for a reader who searches for funding bodies. All cost figures are preliminary as of this date.

## Summary

One author is preparing a corpus-linguistic study of how Reddit commenters refer in the third person to "OP" (the original poster, the person who started a discussion): with singular "they", with "he" or "she", by repeating "OP", or with another expression. The data run from January 2010 to September 2021. The study is to be preregistered before any result is looked at.

Funding is sought for the processing of Reddit comments by language models: about 850 to 1,940 US dollars for the part costed so far, and about 1,050 to 2,350 with hypothesis 9. That is small by the standards of research grants, so small-grant schemes, open-science funds and compute or API credit programmes fit better than project grants.

## Field and keywords

Linguistics: sociolinguistics, corpus linguistics, language variation and change. Adjacent: computational social science, computer-mediated communication, research methods (annotation with language models, open science).

Keywords: singular they; gender-neutral pronouns; gender-fair language; anaphora; language and gender; language change; English as a second language; identity display online; Reddit; social-media corpus; annotation with large language models; preregistration; reproducibility; open-weight language models.

## Research question and why it matters

When a commenter cannot know the original poster's gender, how often is the poster referred to as "they" and not with a gendered or other expression? And how does that share depend on who the commenter is, on the year, and on whether the commenter's group membership is on display?

Nine hypotheses are fixed in advance. The share of "they" rose from 2010 to 2021 and the share of male expressions fell (1, 2). Women use "they" more than men (3), younger generations more than older ones (4), first-language speakers of English more than second-language speakers (5), users with progressive views more than users with conservative views (6); the gaps for gender and for age are each larger than the political one (7). For young commenters, a poster's user name that suggests a gender raises the share of gendered expressions by no more than 5 percentage points (8), which tests a claim made in the literature without data. Progressive users use "they" more where their political self-label is shown on the comment than where it is not (9). Sixteen further questions are named in advance as exploration, without tests.

Why it matters: according to the project's literature notes, which the author still has to check against the sources, earlier studies measured generic uses of singular "they" ("a student ... they") in essays, surveys and elicitation tasks; the use for one specific person of unknown gender is named there but not measured. Reddit offers this case in unmonitored writing over eleven years. The article's introduction is not written yet, so no further statement of impact is given here.

## Data and method

- Source: public archives of Reddit comments. After cleaning, 53.0 million comments of the period contain "OP"; about 3.2 million of them are by users whose group is known or by a comparison sample of other users.
- Groups come from "flairs", short self-descriptions that users display beside their name in a community (a "subreddit"), annotated by hand by the author for gender, age and political leaning (for age, an AI model turned the author's marks into birth years, and the author checked a part). First or second language comes from rules on what users say about themselves, tested twice against the author's annotation.
- A language model reads each sampled comment in its discussion, in up to three steps: whether "OP" means the original poster (and not, for example, "overpowered"); what the commenter could know about the poster's gender from the post, the poster's earlier comments and the user name; which words refer to the poster. Only comments where no gender was visible enter the main analysis.
- Analysis: logistic regression with standard errors that allow for repeated users and subreddits (a mixed model is reported beside it); one test per hypothesis, fixed in advance, at the 5% level without a correction across hypotheses; exact p-values are reported.

## What makes the study checkable

- Preregistration before the first batch of data is drawn (author's deadline: 15 December 2026).
- No stopping that depends on results. Comments are processed in batches ("packages") in a fixed random order. Whether another package follows depends only on counts fixed beforehand. Which expression a commenter used stays unread until a package is complete.
- The sample size comes from a power simulation on the real lists of users and subreddits. The time trend and each comparison between groups are sized to find a difference of 5 percentage points with 80% power. Stated exceptions: hypothesis 7 is likely to be confirmed only if the gaps differ by about 7 points; hypothesis 9 looks for 2 to 3 points, of which 2 is out of reach and 3 at best just within reach.
- Every automated judgement is measured against the author's own hand annotation before use: 258 comments for the meaning of "OP", 215 for what could be known and for the referring words, 1,000 user names. For the referring words and the user names, pass marks were fixed before the runs and a held-out half of the benchmark was measured once. The other two benchmarks have no halves and no pass mark; there the best models matched the author on 282 to 283 of 286 uses of "OP", and 91 to 92% of the comments they called "gender unknown" were so for the author.
- Missed marks are recorded as missed. On the held-out half for the referring words, a closed model met both marks (107 of 108 comments exact; none of 50 forms of "they" decided differently); the open-weight model matched 101 of 108 (mark of 90% met) but decided 4 forms of "they" differently (at most 3 allowed). The first filter for gendered user names found 94.3% of the names it should find (mark: 95%). Of the 38 user names that the open-weight model then took as gendered, 3 were not so for the author (at most 2 allowed); the closed model had 2 of 46.
- Reproducibility. All code is in one repository with 26 files of automated tests. Every model answer is to be stored and published with the article, with the full settings of each run (decision of 12 December 2026). The reading is done by open-weight models, that is, models whose trained parameters are published so that others can run them (decision of 13 December 2026). One exception, decided the same day after the missed mark above: the referring words, which give the outcome itself, are decided by the closed model that met its marks, and the open-weight model is run on the same comments and published beside it as a comparison. The open-weight model's narrow miss on user names is accepted and stated. Checked on 13 December 2026: of the three open-weight models, two have their parameters published under licences that allow research use everywhere (Apache 2.0 and a licence derived from it); for the third, which does the first reading step, the published parameters could not be found although its provider lists it as open-weight; the author keeps it, expecting publication, and the study's stated aim is that every answer, setting and analysis is open, not that every step can be rerun on published parameters.
- Safeguards. No single user or subreddit may dominate: at most 1 comment per user and year in the comparison sample (the cap for the other groups is set with the sample sizes) and at most 10% of any group-and-year cell from one subreddit. A screen removes discussions that may hold sexual content involving minors before any text is sent to a model. Questionable data is dropped, and each drop is documented.

## Limitations stated by the project

- The groups rest on what users display about themselves; flair users may differ from other users.
- The conservative groups and the baby-boomer generation are small; the latter is enough only for a difference of about 10 points.
- What a link in a post (an image, a video) showed at the time often cannot be reconstructed, and a rerun of a language model does not give identical answers even with fixed settings. The stored answers are the record.
- All hand annotation is by one person, with a second, blind reading by an AI model. The benchmarks are small, so the author checks a random sample of the model's decisions by hand after each package.

## State of work and timeline

- Built by 13 December 2026: the data pipeline up to the selection of comments, the groups, the benchmarks, the analysis plan and the power simulation. The language models have been run on the benchmarks only. No package has been drawn and nothing about the outcome has been computed.
- By 15 December 2026: preregistration. Then the first package, a blind re-estimation of the overall share of "they" (all groups together) that fixes the final sample size, the remaining packages and the analysis.
- Processing is to be finished by the end of February 2027; the author allows two more months.
- Date and venue of publication: not stated.

## Cost and amount sought

The figures come from the power simulation and from measured prices of test runs. They are ranges because the amount of data is settled only after the first package.

What is paid for: processing of Reddit comments by language models, up to three reading steps per comment. Nothing else has been costed. With the models as decided on 13 December 2026, the price is about 3.50 US dollars per 1,000 comments read, from the prices measured in test runs; three fifths of it is the first reading step. The comment counts below include up to a quarter more reading, which a decision of 13 December 2026 brings: contexts under a user name whose gender reading is unclear are dropped, not judged by hand.

| Case | Comments to be read, all groups | Processing cost | With a reserve of 15% |
|---|---|---|---|
| "they" is about 12% of the referring expressions | up to about 211,000 | about 740 USD | about 850 USD |
| "they" is about 20% (central case) | up to about 326,000 | about 1,140 USD | about 1,310 USD |
| about 20%, and fewer comments qualify for the analysis (4% instead of the measured 6.6%) | up to about 481,000 | about 1,690 USD | about 1,940 USD |

Which case applies is settled by the blind re-estimation after the first package. The reserve is for requests that have to be asked again and for prices that move. With the closed models that were tested first, the same reading would cost about 5.30 to 5.80 US dollars per 1,000 comments, up to about 2,800 US dollars. The comparison of display levels (hypothesis 9) was sized on 13 December 2026: it reads about 45,000 to 104,000 further comments, about 160 to 360 US dollars (185 to 415 with the reserve).

Amount sought for the costed part: about 850 to 1,940 US dollars, and about 1,050 to 2,350 with hypothesis 9. By the standards of research grants this is a small sum. The sum falls if part of the reading runs on university computers at no charge: the smallest of the three open-weight models can run there, which saves about a tenth with the models as they are assigned now and up to about three quarters if that model also takes the first reading step, where it measured weaker; this is undecided.

Not yet estimated, and on top of the above:

- reading the comments under a post whose author's user name suggests a gender (hypothesis 8): roughly 65 US dollars more in the central case;
- the author's own working time (hand annotation and checks);
- running the open-weight models on a computing cluster instead of paying a hosting service, which is undecided;
- publication costs: most likely covered by institution.

Spent so far: about 44 US dollars on testing, from a test budget of 60.

## Also not yet known

- In what form the stored model answers may be published under the terms of the Reddit data: not checked yet.
- Whether an ethics review or a data-management plan exists: ethics review not necessary to my knowledge. A data-management plan is not formulated yet but will be.

## To be filled in by the author

- Institutional affiliation and country: University of Zurich, Switzerland. Doing a PhD without employment under supervision of Prof. Dr. Marianne Hundt.
- Career stage: Last year of PhD.
- Applying alone or through an institution: I can do both.
- Deadline for the funding, if any: As soon as possible but no deadline.
- Is in-kind support (compute time, API credits) as welcome as money? Yes.
