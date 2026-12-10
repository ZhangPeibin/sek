# Verification Map

```mermaid
flowchart TD
    A["Product Requirement"] --> B["Requirement Brief"]
    B --> C["Code Planning"]
    C --> D["Ticket DAG"]

    D --> E["Verification Plan"]
    E --> F["Agent Scheduler"]

    F --> G["Coding Agent"]
    G --> H["Code Changes + Diff"]

    H --> I["Verification Planning"]
    I --> J["Select Verification Strategies"]

    J --> K1["Unit / Integration Tests"]
    J --> K2["E2E Tests"]
    J --> K3["Property Tests"]
    J --> K4["Differential Tests"]
    J --> K5["Reliability Checklist"]
    J --> K6["Code Review"]

    K1 --> L["Verification Evaluation"]
    K2 --> L
    K3 --> L
    K4 --> L
    K5 --> L
    K6 --> L

    L --> M{"Verification Result"}

    M -->|"PASS"| N["Verification Report + Evidence"]
    M -->|"FAIL"| O["Failure Analysis"]
    M -->|"Needs Human"| P["Human Review"]

    O --> Q{"Retry Budget Available?"}
    Q -->|"Yes"| G
    Q -->|"No"| P

    P --> R["Human Decision"]
    R -->|"Request Changes"| G
    R -->|"Accept / Override"| N

    N --> S["Final Review / Merge"]

    S --> T["Production Feedback / Incidents"]
    T --> U["Rule & Verification Improvement"]
    U --> V["Shared Engineering Knowledge"]
    V -.-> E
    V -.-> I
```
