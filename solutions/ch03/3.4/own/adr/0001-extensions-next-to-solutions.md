# ADR-0001. Extensions of the book's tools live next to the solutions

Status: accepted
Date: 2026-11-30
Elements: Solutions, Case code (chapters), Shared tools (tools)

## Context
The listings and outputs of the book were obtained from specific versions of the files in chapters/ and tools/. Many
exercises require changing exactly these programs (the state machine interpreter, the pipeline, the XMI conversion).
Changing them in place would make the book's outputs irreproducible.

## Decision
A solution does not change the book's files: a new version or a subclass lives in solutions/chNN/X.Y/ and imports the
original. The exception is a fix of a defect that prevents a tool from running; the solution says so.

## Consequences
The book's listings are reproducible. Some code is duplicated between the solutions and the tools; fixes in tools/
have to be carried over deliberately.
