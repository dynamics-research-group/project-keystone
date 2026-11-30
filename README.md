# Project Keystone

> **Keystone is in active development.** It is a research technology demonstrator, not yet a finished product. What you see today will change and grow.

**Project Keystone is an Infrastructure Management System that lets your structures learn from each other.**

Most asset management treats each bridge, mast or turbine on its own: its own inspections, its own history, its own judgement calls. Keystone is built on **Population-based Structural Health Monitoring (PBSHM)**, which treats an asset portfolio as a *population* of related structures. Once similar structures are linked, what is learned from one can inform the others. A defect found on one bridge becomes a warning for similar bridges, and a repair that worked on one mast becomes evidence for the next.

Keystone is where the research behind PBSHM is being turned into a tool for the people who own, inspect and maintain infrastructure. It is developed as part of [ROSEHIPS](https://pbshm.ac.uk) (*Revolutionising Operational Safety and Economy for High-value Infrastructure using Population-based SHM*), a research programme across the University of Sheffield, Queen's University Belfast, the University of Cambridge and the University of Exeter.

An industry partner who has already evaluated Keystone gained insights into their infrastructure that they had never had before. They have since asked for new capabilities, now that they can see how the technology could transform their operations.

## What Keystone does today

- **One register for every asset.** You set up the kinds of structures you manage and what you need to record about each one. Every asset is then held in one place, broken down into the components and segments that you inspect.
- **Inspections in a consistent format.** Inspectors record the condition of each segment against your own condition and severity scales. Every inspection can then be compared like for like, across the whole portfolio and over time.
- **From inspection to action.** Work orders are raised directly against the inspection that found the problem. Each records the proposed fix for each segment, and is tracked from estimate to quote to completion with costs at each stage.
- **Maps, documents and photos.** Assets can be viewed on a map, and drawings, reports and images are kept alongside the asset they belong to.
- **Ask questions in plain sentences.** Search is built like a sentence, for example *"show me structures that have an inspection report where severity is 5 and a work order that is still pending"*. You can ask it across assets, inspections and work orders from any page.

## Where Keystone is going

This shared, structured record is the foundation that PBSHM needs. On top of it, Keystone is bringing in the methods developed across the ROSEHIPS programme to provide **Diagnostics, Prognostics, and Decision Support**, turning complex analysis into clear decisions:

- **Diagnostics:** identify which structures in a portfolio are genuinely similar, even when they are not identical, and use what the whole population knows to understand the current condition of each one.
- **Prognostics:** carry knowledge between similar structures to anticipate how their condition is likely to change, so that structures with little data benefit from those with a lot.
- **Decision Support:** inform decisions on inspection, maintenance and investment, based on the whole population instead of one asset at a time.

Keystone is being developed alongside ROSEHIPS industry partners, so that it answers the questions asset owners actually ask.

## Part of the PBSHM family

Keystone is the industry-facing member of a family of open-source PBSHM software developed by the [Dynamics Research Group](https://github.com/dynamics-research-group) at the University of Sheffield:

- [**PBSHM Core**](https://github.com/dynamics-research-group/pbshm-flask-core): the shared foundation that handles users, security and data access.
- [**PBSHM Schema**](https://github.com/dynamics-research-group/pbshm-schema): the common data standard, which means every partner's data and every algorithm speak the same language.
- [**PBSHM Framework**](https://github.com/dynamics-research-group/pbshm-framework): Keystone's research counterpart, used by researchers to develop new PBSHM methods.

## How Keystone is built

Keystone uses an **agentic software engineering** workflow. An AI coding agent, [Claude Code](https://claude.com/claude-code), works as part of the team, while the lead developer keeps control of what is built and how:

- **The lead developer designs.** Each feature starts as the lead developer's design: what it does, how its data is structured, and the rules it must follow. They then split it into small, ordered steps.
- **The agent builds one step at a time, to the lead developer's direction.** The lead developer decides which technologies to use, how each part should work and how the code should be structured. Claude Code implements a single step within those choices, checks it against the running application, and then stops. When a step could be done in more than one reasonable way, it asks instead of choosing.
- **Every change is reviewed by a person.** The lead developer reads each change, edits it or sends it back, and only then commits it. Nothing reaches Keystone without that review.
- **Decisions are written down.** A running project record holds the architecture, the conventions and the reason behind each design decision, so the agent works within the design instead of guessing at it.

Changes made this way are marked in the project history with *"Assisted by Claude Code; all code reviewed and validated by authors."*

## Contributors

- **Dr Daniel Brennan** (University of Sheffield): Lead developer and system architect. Conceives Keystone's features, designs its architecture and data model, sets the coding standards, plans and reviews the team's work, and develops the core system.
- **Dr Michael Gibson** (University of Exeter): Developer. Turned the lead developer's specifications into Keystone's first working prototypes: the structure and structure type pages, maps, file uploads and search, which laid the groundwork for the features that followed.
- **Claude Code** (Anthropic): AI coding agent, working under the lead developer's direction and review (see [How Keystone is built](#how-keystone-is-built)).

## Publications

> D. S. Brennan, B. O'Connell, Z. Zhu, K. Worden and D. Hester, "On the Application of Population-based SHM in Industry: Asset Readiness", *12th European Workshop on Structural Health Monitoring*, 2026.

A full paper describing Keystone is in preparation.

## Acknowledgements

Project Keystone is part of the [ROSEHIPS](https://pbshm.ac.uk) programme. This work was supported by the Engineering and Physical Sciences Research Council (EPSRC), grant number EP/W005816/1.

## For developers

Keystone is a module for PBSHM Core, so set up [PBSHM Core](https://github.com/dynamics-research-group/pbshm-flask-core#setup) first. Then run it with:

```bash
pip install -r requirements.txt
flask --app=keystone.app run
```

## Licence

Released under the [GNU Affero General Public License v3.0](LICENSE).
