# Architecture Diagrams - Mermaid Code

## 1. Current Architecture (Before Databricks Alignment)

```mermaid
graph TB
    subgraph "Product Matching Workflow"
        NB0["Notebook 0<br/>Clean & Embed"]
        NB1["Notebook 1<br/>Retrieve Candidates"]
        NB2["Notebook 2<br/>LLM Matching"]
        NB3["Notebook 3<br/>LLM Remark"]
    end

    subgraph "AI Gateway (Your Project Scope)"
        ROUTE1["Route 1: GPT-4o<br/>$0.015/item"]
        ROUTE2["Route 2: Llama-3.3-70B<br/>$0.005/item"]
        ROUTE3["Route 3: Gemini-2.5-flash<br/>$0.002/item"]
        
        subgraph "Custom Guardrails"
            GUARD1["Input Validation<br/>Max 4000 tokens"]
            GUARD2["PII Detection<br/>Basic regex"]
            GUARD3["Output Validation<br/>Max 2000 tokens"]
        end
        
        subgraph "Custom Monitoring"
            MON1["Cost Tracking<br/>Custom logging"]
            MON2["Payload Logging<br/>CSV files"]
            MON3["Usage Dashboard<br/>Custom SQL"]
        end
    end

    subgraph "FMAPI Gateway"
        FMAPI["https://api.cpaxtra.info<br/>/v1/standard/inference"]
        APIKEY["🔴 HARDCODED API KEY<br/>llm_gw_PqzEcpC6..."]
    end

    subgraph "Actual LLM Providers"
        OPENAI["OpenAI<br/>GPT-4o"]
        TOGETHER["Together AI<br/>Llama-3.3-70B"]
        GOOGLE["Google<br/>Gemini-2.5-flash"]
    end

    NB0 --> NB1
    NB1 --> NB2
    NB2 --> NB3
    
    NB2 --> ROUTE1
    NB2 --> ROUTE2
    NB2 --> ROUTE3
    
    ROUTE1 --> GUARD1
    ROUTE2 --> GUARD1
    ROUTE3 --> GUARD1
    
    GUARD1 --> GUARD2
    GUARD2 --> GUARD3
    
    GUARD3 --> MON1
    MON1 --> MON2
    MON2 --> MON3
    
    ROUTE1 --> APIKEY
    ROUTE2 --> APIKEY
    ROUTE3 --> APIKEY
    
    APIKEY --> FMAPI
    
    FMAPI --> OPENAI
    FMAPI --> TOGETHER
    FMAPI --> GOOGLE

    style APIKEY fill:#ff6b6b,stroke:#c92a2a,color:#fff
    style GUARD2 fill:#ffe066,stroke:#f59f00
    style MON2 fill:#ffe066,stroke:#f59f00
```

---

## 2. Databricks-Aligned Architecture (Official)

```mermaid
graph TB
    subgraph "Product Matching Workflow"
        NB0["Notebook 0<br/>Clean & Embed"]
        NB1["Notebook 1<br/>Retrieve Candidates"]
        NB2["Notebook 2<br/>LLM Matching<br/>Updated to use Model Serving"]
        NB3["Notebook 3<br/>LLM Remark"]
    end

    subgraph "Mosaic AI Model Serving"
        subgraph "External Models Endpoints"
            EP1["Endpoint 1<br/>gpt-4o-fmapi-endpoint<br/>Provider: custom"]
            EP2["Endpoint 2<br/>llama-33-70b-fmapi-endpoint<br/>Provider: custom"]
            EP3["Endpoint 3<br/>gemini-25-flash-fmapi-endpoint<br/>Provider: custom"]
        end
        
        subgraph "AI Gateway Features (per endpoint)"
            subgraph "Guardrails (Built-in)"
                PII["✅ PII Detection<br/>Presidio (US categories)<br/>Credit card, SSN, phone, email"]
                SAFETY["✅ Safety Filtering<br/>Llama Guard 2-8b<br/>Violence, hate speech, self-harm"]
                LENGTH["✅ Length Validation<br/>max_tokens parameter"]
            end
            
            subgraph "Monitoring (Built-in)"
                INFTABLE["✅ Inference Tables<br/>Unity Catalog Delta tables<br/>Payload logging"]
                SYSTABLE["✅ System Tables<br/>endpoint_usage<br/>Cost tracking"]
                DASHBOARD["✅ AI Gateway Dashboard<br/>GitHub template<br/>Pre-built visualizations"]
            end
            
            subgraph "Governance (Built-in)"
                RATELIMIT["✅ Rate Limiting<br/>Per user/endpoint<br/>Configurable thresholds"]
                RBAC["✅ Permission Control<br/>Unity Catalog RBAC<br/>Fine-grained access"]
                SECRETS["✅ Secret Management<br/>Databricks Secrets<br/>Encrypted storage"]
            end
        end
    end

    subgraph "FMAPI Gateway (External Provider)"
        FMAPI["https://api.cpaxtra.info<br/>/v1/standard/inference<br/>OpenAI-compatible API"]
        SECRET["🟢 Databricks Secret<br/>{{secrets/fmapi/gateway_token}}<br/>Encrypted, auto-managed"]
    end

    subgraph "Actual LLM Providers"
        OPENAI["OpenAI<br/>GPT-4o<br/>$0.015/item"]
        TOGETHER["Together AI<br/>Llama-3.3-70B<br/>$0.005/item"]
        GOOGLE["Google<br/>Gemini-2.5-flash<br/>$0.002/item"]
    end

    NB0 --> NB1
    NB1 --> NB2
    NB2 --> NB3
    
    NB2 --> EP1
    NB2 --> EP2
    NB2 --> EP3
    
    EP1 --> PII
    EP2 --> PII
    EP3 --> PII
    
    PII --> SAFETY
    SAFETY --> LENGTH
    
    LENGTH --> INFTABLE
    INFTABLE --> SYSTABLE
    SYSTABLE --> DASHBOARD
    
    EP1 --> RATELIMIT
    EP2 --> RATELIMIT
    EP3 --> RATELIMIT
    
    RATELIMIT --> RBAC
    RBAC --> SECRETS
    
    EP1 --> SECRET
    EP2 --> SECRET
    EP3 --> SECRET
    
    SECRET --> FMAPI
    
    FMAPI --> OPENAI
    FMAPI --> TOGETHER
    FMAPI --> GOOGLE

    style SECRET fill:#51cf66,stroke:#2f9e44,color:#fff
    style PII fill:#51cf66,stroke:#2f9e44
    style SAFETY fill:#51cf66,stroke:#2f9e44
    style INFTABLE fill:#51cf66,stroke:#2f9e44
    style SYSTABLE fill:#51cf66,stroke:#2f9e44
    style DASHBOARD fill:#51cf66,stroke:#2f9e44
    style RATELIMIT fill:#74c0fc,stroke:#1971c2
    style RBAC fill:#74c0fc,stroke:#1971c2
    style SECRETS fill:#74c0fc,stroke:#1971c2
```

---

## 3. Simplified Comparison View

```mermaid
graph LR
    subgraph "BEFORE: Your Project Scope"
        A1["AI Gateway<br/>(standalone product)"]
        A2["3 Routes"]
        A3["Custom Guardrails<br/>(regex PII)"]
        A4["Custom Monitoring<br/>(CSV files)"]
        A5["❌ Hardcoded API Key"]
    end

    subgraph "AFTER: Databricks Official"
        B1["Mosaic AI Model Serving<br/>(main product)"]
        B2["3 External Models<br/>Endpoints"]
        B3["Built-in Guardrails<br/>(Presidio PII + Llama Guard)"]
        B4["Built-in Monitoring<br/>(Inference + System tables)"]
        B5["✅ Databricks Secrets"]
    end

    A1 -.->|Terminology Update| B1
    A2 -.->|Same Concept| B2
    A3 -.->|Use Built-in| B3
    A4 -.->|Use Built-in| B4
    A5 -.->|Security Fix| B5

    style A1 fill:#ffe066,stroke:#f59f00
    style A3 fill:#ffe066,stroke:#f59f00
    style A4 fill:#ffe066,stroke:#f59f00
    style A5 fill:#ff6b6b,stroke:#c92a2a,color:#fff
    style B1 fill:#51cf66,stroke:#2f9e44
    style B3 fill:#51cf66,stroke:#2f9e44
    style B4 fill:#51cf66,stroke:#2f9e44
    style B5 fill:#51cf66,stroke:#2f9e44,color:#fff
```

---

## 4. Detailed Component Architecture (Databricks Official)

```mermaid
graph TB
    subgraph "Databricks Workspace"
        subgraph "Notebooks (Product Matching)"
            N0["0-clean-and-embed.py<br/>Thai text preprocessing<br/>multilingual-e5-small"]
            N1["1-retrieve-candidates.py<br/>FAISS IndexFlatIP<br/>Cross-encoder reranking"]
            N2["2-llm-matching.py<br/>Bayesian ensemble voting<br/>3 LLM consensus"]
            N3["3-llm-remark.py<br/>Final remarks<br/>Confidence scoring"]
        end

        subgraph "Unity Catalog"
            UC_SCHEMA["Schema: cpaxtra_ai.product_matching"]
            
            subgraph "Inference Tables (Payload Logging)"
                INF1["gpt4o_inference_table<br/>request, response, timestamp<br/>execution_duration_ms"]
                INF2["llama_inference_table"]
                INF3["gemini_inference_table"]
            end
            
            subgraph "System Tables (Usage Tracking)"
                SYS1["system.ai_gateway.endpoint_usage<br/>input_tokens, output_tokens<br/>cost_per_request"]
            end
        end

        subgraph "Databricks Secrets"
            SEC1["Scope: fmapi<br/>Key: gateway_token<br/>Value: llm_gw_Pqz... (encrypted)"]
        end

        subgraph "Mosaic AI Model Serving"
            subgraph "Endpoint 1: GPT-4o"
                E1_CONFIG["External Model Config<br/>provider: custom<br/>task: llm/v1/chat"]
                E1_GUARD["AI Gateway Config<br/>PII: BLOCK<br/>Safety: ENABLED<br/>Rate: 1000/min"]
                E1_URL["custom_provider_url:<br/>https://api.cpaxtra.info/v1/standard/inference"]
            end

            subgraph "Endpoint 2: Llama-3.3-70B"
                E2_CONFIG["External Model Config<br/>provider: custom<br/>task: llm/v1/chat"]
                E2_GUARD["AI Gateway Config<br/>PII: BLOCK<br/>Safety: ENABLED<br/>Rate: 2000/min"]
                E2_URL["custom_provider_url:<br/>https://api.cpaxtra.info/v1/standard/inference"]
            end

            subgraph "Endpoint 3: Gemini-2.5-flash"
                E3_CONFIG["External Model Config<br/>provider: custom<br/>task: llm/v1/chat"]
                E3_GUARD["AI Gateway Config<br/>PII: BLOCK<br/>Safety: ENABLED<br/>Rate: 3000/min"]
                E3_URL["custom_provider_url:<br/>https://api.cpaxtra.info/v1/standard/inference"]
            end
        end

        subgraph "Lakeview Dashboard"
            DASH1["AI Gateway Dashboard<br/>Cost by endpoint<br/>Requests per hour<br/>Error rates<br/>Latency p50/p95/p99"]
        end
    end

    subgraph "External (Outside Databricks)"
        FMAPI["FMAPI Gateway<br/>OpenAI-compatible API<br/>Routes to actual providers"]
        
        subgraph "LLM Providers"
            OPENAI["OpenAI API<br/>GPT-4o"]
            TOGETHER["Together AI<br/>Llama-3.3-70B"]
            GOOGLE["Google Vertex AI<br/>Gemini-2.5-flash"]
        end
    end

    N0 --> N1
    N1 --> N2
    N2 --> N3

    N2 --> E1_CONFIG
    N2 --> E2_CONFIG
    N2 --> E3_CONFIG

    E1_CONFIG --> E1_GUARD
    E2_CONFIG --> E2_GUARD
    E3_CONFIG --> E3_GUARD

    E1_GUARD --> E1_URL
    E2_GUARD --> E2_URL
    E3_GUARD --> E3_URL

    E1_CONFIG --> SEC1
    E2_CONFIG --> SEC1
    E3_CONFIG --> SEC1

    E1_URL --> INF1
    E2_URL --> INF2
    E3_URL --> INF3

    INF1 --> UC_SCHEMA
    INF2 --> UC_SCHEMA
    INF3 --> UC_SCHEMA

    E1_CONFIG --> SYS1
    E2_CONFIG --> SYS1
    E3_CONFIG --> SYS1

    UC_SCHEMA --> DASH1
    SYS1 --> DASH1

    E1_URL --> FMAPI
    E2_URL --> FMAPI
    E3_URL --> FMAPI

    FMAPI --> OPENAI
    FMAPI --> TOGETHER
    FMAPI --> GOOGLE

    style SEC1 fill:#51cf66,stroke:#2f9e44
    style E1_GUARD fill:#74c0fc,stroke:#1971c2
    style E2_GUARD fill:#74c0fc,stroke:#1971c2
    style E3_GUARD fill:#74c0fc,stroke:#1971c2
    style INF1 fill:#a9e34b,stroke:#5c940d
    style INF2 fill:#a9e34b,stroke:#5c940d
    style INF3 fill:#a9e34b,stroke:#5c940d
    style SYS1 fill:#ffd43b,stroke:#f59f00
    style DASH1 fill:#da77f2,stroke:#9c36b5
```

---

## 5. Request Flow Diagram (With AI Gateway Features)

```mermaid
sequenceDiagram
    participant NB as Notebook 2<br/>(LLM Matching)
    participant EP as Model Serving<br/>Endpoint
    participant GUARD as AI Gateway<br/>Guardrails
    participant SEC as Databricks<br/>Secrets
    participant INF as Inference<br/>Table
    participant SYS as System<br/>Table
    participant FMAPI as FMAPI<br/>Gateway
    participant LLM as LLM Provider<br/>(OpenAI/Together/Google)

    NB->>EP: POST /serving-endpoints/gpt-4o-fmapi-endpoint/invocations
    Note over NB,EP: {"messages": [{"role": "user", "content": "Match product..."}]}
    
    EP->>GUARD: Input validation
    GUARD->>GUARD: Check PII (Presidio)
    GUARD->>GUARD: Check safety (Llama Guard)
    GUARD->>GUARD: Check length (max_tokens)
    
    alt PII or unsafe content detected
        GUARD-->>EP: ❌ BLOCKED
        EP-->>NB: {"error": "Content blocked by guardrails"}
        GUARD->>INF: Log blocked request
    else Content is safe
        GUARD->>EP: ✅ APPROVED
        
        EP->>SEC: Get API token
        SEC-->>EP: llm_gw_PqzEcpC6... (encrypted)
        
        EP->>FMAPI: POST /v1/standard/inference<br/>Authorization: Bearer {token}
        FMAPI->>LLM: Route to actual provider
        LLM-->>FMAPI: Response
        FMAPI-->>EP: Response
        
        EP->>GUARD: Output validation
        GUARD->>GUARD: Check PII in response
        GUARD->>GUARD: Check safety in response
        
        alt Response contains PII/unsafe content
            GUARD-->>EP: ❌ BLOCKED
            EP-->>NB: {"error": "Response blocked by guardrails"}
        else Response is safe
            GUARD->>EP: ✅ APPROVED
            EP-->>NB: {"choices": [{"message": {"content": "..."}}]}
        end
        
        EP->>INF: Log request/response<br/>(payload logging)
        EP->>SYS: Log usage metrics<br/>(tokens, cost, latency)
    end

    Note over INF: Unity Catalog Delta table<br/>cpaxtra_ai.product_matching.gpt4o_inference_table
    Note over SYS: system.ai_gateway.endpoint_usage<br/>Automatic cost tracking
```

---

## 6. Cost Savings Comparison

```mermaid
graph TB
    subgraph "Your Original Plan (4 weeks)"
        A1["Week 1: Requirements"]
        A2["Week 2: Dev Setup<br/>+ Custom PII regex (1 week)"]
        A3["Week 3: Monitoring<br/>+ Custom logging (3 days)<br/>+ Custom dashboard (3 days)"]
        A4["Week 4: Integration<br/>+ Security fixes"]
        
        COST_A["Total Cost: ~$20,000<br/>Timeline: 4 weeks<br/>Features: Basic"]
    end

    subgraph "Databricks Built-in Features (4 weeks)"
        B1["Week 1: Requirements<br/>(Same)"]
        B2["Week 2: Dev Setup<br/>+ Built-in PII (0 days)<br/>+ Built-in Safety (0 days)"]
        B3["Week 3: Monitoring<br/>+ Inference tables (0 days)<br/>+ GitHub dashboard (0.5 days)"]
        B4["Week 4: Integration<br/>+ Databricks Secrets"]
        
        COST_B["Total Cost: ~$13,600<br/>Timeline: 4 weeks<br/>Features: Advanced"]
    end

    A1 --> A2
    A2 --> A3
    A3 --> A4
    A4 --> COST_A

    B1 --> B2
    B2 --> B3
    B3 --> B4
    B4 --> COST_B

    COST_A -.->|Save $6,400| COST_B

    style COST_A fill:#ff6b6b,stroke:#c92a2a,color:#fff
    style COST_B fill:#51cf66,stroke:#2f9e44,color:#fff
```

---

## 7. Security Comparison (Before vs After)

```mermaid
graph LR
    subgraph "BEFORE (Security Issues)"
        S1["❌ Hardcoded API Key<br/>in source code"]
        S2["❌ No encryption<br/>at rest"]
        S3["❌ Key in Git history<br/>(exposed)"]
        S4["❌ Manual rotation<br/>(error-prone)"]
        S5["❌ Shared across<br/>all users"]
    end

    subgraph "AFTER (Databricks Secrets)"
        T1["✅ Databricks Secrets<br/>encrypted storage"]
        T2["✅ AES-256 encryption<br/>at rest"]
        T3["✅ Never in source code<br/>(safe from Git)"]
        T4["✅ Easy rotation<br/>(one command)"]
        T5["✅ Unity Catalog RBAC<br/>(per-user access)"]
    end

    S1 -.->|Fix| T1
    S2 -.->|Fix| T2
    S3 -.->|Fix| T3
    S4 -.->|Fix| T4
    S5 -.->|Fix| T5

    style S1 fill:#ff6b6b,stroke:#c92a2a,color:#fff
    style S2 fill:#ff6b6b,stroke:#c92a2a,color:#fff
    style S3 fill:#ff6b6b,stroke:#c92a2a,color:#fff
    style S4 fill:#ff6b6b,stroke:#c92a2a,color:#fff
    style S5 fill:#ff6b6b,stroke:#c92a2a,color:#fff
    style T1 fill:#51cf66,stroke:#2f9e44
    style T2 fill:#51cf66,stroke:#2f9e44
    style T3 fill:#51cf66,stroke:#2f9e44
    style T4 fill:#51cf66,stroke:#2f9e44
    style T5 fill:#51cf66,stroke:#2f9e44
```

---

## Color Legend

- 🔴 **Red**: Security issues, problems, deprecated
- 🟡 **Yellow**: Needs improvement, custom solutions
- 🟢 **Green**: Secure, built-in features, best practices
- 🔵 **Blue**: Governance features
- 🟣 **Purple**: Dashboards, visualization

---

## Usage Instructions

1. **Copy any diagram** from the markdown code blocks above
2. **Paste into:**
   - Mermaid Live Editor: https://mermaid.live/
   - GitHub markdown (renders automatically)
   - GitLab markdown (renders automatically)
   - Confluence (with Mermaid plugin)
   - VS Code (with Mermaid extension)
   - Databricks notebooks (with %%mermaid magic command)

3. **Customize:**
   - Change colors by modifying `style` lines
   - Add/remove components as needed
   - Adjust text sizes and spacing

---

## Example: How to Use in Databricks Notebook

```python
# Cell 1: Install displayHTML (if needed)
displayHTML("""
<script src="https://cdn.jsdelivr.net/npm/mermaid/dist/mermaid.min.js"></script>
<script>mermaid.initialize({startOnLoad:true});</script>
<div class="mermaid">
graph TB
    A[Notebook] --> B[Model Serving Endpoint]
    B --> C[AI Gateway Guardrails]
    C --> D[FMAPI Gateway]
    D --> E[OpenAI GPT-4o]
</div>
""")
```

---

## Recommendation

**For client presentations:**
- Use **Diagram 3** (Simplified Comparison) - easiest to understand
- Use **Diagram 2** (Databricks-Aligned Architecture) - shows official implementation
- Use **Diagram 5** (Request Flow) - explains how guardrails work

**For technical documentation:**
- Use **Diagram 4** (Detailed Component Architecture) - complete view
- Use **Diagram 7** (Security Comparison) - highlights security improvements

**For project management:**
- Use **Diagram 6** (Cost Savings) - ROI justification
