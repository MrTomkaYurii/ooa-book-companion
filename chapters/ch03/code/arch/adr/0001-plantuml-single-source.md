# ADR-0001. The PlantUML text model is the single source of models

Status: accepted (section 2.4)
Date: 2026-11-27
Elements: Order service, OrderStateMachine

## Context
Models must be stored next to the code, reviewed in merge requests and checked in the pipeline. Regenerating XMI changes hundreds of lines (section 2.4).

## Decision
Domain models, state machines and architecture diagrams are stored as PlantUML text. Mermaid and XMI are generated from them in the pipeline and are not edited by hand.

## Consequences
Model changes are readable in review. Validation against the metamodel requires conversion to XMI. Control over the layout of diagram elements is limited.
