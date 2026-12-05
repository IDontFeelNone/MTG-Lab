# AI Architecture Vision

> **Status: Vision** — target-state AI capability, not current implementation. The
> repository currently implements deterministic Analytics Engine and Decision Engine
> foundations; it does not implement an AI advisor or AI/ML reasoning layer.

**Status:** Approved

**Tier:** Tier 0 (Architectural Constitution)

## Purpose

MTG Lab is not a traditional card database.

It is an AI-powered decision intelligence platform for collectible card games.

The project's purpose is to combine high-quality structured data, analytical models, and AI reasoning to help users make better collecting, purchasing, deck-building, portfolio, and market decisions.

While MTG Lab is initially focused on Magic: The Gathering, the architecture is intentionally designed to support additional collectible card games and related markets through reusable data and analytics components.

---

## Architectural Philosophy

The system is built around a clear separation of responsibilities.

- **Repository / Database** — The canonical source of truth for cards, products, printings, market data, probability tables, collection data, and other structured information.
- **Analytics Engine** — Computes statistics, expected value, probabilities, simulations, pricing metrics, portfolio analysis, and other derived information.
- **AI Reasoning Layer** — Retrieves structured information from the repository, interprets analytical results, explains findings, answers questions, and generates recommendations.
- **User Interface** — Allows users to interact with the system using natural language and visual dashboards.

The AI is not expected to memorize the complete dataset. Instead, it retrieves relevant structured information, reasons over that information, and produces explainable conclusions.

---

## Design Inspiration

The architecture is inspired by modern decision-support systems used in sophisticated financial organizations.

MTG Lab applies the same architectural concepts to collectible card games, treating the market as an interconnected analytical system rather than isolated records.

---

## Long-Term Vision

The platform should automatically retrieve the necessary information, perform the required analysis, and provide concise, explainable recommendations for collecting, investing, portfolio management, deck building, and market analysis.

---

## Guiding Principles

Every feature should improve one or more of:

1. Data quality
2. Analytical capability
3. AI reasoning quality

---

## Decision Framework

Rather than asking, "Does this store more data?", ask:

> Does this improve the AI's ability to make better decisions?

---

## Architectural North Star

MTG Lab exists to transform structured collectible data into actionable intelligence.

Every repository, dataset, analytical model, simulation, API, and AI capability should contribute toward that objective.

## Continuous mechanical learning and independence

The target combines AI hypotheses and unfamiliar-concept reasoning, persistent
structured mechanical knowledge, Rules Intelligence for dependencies/exceptions,
deterministic supported computation, Research Intelligence for counterexamples and
opportunities, and governance for accepted knowledge and permitted operations. AI
should propose interpretations developers have not individually programmed; proposals
must remain distinct from independently supported and accepted semantics. Deterministic
execution requires supported, verified, appropriately authorized behavior.

Category A expansion means newly released cards using existing capabilities should
be interpreted without source changes or Codex intervention. Category B means new
mechanics composed of existing computational capabilities should eventually be
proposed, researched, verified and integrated as versioned structured knowledge where
technically appropriate. Category C identifies fundamentally missing computation,
explains why existing primitives cannot express it and produces evidence-backed
engineering recommendations; separately authorized engineering may add that capability.
Not every future mechanic is representable without code changes. These categories
authorize neither self-modification nor automatic acceptance of AI conclusions.

Ultimately discover releases, new mechanics and official rules updates automatically;
compare versioned rules, preserve historical definitions/applicable rules, identify
exceptions/dependencies, verify evidence, test interactions and reassess affected
historical cards. A newly introduced mechanic should trigger independent investigation
rather than automatically require a developer-written subsystem. No AI integration,
autonomous-learning infrastructure or unrestricted definition language is implemented
by the market-watchlist milestone. See VISION for product success criteria.
