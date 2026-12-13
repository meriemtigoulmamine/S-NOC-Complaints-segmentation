# AGENTS

This directory defines the agents, skills, and related resources for this project. Each item is derived from a specific set of source books and follows the [opencode](https://opencode.ai) conventions.

## Directory Structure

```
.opencode/              Open source agent framework resources
    agents/            Agent definitions (YAML-frontmatter markdown)
        architect.md       System architecture design and evaluation
        developer.md       Pragmatic software development
        reviewer.md        Code quality review and verification
        strategist.md      Strategy definition and assessment
        product-manager.md Customer discovery and product definition
        ai-engineer.md     ML system design and operations
        data-engineer.md   Data infrastructure and pipeline engineering
    skills/            Skill definitions (SKILL.md per folder)
        architecture-analysis/    Evaluate systems against reliability, scalability, maintainability
        system-decomposition/     Split systems into well-defined modules with clean boundaries
        data-modeling/            Design data models that match access patterns
        api-design/               Design consistent, intuitive, evolvable APIs
        refactoring/              Improve code structure without changing behavior
        testing-and-verification/ Create effective testing strategies
        startup-validation/       Validate business ideas through customer conversations
        product-discovery/        Identify what to build by understanding customer problems
        strategy-assessment/      Evaluate and formulate strategy
        systems-thinking/         Understand complex systems through feedback and leverage points
        ml-system-design/         Design reliable, scalable ML systems
        experiment-design/        Design rigorous experiments and A/B tests
        architecture-review/      Evaluate architecture designs for risks and tradeoffs
        backend-feature-design/   Design backend features from API to implementation
        full-stack-feature-planning/ Plan features end-to-end across all layers
        code-review/              Review code changes for correctness and quality
        bug-triage/               Triage and route bugs to resolution
        mvp-definition/           Define minimum shippable product scope
        prd-writing/              Write clear product requirements documents
        data-pipeline-design/     Design reliable, efficient data pipelines
        evaluation-plan/          Plan ML model evaluation (offline and online)
        roadmap-drafting/         Draft outcome-focused product roadmaps
        langgraph/                Build stateful, multi-actor AI applications with LangGraph (graphs, state, persistence, HITL)
        mastering-langgraph/      Comprehensive LangGraph development: tool agents, workflows, memory, HITL, multi-agent, production
```

    
## Agent Summary

| Agent | Primary Book | Mission |
|-------|-------------|---------|
| Architect | Designing Data-Intensive Applications | Design reliable, scalable, maintainable systems |
| Developer | The Pragmatic Programmer | Build high-quality, maintainable code pragmatically |
| Reviewer | Code Complete | Review for correctness, safety, and maintainability |
| Strategist | Good Strategy Bad Strategy | Define and assess strategy with diagnosis and coherent actions |
| Product Manager | The Mom Test | Discover customer needs and deliver measurable outcomes |
| AI Engineer | Designing Machine Learning Systems | Build and maintain ML systems end-to-end |
| Data Engineer | Fundamentals of Data Engineering | Build reliable data infrastructure and pipelines |

## Framework Skills Summary

| Skill | Primary Book | Purpose |
|-------|-------------|---------|
| Architecture Analysis | Designing Data-Intensive Applications | Evaluate systems against reliability, scalability, maintainability |
| System Decomposition | A Philosophy of Software Design | Split systems into well-defined modules with clean boundaries |
| Data Modeling | Designing Data-Intensive Applications | Design data models that match access patterns |
| API Design | Designing Web APIs | Design consistent, intuitive, evolvable APIs |
| Refactoring | Refactoring | Improve code structure without changing behavior |
| Testing and Verification | Code Complete | Create effective testing strategies |
| Startup Validation | The Mom Test | Validate business ideas through customer conversations |
| Product Discovery | The Mom Test | Identify what to build by understanding customer problems |
| Strategy Assessment | Good Strategy Bad Strategy | Evaluate and formulate strategy |
| Systems Thinking | Thinking in Systems | Understand complex systems through feedback and leverage points |
| ML System Design | Designing Machine Learning Systems | Design reliable, scalable ML systems |
| Experiment Design | Machine Learning Design Patterns | Design rigorous experiments and A/B tests |
| LangGraph | LangGraph Documentation | Build stateful, multi-actor AI applications with graphs, state, and persistence |
| Mastering LangGraph | LangGraph Documentation | Comprehensive LangGraph development: tool agents, workflows, memory, HITL, multi-agent, production |

## Work Skills Summary

| Skill | Primary Book | Purpose |
|-------|-------------|---------|
| Architecture Review | Designing Data-Intensive Applications | Evaluate architecture designs for risks and tradeoffs |
| Backend Feature Design | Designing Web APIs | Design backend features from API to implementation |
| Full-Stack Feature Planning | Designing Web APIs | Plan features end-to-end across all layers |
| Code Review | Code Complete | Review code changes for correctness and quality |
| Bug Triage | Code Complete | Triage and route bugs to resolution |
| MVP Definition | The Mom Test | Define minimum shippable product scope |
| PRD Writing | Inspired | Write clear product requirements documents |
| Data Pipeline Design | Fundamentals of Data Engineering | Design reliable, efficient data pipelines |
| Evaluation Plan | Designing Machine Learning Systems | Plan ML model evaluation (offline and online) |
| Roadmap Drafting | Inspired | Draft outcome-focused product roadmaps |

Note: Skills are discoverable by opencode at `.agents/skills/<name>/SKILL.md`. Agents are defined as markdown files at `.agents/agents/<name>.md`.
