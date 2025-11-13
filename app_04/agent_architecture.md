# Customer Support Agent Architecture

## Complete System Architecture

```mermaid
graph TB
    subgraph "User Interface Layer"
        A1[Voice Input<br/>gemini-2.0-flash-live-001]
        A2[Text Chat Input<br/>gemini-2.5-flash]
    end

    subgraph "Agent Layer"
        B[Customer Support Agent<br/>ADK Agent]
    end

    subgraph "Tool Functions"
        C1[verify_identity]
        C2[rag_search_kb]
        C3[list_orders_for_customer]
        C4[get_order]
        C5[customer_order_summary]
        C6[create_order_request]
        C7[add_order_remark]
        C8[list_order_remarks]
    end

    subgraph "Data Layer"
        D1[(customers.csv<br/>1000 customers)]
        D2[(orders.csv<br/>1000 orders)]
        D3[(cancellation_requests.csv)]
        D4[(return_requests.csv)]
        D5[(hold_requests.csv)]
        D6[(order_remarks.csv)]
    end

    subgraph "Knowledge Base - RAG"
        E1[KB Documents<br/>.md, .txt files]
        E2[FAISS Vector Index<br/>Embeddings]
        E3[OpenAI Embeddings API<br/>text-embedding-3-small]
    end

    subgraph "Session State"
        F1[verified_customer_id]
        F2[verified_masked<br/>email, phone, name]
    end

    A1 --> B
    A2 --> B

    B --> C1
    B --> C2
    B --> C3
    B --> C4
    B --> C5
    B --> C6
    B --> C7
    B --> C8

    C1 --> D1
    C1 --> F1
    C1 --> F2

    C2 --> E2
    C2 --> E3
    E1 --> E2
    E3 --> E2

    C3 --> D2
    C3 --> F1

    C4 --> D2
    C4 --> F1

    C5 --> D2
    C5 --> F1

    C6 --> D2
    C6 --> D3
    C6 --> D4
    C6 --> D5
    C6 --> F1

    C7 --> D6
    C7 --> F1

    C8 --> D6
    C8 --> F1

    style A1 fill:#e1f5ff
    style A2 fill:#e1f5ff
    style B fill:#fff3e0
    style E2 fill:#f3e5f5
    style F1 fill:#ffebee
    style F2 fill:#ffebee
```

## Agentic Workflow - User Journey Examples

### Example 1: Customer Checking Orders

```mermaid
sequenceDiagram
    participant User
    participant Agent
    participant verify_identity
    participant Session
    participant list_orders
    participant Database

    User->>Agent: "Show me my recent orders"
    Agent->>Agent: Detects need for verification
    Agent->>User: "To access your orders, I'll need to verify your identity.<br/>Can you provide your email?"
    User->>Agent: "john.doe@email.com"

    Agent->>verify_identity: verify_identity(email="john.doe@email.com")
    verify_identity->>Database: Search customers by email
    Database-->>verify_identity: Customer found (ID: 1000023)
    verify_identity->>Session: Store verified_customer_id
    verify_identity-->>Agent: {verified: true, customer_id: "1000023"}

    Agent->>list_orders: list_orders_for_customer()
    list_orders->>Session: Check verified_customer_id
    list_orders->>Database: Query orders WHERE customer_id = "1000023"
    Database-->>list_orders: Return matching orders
    list_orders-->>Agent: {orders: [...]}

    Agent->>User: "You have 5 orders. Your most recent is Order #2000156<br/>for Laptop Stand, shipped on Jan 15th."
```

### Example 2: Policy Question with RAG

```mermaid
sequenceDiagram
    participant User
    participant Agent
    participant rag_search_kb
    participant Embeddings
    participant FAISS
    participant KB_Docs

    User->>Agent: "What's your return policy?"
    Agent->>Agent: Detects policy question

    Agent->>rag_search_kb: rag_search_kb(query="return policy")
    rag_search_kb->>Embeddings: Generate embedding for query
    Embeddings-->>rag_search_kb: Vector [1536 dims]

    rag_search_kb->>FAISS: Search index with query vector
    FAISS->>KB_Docs: Find most similar chunks
    KB_Docs-->>FAISS: Top 5 matching chunks with scores
    FAISS-->>rag_search_kb: Ranked results

    rag_search_kb-->>Agent: {matches: [{text: "Returns accepted within 30 days...", score: 0.89}]}

    Agent->>User: "According to our policy, you can return items within 30 days<br/>of delivery for a full refund. The item must be unused..."
```

### Example 3: Cancelling an Order

```mermaid
sequenceDiagram
    participant User
    participant Agent
    participant verify_identity
    participant create_order_request
    participant Session
    participant Database

    User->>Agent: "I need to cancel order 2000145"

    Agent->>Session: Check if verified
    Session-->>Agent: verified_customer_id = "1000023"

    Agent->>User: "Just to confirm, you want to cancel order 2000145?"
    User->>Agent: "Yes, please"

    Agent->>create_order_request: create_order_request(order_id="2000145",<br/>action="cancel", reason="Changed mind")

    create_order_request->>Session: Verify customer owns order
    create_order_request->>Database: Check order status
    Database-->>create_order_request: Status = "Processing"

    create_order_request->>Database: Create cancellation request
    Database-->>create_order_request: Request ID: CR-A1B2C3D4

    create_order_request-->>Agent: {ok: true, request_id: "CR-A1B2C3D4"}

    Agent->>User: "Your cancellation request has been created.<br/>Request ID: CR-A1B2C3D4.<br/>You'll receive confirmation via email shortly."
```

## Tool Function Flow

```mermaid
flowchart TD
    Start([User Request]) --> Parse{Agent Parses Intent}

    Parse -->|Personal Data Needed| Verify{Customer<br/>Verified?}
    Parse -->|Policy Question| RAG[RAG Search KB]
    Parse -->|General Question| Direct[Direct Response]

    Verify -->|No| AskVerify[Ask for Email/Phone]
    AskVerify --> CallVerify[verify_identity]
    CallVerify --> CheckDB[(Check customers.csv)]
    CheckDB -->|Found| StoreSession[Store in Session]
    CheckDB -->|Not Found| ErrorMsg[Error: Not Found]

    Verify -->|Yes| Actions{What Action?}
    StoreSession --> Actions

    Actions -->|List Orders| ListOrders[list_orders_for_customer]
    Actions -->|Get Order| GetOrder[get_order]
    Actions -->|Order Stats| Summary[customer_order_summary]
    Actions -->|Cancel/Return| Request[create_order_request]
    Actions -->|Add Note| Remark[add_order_remark]

    ListOrders --> QueryOrders[(orders.csv)]
    GetOrder --> QueryOrders
    Summary --> QueryOrders
    Request --> QueryOrders
    Request --> CreateReq[(cancellation_requests.csv<br/>return_requests.csv<br/>hold_requests.csv)]
    Remark --> AddNote[(order_remarks.csv)]

    RAG --> Embed[Generate Query Embedding]
    Embed --> Search[Search FAISS Index]
    Search --> Results[Return Top Matches]

    QueryOrders --> Response([Agent Response])
    CreateReq --> Response
    AddNote --> Response
    Results --> Response
    Direct --> Response
    ErrorMsg --> Response
```

## Data Flow - RAG System

```mermaid
flowchart LR
    subgraph "Initialization Phase - ONE TIME"
        A1[KB Documents<br/>policies.md<br/>faqs.txt] --> A2[Split into Chunks<br/>900 chars, 150 overlap]
        A2 --> A3[Generate Embeddings<br/>OpenAI API]
        A3 --> A4[Build FAISS Index<br/>IndexFlatIP]
        A4 --> A5[(Save to Disk<br/>kb_index.faiss<br/>kb_meta.json)]
    end

    subgraph "Runtime Phase - EVERY QUERY"
        B1[User Query] --> B2[Generate Query Embedding]
        B2 --> B3[Load FAISS Index]
        A5 -.->|Cached| B3
        B3 --> B4[Similarity Search<br/>Cosine Distance]
        B4 --> B5[Return Top K Results<br/>with Scores]
        B5 --> B6[Filter by Threshold<br/>score > 0.25]
        B6 --> B7[Return to Agent]
    end

    style A5 fill:#f3e5f5
    style B3 fill:#f3e5f5
```

## Session State Management

```mermaid
stateDiagram-v2
    [*] --> Unverified: Session Starts

    Unverified --> Verifying: User provides email/phone/ID
    Verifying --> Verified: verify_identity() success
    Verifying --> Unverified: verify_identity() fails

    Verified --> AccessingData: Agent calls protected tools
    AccessingData --> Verified: Operation complete

    Verified --> [*]: Session ends
    Unverified --> [*]: Session ends

    note right of Verified
        Session stores:
        - verified_customer_id
        - verified_masked {email, phone, name}
    end note

    note right of AccessingData
        Protected operations:
        - list_orders_for_customer
        - get_order
        - create_order_request
        - add_order_remark
    end note
```

## Agent Decision Tree

```mermaid
flowchart TD
    Input([User Message]) --> Intent{Classify Intent}

    Intent -->|Order Related| NeedVerify{Needs<br/>Verification?}
    Intent -->|Policy/FAQ| SearchKB[Search Knowledge Base]
    Intent -->|Greeting/Chitchat| Respond[Direct Response]

    NeedVerify -->|Yes| CheckSession{Session<br/>Verified?}
    NeedVerify -->|No| GeneralOrder[General Order Info]

    CheckSession -->|No| AskCreds[Request Email/Phone/ID]
    CheckSession -->|Yes| ExecuteTool[Execute Tool Function]

    AskCreds --> WaitInput[Wait for User Input]
    WaitInput --> VerifyCall[Call verify_identity]
    VerifyCall --> Success{Success?}

    Success -->|Yes| ExecuteTool
    Success -->|No| ErrorHandle[Handle Error + Retry]

    ExecuteTool --> FormatResponse[Format Response<br/>Voice: Concise<br/>Chat: Detailed]
    SearchKB --> FormatResponse
    GeneralOrder --> FormatResponse
    Respond --> FormatResponse
    ErrorHandle --> FormatResponse

    FormatResponse --> Output([Return to User])
```

## Key Components Explained

### 1. **Agent Layer**
- Uses Google ADK Agent framework
- Two models: Voice (gemini-2.0-flash-live-001) and Chat (gemini-2.5-flash)
- Automatically calls appropriate tools based on user intent

### 2. **Tool Functions**
- Python functions decorated/registered with ADK
- Each tool has specific responsibility (verification, data retrieval, etc.)
- Tools can access session state and databases

### 3. **Session State**
- In-memory storage during conversation
- Tracks verified customer ID
- Stores masked credentials for privacy

### 4. **RAG System**
- FAISS for vector similarity search
- OpenAI embeddings (can switch to Gemini)
- Only builds index once, cached for performance

### 5. **Data Layer**
- CSV files simulate production database
- Separate files for different concerns
- Normalized and indexed for fast lookup

## Why This Architecture Works

1. **Separation of Concerns**: Each tool handles one specific task
2. **State Management**: Session keeps track of verification across turns
3. **Security**: Always verifies before accessing personal data
4. **Performance**: RAG index built once, reused for all queries
5. **Flexibility**: Easy to add new tools or data sources
6. **Scalability**: Can replace CSV with real database without changing agent logic
