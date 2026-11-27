# Limitations

RubricGuard is a static, rule-based auditor. These are its known limits as of v0.1.0.

## What it has not been validated on

- **No measured precision or recall.** The rules were developed against unit-test cases
  and the five illustrative [examples](../examples/README.md). They have not been
  evaluated on a labelled set of real-world rubrics, so there is no evidence yet about
  false-alarm or miss rates in practice.
- **The examples are illustrative,** and their JUnit files are hand-written fixtures,
  not results of real test runs.
- **CI has not run yet.** The GitHub Actions workflow exists, but this repository had
  not been pushed when v0.1.0 was written, so only local results exist (Linux,
  Python 3.13).

## Language and text analysis

- **English only.** Normative wording, vague terms, antonyms and the stemmer are all
  English.
- **Lexical, not semantic.** Matching uses stemmed word overlap. Paraphrases with no
  shared words are missed (for example, "respond" and "response" stem differently), and
  unrelated statements that share words can match. Confidence levels reflect this.
- **Polarity is approximate.** Each negator flips polarity once, so double negatives and
  scoped negation ("rejects requests that are not signed") can be misread. The antonym
  list is deliberately small.
- **Numeric parsing is narrow.** It understands a comparator followed by a number and
  unit. It does not understand ranges ("between 1 and 5"), numbers with thousands
  separators ("10,000"), spelled-out numbers ("one second"), or relationships across
  sentences. Subjects are matched by stems, and messages show those stems (for example,
  `fil, upload`).
- **Requirement extraction** only finds sentences with normative wording; imperative
  bullets without a modal ("Use Redis") are not extracted.
- **Superficial-pattern detection** is a fixed list of surface phrasings. A cleverly
  worded surface check will not be recognised.

## Scope

- **No execution.** RubricGuard cannot tell whether a test actually checks what its
  criterion claims; it only checks that the link exists and what the reference run
  reported.
- **No real LLM analyser ships.** The advisory interface and its isolation guarantees
  are implemented and tested with fake analysers only. Analyser timeouts are the
  analyser's responsibility; RubricGuard does not interrupt a hung analyser.
- **One rubric per run**, no persistence, and no HTTP API. These were deliberate
  choices for v0.1.0; see [ADR 0004](adr/0004-files-and-cli-only.md).
- **Review identity is not authenticated.** `reviewer` in a reviews file is free text;
  RubricGuard records it but cannot verify who made a decision.
