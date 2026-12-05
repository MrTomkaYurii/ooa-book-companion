# ADR-0002. LLM answers are stored in the repository

Status: accepted
Date: 2026-11-30
Elements: Solutions, Third-party toolchains

## Context
The results of experiments with a local model depend on the model version and parameters. A reader may have neither
Ollama nor a graphics card, and without the answers neither the numbers nor the evaluator itself can be checked.

## Decision
Every answer is saved in runs/ together with the request and parameters; the evaluation reads the files and does not
call the model if the answer already exists.

## Consequences
The evaluation is reproducible without the model, and errors of the evaluator can be found from the answers. The
repository grows; to repeat the generation an answer has to be deleted by hand.
