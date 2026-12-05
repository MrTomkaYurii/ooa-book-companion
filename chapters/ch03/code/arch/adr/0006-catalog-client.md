# ADR-0006. The Catalog repository class is replaced by the CatalogClient adapter

Status: accepted (section 3.4)
Date: 2026-11-27
Elements: CatalogClient, Catalog service, Order service

## Context
In the UC1 design model (section 1.4) the «repository» class Catalog belongs to the same process as the controller. In the service architecture the catalog is a separate container (the Catalog service) accessed over HTTP. The C3 correspondence check revealed that no component corresponds to the Catalog class.

## Decision
In the Order service the role of the Catalog class is played by the CatalogClient adapter with the same interface for looking up prices and availability; the replacement Catalog → CatalogClient is recorded in correspondence C3.

## Consequences
The checkout controller does not change. The adapter must handle unavailability of the Catalog service (time-outs, retries), which the UC1 model did not have.
