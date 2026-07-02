# J.A.R.V.I.S. Architecture Document

**Version:** 1.0  
**Date:** June 30, 2026  
**Status:** Integration Phase

---

## Executive Summary

J.A.R.V.I.S. is a voice-first desktop AI assistant built on PySide6 with a modular, service-oriented architecture. The system is designed around a central orchestration layer that coordinates between specialized services (Memory, Calendar, Documents, AI, Speech) while maintaining clean separation of concerns.

**Core Design Principles:**
- **Service Isolation:** Each module (Calendar, Memory, Documents) is a standalone backend service
- **Facade Pattern:** All services expose clean, typed APIs via dedicated facade classes
- **Event-Driven:** UI triggers events → Orchestrator routes to appropriate services
- **Graceful Degradation:** All services handle failures without crashing the application
- **Memory-First:** All persistent state flows through the Memory Layer
- **Voice-Primary:** Speech is the default interaction mode with text fallback

---

## 1. Startup Flow

### 1.1 Initialization Sequence

```
User Launches Application
         ↓
main.py initializes QApplication
         ↓
MainWindow() constructor
         ↓
┌─────────────────────────────────────┐
│  PHASE 1: Core Services Init       │
├─────────────────────────────────────┤
│  1. Load .env configuration        │
│  2. Initialize Memory Engine       │
│     - Load JSON backend             │
│     - Run maintenance (purge old)  │
│  3. Initialize Calendar Service    │
│     - Load token.json              │
│     - Refresh if expired           │
│     - DO NOT authenticate yet      │
│  4. Initialize Document Service    │
│     - No persistent state needed   │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  PHASE 2: UI Construction          │
├─────────────────────────────────────┤
│  1. Build MainWindow widgets       │
│  2. Initialize Chat Interface      │
│  3. Initialize Dashboard widgets   │
│  4. Set up signal/slot connections │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  PHASE 3: Time-Based Logic          │
├─────────────────────────────────────┤
│  1. Determine current time period  │
│     (Morning/Afternoon/Evening)     │
│  2. Check if first launch today     │
│  3. Decide briefing strategy       │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  PHASE 4: Background Services      │
├─────────────────────────────────────┤
│  1. Start clap detector thread     │
│  2. Initialize speech engine       │
│  3. Start periodic maintenance     │
│     (memory cleanup every 1 hour)  │
└─────────────────────────────────────┘
         ↓
Dashboard Fully Loaded
```

### 1.2 Startup Decision Points

**First Launch Detection:**
- Check `memory/` for "first_launch" preference
- If missing: trigger onboarding flow
- If present: skip onboarding

**Briefing Trigger:**
- If Morning (5AM-12PM) AND first launch today → Auto-trigger morning briefing
- If Evening (6PM-5AM) AND first launch today → Auto-trigger evening prompt
- Otherwise: Show dashboard with time-aware greeting only

**Calendar Authentication:**
- Defer OAuth until first calendar operation
- On first calendar request: trigger browser auth flow
- Store token.json for subsequent launches

### 1.3 Error Handling During Startup

| Component | Failure Mode | Fallback Behavior |
|-----------|--------------|-------------------|
| .env loading | Missing file | Use defaults, show warning in UI |
| Memory backend | JSON corrupt | Create new empty store, log error |
| Calendar token | Expired/missing | Defer auth until needed, show "Calendar: Not Connected" |
| Document service | Import error | Disable document features, show warning |
| Speech engine | pyttsx3 init fail | Disable TTS, text-only mode |
| Clap detector | Microphone access | Disable voice activation, show button |

---

## 2. Morning Flow

### 2.1 Morning Detection Logic

**Time Window:** 5:00 AM – 11:59 AM

**Trigger Conditions:**
1. Application launches within time window
2. No morning briefing has been delivered today (check memory for "morning_briefing_delivered" tag)
3. User has completed onboarding

**Detection Implementation:**
```python
# In MainWindow or Orchestrator
def should_trigger_morning_briefing() -> bool:
    now = datetime.now()
    if not (5 <= now.hour < 12):
        return False
    
    # Check memory if already delivered today
    today_key = f"morning_briefing_{now.date()}"
    existing = memory.recall(today_key, limit=1)
    return len(existing) == 0
```

### 2.2 Data Collection Phase

**Sequence:**
```
Morning Triggered
         ↓
┌─────────────────────────────────────┐
│  STEP 1: Calendar Query            │
├─────────────────────────────────────┤
│  - Call calendar.get_today_events()│
│  - If auth needed: trigger OAuth   │
│  - If offline: use cached events   │
│  - Convert to CalendarItem format  │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  STEP 2: Memory Query               │
├─────────────────────────────────────┤
│  - Recall yesterday's activities    │
│    (query: "yesterday completed")  │
│  - Recall current goals             │
│    (memory_type=GOAL)              │
│  - Recall pending tasks             │
│    (memory_type=TASK, not expired) │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  STEP 3: Focus Recommendation      │
├─────────────────────────────────────┤
│  - Analyze pending tasks urgency   │
│  - Check calendar conflicts        │
│  - Generate priority suggestion    │
│  (LLM or heuristic-based)          │
└─────────────────────────────────────┘
```

### 2.3 Briefing Generation

**Call:**
```python
briefing = briefing_engine.generate_morning_briefing(
    name="Mahir",
    now=datetime.now()
)
```

**Data Flow to Briefing Engine:**
- Replace `get_placeholder_morning_events()` with real calendar query
- Replace `get_placeholder_yesterday_summary()` with memory recall
- Replace `get_placeholder_focus_recommendation()` with task analysis

### 2.4 Dashboard Display

**UI Update Sequence:**
1. Clear dashboard widgets
2. Display briefing text in main area
3. Populate calendar widget with today's events
4. Show task list from memory
5. Update time greeting header

### 2.5 Spoken Delivery

**Trigger:**
- After UI displays briefing (2-second delay for visual confirmation)
- User can toggle auto-speak in preferences

**Speech Flow:**
```
Briefing Text
         ↓
speech.speech(briefing_text)
         ↓
TTS Engine speaks
         ↓
Mark "morning_briefing_delivered" in memory
```

### 2.6 Memory Participation

**What Gets Remembered:**
- Morning briefing delivery timestamp (type: FACT, tag: "morning_briefing")
- Calendar events for today (type: EVENT, extracted from calendar service)
- User's response to briefing (type: CONVERSATION_SUMMARY if long)

**Memory Storage:**
```python
memory.store_event(
    description=f"Morning briefing delivered on {now.date()}",
    event_date=now,
    tags=["morning_briefing"]
)
```

---

## 3. Evening Flow

### 3.1 Evening Detection Logic

**Time Window:** 6:00 PM – 5:00 AM (next day)

**Trigger Conditions:**
1. Application launches within time window
2. No evening check-in has been delivered today
3. User has completed onboarding

**Alternative Trigger:**
- User explicitly says "end of day" or "that's all for today"
- User clicks "End Day" button in UI

### 3.2 Evening Prompt Generation

**Call:**
```python
prompt = briefing_engine.generate_evening_prompt(name="Mahir")
# Output: "Good evening, Boss. Have you completed everything you planned for today?"
```

### 3.3 Question Flow

**Decision Tree:**
```
Evening Prompt Spoken
         ↓
User Response (Speech or Text)
         ↓
    ┌────┴────┐
    │         │
  YES        NO
    │         │
    ↓         ↓
Generate   Ask: "What task remains?"
Success    ↓
Response   User provides unfinished task
    │         │
    └────┬────┘
         ↓
Generate prioritization suggestion
```

### 3.4 Data Collection for Evening

**What's Queried:**
1. **Completed Tasks:** Memory recall of tasks marked as completed today
2. **Pending Tasks:** Memory recall of tasks not completed, not expired
3. **Calendar Events:** Events that occurred today (for context)
4. **Goals:** Current active goals (for motivation)

### 3.5 Memory Update Flow

**If User Reports Completion:**
```python
# Mark today's tasks as completed
tasks = memory.recall("task", memory_types=[MemoryType.TASK])
for task in tasks:
    if not task.metadata.get("completed"):
        task.metadata["completed"] = True
        task.metadata["completed_at"] = datetime.now().isoformat()
        # Update in backend

# Store completion summary
memory.remember(
    content=f"Completed all planned tasks on {now.date()}",
    memory_type=MemoryType.FACT,
    tags=["daily_completion", now.date().isoformat()],
    importance=0.6
)
```

**If User Reports Incomplete Tasks:**
```python
# Store unfinished task for tomorrow
memory.store_task(
    description=unfinished_task,
    due_date=datetime.now() + timedelta(days=1),
    tags=["carried_over", now.date().isoformat()]
)

# Store incomplete day summary
memory.remember(
    content=f"Did not complete all tasks on {now.date()}. Remaining: {unfinished_task}",
    memory_type=MemoryType.FACT,
    tags=["daily_incomplete", now.date().isoformat()],
    importance=0.5
)
```

### 3.6 Conversation Summarization

**Trigger:** After evening check-in completes

**Action:**
```python
# If conversation history exists for today
conversation_messages = get_today_conversation_history()
if len(conversation_messages) > 10:  # Threshold
    memory.summarize_old_memories(
        messages=conversation_messages,
        conversation_id=f"day_{now.date()}"
    )
```

### 3.7 Dashboard Display

**Evening Mode UI:**
- Show evening prompt in main area
- Display completed vs. pending task counts
- Show tomorrow's calendar preview
- Update greeting to evening variant

---

## 4. Conversation Flow

### 4.1 Input Processing Pipeline

```
User Input (Speech or Text)
         ↓
┌─────────────────────────────────────┐
│  PHASE 1: Input Capture            │
├─────────────────────────────────────┤
│  IF speech:                         │
│    - Clap detector triggers         │
│    - speech.listen() captures audio │
│    - Returns text or empty string  │
│  IF text:                           │
│    - Direct from chat input         │
│  IF empty: return (no action)       │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  PHASE 2: Intent Classification    │
├─────────────────────────────────────┤
│  Analyze input for intent type:    │
│  - CALENDAR_QUERY                   │
│  - CALENDAR_ACTION                  │
│  - DOCUMENT_QUERY                   │
│  - MEMORY_QUERY                     │
│  - MEMORY_ACTION                    │
│  - GENERAL_CONVERSATION            │
│  - COMMAND                          │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  PHASE 3: Intent Routing           │
├─────────────────────────────────────┤
│  Route to appropriate handler:      │
│  - CalendarService                 │
│  - DocumentService                  │
│  - MemoryEngine                     │
│  - AI Conversation Engine           │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  PHASE 4: Context Injection         │
├─────────────────────────────────────┤
│  Before LLM call:                   │
│  - Retrieve relevant memories       │
│  - Format as context string         │
│  - Inject into system prompt        │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  PHASE 5: Response Generation      │
├─────────────────────────────────────┤
│  - Call AI engine with context      │
│  - Get response + end_conversation  │
│  - Store interaction in memory      │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  PHASE 6: Output Delivery           │
├─────────────────────────────────────┤
│  - Display in chat interface       │
│  - speech.speech(response)          │
│  - Update UI if action performed   │
└─────────────────────────────────────┘
```

### 4.2 Intent Classification Decision Tree

```
User Input: "What's on my schedule today?"
         ↓
┌─────────────────────────────────────┐
│  KEYWORD MATCHING                   │
├─────────────────────────────────────┤
│  Contains: "schedule", "calendar",  │
│            "events", "appointments"  │
│            "meeting", "plan"         │
└─────────────────────────────────────┘
         ↓
    Intent: CALENDAR_QUERY
         ↓
┌─────────────────────────────────────┐
│  SUB-INTENT CLASSIFICATION          │
├─────────────────────────────────────┤
│  - "today", "now" → get_today      │
│  - "tomorrow" → get_upcoming(1)     │
│  - "this week" → get_upcoming(7)    │
│  - specific date → get_events(date) │
│  - "free", "busy" → is_busy_now     │
│  - "free time" → find_free_time     │
└─────────────────────────────────────┘
         ↓
Calendar Service Call
         ↓
Format Results for User
         ↓
LLM for Natural Language Response
```

```
User Input: "Schedule a meeting at 3 PM"
         ↓
┌─────────────────────────────────────┐
│  KEYWORD MATCHING                   │
├─────────────────────────────────────┤
│  Contains: "schedule", "create",     │
│            "add", "set up" + time   │
└─────────────────────────────────────┘
         ↓
    Intent: CALENDAR_ACTION
         ↓
┌─────────────────────────────────────┐
│  EXTRACT PARAMETERS                 │
├─────────────────────────────────────┤
│  - Title: from context or "Meeting" │
│  - Time: parse "3 PM"               │
│  - Duration: default 1 hour         │
│  - Description: optional            │
└─────────────────────────────────────┘
         ↓
calendar.create_event()
         ↓
Success/Failure Response
```

```
User Input: "Search my documents for Python"
         ↓
┌─────────────────────────────────────┐
│  KEYWORD MATCHING                   │
├─────────────────────────────────────┤
│  Contains: "document", "file",      │
│            "PDF", "search", "find"   │
└─────────────────────────────────────┘
         ↓
    Intent: DOCUMENT_QUERY
         ↓
┌─────────────────────────────────────┐
│  CHECK IF FILE LOADED                │
├─────────────────────────────────────┤
│  IF document in memory:             │
│    - parser.search(keyword)         │
│  IF not loaded:                     │
│    - Ask user to provide file       │
│    - or search recent documents     │
└─────────────────────────────────────┘
         ↓
Return Search Results
```

```
User Input: "Remember that I prefer dark mode"
         ↓
┌─────────────────────────────────────┐
│  KEYWORD MATCHING                   │
├─────────────────────────────────────┤
│  Contains: "remember", "note",      │
│            "save", "store" + fact   │
└─────────────────────────────────────┘
         ↓
    Intent: MEMORY_ACTION (REMEMBER)
         ↓
┌─────────────────────────────────────┐
│  CLASSIFY MEMORY TYPE               │
├─────────────────────────────────────┤
│  - "prefer", "like" → PREFERENCE    │
│  - "goal", "want to" → GOAL         │
│  - "task", "todo" → TASK            │
│  - "project" → PROJECT             │
│  - otherwise → FACT                 │
└─────────────────────────────────────┘
         ↓
memory.store_*()
```

```
User Input: "What did I say about Python?"
         ↓
┌─────────────────────────────────────┐
│  KEYWORD MATCHING                   │
├─────────────────────────────────────┤
│  Contains: "what", "tell me",      │
│            "recall", "find" + topic │
└─────────────────────────────────────┘
         ↓
    Intent: MEMORY_QUERY
         ↓
memory.recall(query="Python")
         ↓
Format Results
         ↓
LLM for Natural Language Response
```

```
User Input: "Summarize this PDF"
         ↓
┌─────────────────────────────────────┐
│  KEYWORD MATCHING                   │
├─────────────────────────────────────┤
│  Contains: "summarize", "summary"   │
│            + "document", "PDF"      │
└─────────────────────────────────────┘
         ↓
    Intent: DOCUMENT_ACTION
         ↓
┌─────────────────────────────────────┐
│  CHECK IF DOCUMENT LOADED           │
├─────────────────────────────────────┤
│  IF loaded:                         │
│    - summarizer.summarize()         │
│  IF not:                            │
│    - Ask for file path              │
└─────────────────────────────────────┘
         ↓
Return Summary
```

```
User Input: "Hello" or "How are you?"
         ↓
┌─────────────────────────────────────┐
│  KEYWORD MATCHING                   │
├─────────────────────────────────────┤
│  Greeting, small talk, general Q    │
└─────────────────────────────────────┘
         ↓
    Intent: GENERAL_CONVERSATION
         ↓
┌─────────────────────────────────────┐
│  CONTEXT INJECTION                  │
├─────────────────────────────────────┤
│  - Retrieve user preferences       │
│  - Retrieve recent context         │
│  - Retrieve current projects       │
└─────────────────────────────────────┘
         ↓
ai.ask_jarvis(context + user_input)
```

### 4.3 When to Search Memory

**Always Search Memory Before LLM Call:**
- For any query (memory recall provides context)
- For any action (check for duplicates, conflicts)
- For calendar actions (check for existing events)

**Memory Search Strategy:**
```python
# Before any LLM call
context = memory.retrieve_context(
    query=user_input,
    limit=5
)

# Inject into AI prompt
system_prompt = f"{base_system_prompt}\n\n{context}"
```

### 4.4 When to Check Calendar

**Calendar Check Triggers:**
1. **Explicit calendar queries:** "What's on my schedule?"
2. **Time-related queries:** "Am I free at 3 PM?"
3. **Event creation:** "Schedule a meeting"
4. **Morning briefing:** Automatic fetch
5. **Afternoon briefing:** Automatic fetch for next event

**Calendar Check Flow:**
```
Intent: CALENDAR_*
         ↓
Check if authenticated
         ↓
    ┌────┴────┐
    │         │
  YES        NO
    │         │
    ↓         ↓
Call API   Trigger OAuth
    │         │
    └────┬────┘
         ↓
Return results
```

### 4.5 When to Search Documents

**Document Search Triggers:**
1. **Explicit document queries:** "Search my PDFs for..."
2. **Summarize requests:** "Summarize the report"
3. **File operations:** "Extract todos from this document"
4. **Knowledge queries:** "What does the document say about X?"

**Document Check Flow:**
```
Intent: DOCUMENT_*
         ↓
Check if document loaded
         ↓
    ┌────┴────┐
    │         │
  YES        NO
    │         │
    ↓         ↓
Perform   Ask user for file
action    or search recent
    │         │
    └────┬────┘
         ↓
Return results
```

### 4.6 When LLM Answers Directly

**Direct LLM Response (No Service Call):**
- Greetings and small talk
- General knowledge questions
- Explanations and advice
- Conversational responses
- When no specific intent is detected

**LLM + Service Response:**
- Calendar queries (LLM formats calendar results)
- Memory queries (LLM formats memory results)
- Document queries (LLM formats document results)

---

## 5. Memory Flow

### 5.1 Remember Flow

```
User Input or System Event
         ↓
┌─────────────────────────────────────┐
│  CLASSIFY MEMORY TYPE              │
├─────────────────────────────────────┤
│  Based on content and keywords:    │
│  - PREFERENCE (user settings)       │
│  - GOAL (long-term objectives)      │
│  - TASK (todos, deadlines)         │
│  - EVENT (calendar events)          │
│  - PROJECT (current work)          │
│  - FACT (general information)       │
│  - SMALL_TALK (greetings, filler)  │
│  - CONVERSATION_SUMMARY (compressed)│
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  EXTRACT METADATA                   │
├─────────────────────────────────────┤
│  - Due date (for tasks/events)     │
│  - Importance score                │
│  - Tags for retrieval              │
│  - Source (user/system)            │
│  - Expiration (if time-sensitive)   │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  DUPLICATE CHECK                    │
├─────────────────────────────────────┤
│  - Search for similar content      │
│  - If duplicate found: skip        │
│  - If unique: proceed             │
└─────────────────────────────────────┘
         ↓
memory.remember(
    content,
    memory_type,
    tags,
    importance,
    metadata
)
         ↓
┌─────────────────────────────────────┐
│  BACKEND STORAGE                   │
├─────────────────────────────────────┤
│  CURRENT: JSONFileBackend          │
│  FUTURE: CogneeBackend              │
└─────────────────────────────────────┘
         ↓
Return Memory object or None
```

### 5.2 Recall Flow

```
Query (user input or system)
         ↓
┌─────────────────────────────────────┐
│  QUERY PROCESSING                  │
├─────────────────────────────────────┤
│  - Extract keywords                │
│  - Identify memory type filter     │
│  - Set result limit                │
└─────────────────────────────────────┘
         ↓
memory.recall(
    query,
    limit=5,
    memory_types=optional_filter
)
         ↓
┌─────────────────────────────────────┐
│  RETRIEVAL STRATEGY                 │
├─────────────────────────────────────┤
│  CURRENT: Keyword matching         │
│  FUTURE: Semantic similarity       │
│          (Cognee embeddings)         │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  RANKING                           │
├─────────────────────────────────────┤
│  - Relevance score                 │
│  - Importance weight               │
│  - Recency (last_accessed)         │
│  - Pinned status boost             │
└─────────────────────────────────────┘
         ↓
Return list[Memory]
```

### 5.3 Forget Flow

```
User Request: "Forget that I have an exam tomorrow"
         ↓
┌─────────────────────────────────────┐
│  PARSE FORGET REQUEST              │
├─────────────────────────────────────┤
│  - Extract description             │
│  - Check for memory_id (explicit)  │
│  - Check force flag                │
└─────────────────────────────────────┘
         ↓
memory.forget(
    memory_id=None,
    description="exam tomorrow",
    force=False
)
         ↓
┌─────────────────────────────────────┐
│  SEARCH MATCHING MEMORIES          │
├─────────────────────────────────────┤
│  - Fuzzy match on description      │
│  - Return candidate memories      │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  PINNED CHECK                      │
├─────────────────────────────────────┤
│  - If pinned AND not force: skip   │
│  - If pinned AND force: delete    │
│  - If not pinned: delete          │
└─────────────────────────────────────┘
         ↓
Delete from backend
         ↓
Return count deleted
```

### 5.4 Summarize Old Memories Flow

```
Conversation Grows (> 10 messages)
         ↓
┌─────────────────────────────────────┐
│  CHECK SUMMARIZATION THRESHOLD      │
├─────────────────────────────────────┤
│  Summarizer.should_summarize()     │
│  Returns True if conversation long │
└─────────────────────────────────────┘
         ↓
memory.summarize_old_memories(
    messages=conversation_history,
    conversation_id="day_2024-06-30"
)
         ↓
┌─────────────────────────────────────┐
│  GENERATE SUMMARY                   │
├─────────────────────────────────────┤
│  - Extract key points              │
│  - Identify decisions made         │
│  - Note tasks created              │
│  - Compress into single memory     │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  STORE SUMMARY                     │
├─────────────────────────────────────┤
│  memory_type: CONVERSATION_SUMMARY │
│  tags: [conversation_id, date]     │
│  importance: 0.6                   │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  DELETE ORIGINAL MESSAGES          │
├─────────────────────────────────────┤
│  - Remove individual small_talk    │
│  - Keep important facts/events     │
└─────────────────────────────────────┘
```

### 5.5 Cognee Integration Path

**Current Architecture:**
```
MemoryEngine
    ↓
MemoryBackend (interface)
    ↓
JSONFileBackend (implementation)
```

**Future Architecture:**
```
MemoryEngine
    ↓
MemoryBackend (interface)
    ↓
CogneeBackend (implementation)
    ↓
Cognee SDK
    ↓
Vector Database (Chroma/Pinecone)
```

**Swap Point:**
```python
# In memory_engine.py, line 40
# CURRENT:
self._backend: MemoryBackend = backend or JSONFileBackend()

# FUTURE (single line change):
self._backend: MemoryBackend = backend or CogneeBackend()
```

**CogneeBackend Implementation Requirements:**
- Implement MemoryBackend interface (add, get, delete, get_all)
- Convert Memory objects to Cognee's graph format
- Use Cognee's embedding API for semantic search
- Map Cognee results back to Memory objects
- Handle vector database connections

**Migration Strategy:**
1. Implement CogneeBackend alongside JSONFileBackend
2. Add feature flag to switch between backends
3. Migrate existing JSON memories to Cognee
4. Test semantic search quality
5. Switch default to CogneeBackend
6. Deprecate JSONFileBackend after validation

---

## 6. Calendar Flow

### 6.1 Calendar in Morning Briefing

```
Morning Briefing Triggered
         ↓
┌─────────────────────────────────────┐
│  CHECK AUTHENTICATION               │
├─────────────────────────────────────┤
│  calendar.auth.get_credentials()    │
│  IF None:                           │
│    - Skip calendar for briefing     │
│    - Show "Calendar: Not Connected" │
│  IF valid:                          │
│    - Proceed to query              │
└─────────────────────────────────────┘
         ↓
calendar.get_today_events()
         ↓
┌─────────────────────────────────────┐
│  CONVERT TO BRIEFING FORMAT         │
├─────────────────────────────────────┤
│  CalendarEvent → CalendarItem      │
│  - Extract title                    │
│  - Format time as "4:00 PM"         │
└─────────────────────────────────────┘
         ↓
Pass to briefing_engine.generate_morning_briefing()
```

### 6.2 Calendar in Dashboard

**Real-Time Updates:**
```
Dashboard Loaded
         ↓
┌�──────────────────────────────────┐│
││  CALENDAR WIDGET INIT             ││
│├──────────────────────────────────┤│
││  - Fetch today's events          ││
││  - Display in list view           ││
││  - Highlight current event       ││
││  - Show next event countdown     ││
│└──────────────────────────────────┘│
         ↓
┌─────────────────────────────────────┐
│  PERIODIC REFRESH (every 5 min)    │
├─────────────────────────────────────┤
│  - calendar.get_today_events()    │
│  - Update widget if changed       │
│  - Trigger notification if new   │
└─────────────────────────────────────┘
```

**Calendar UI Marker:**
- Visual indicator in dashboard showing current status
- Green: Free now
- Red: Busy now (showing current event)
- Yellow: Event starting soon (< 15 min)

### 6.3 Calendar in Chat

**Query Flow:**
```
User: "What's on my schedule?"
         ↓
Intent Classifier: CALENDAR_QUERY
         ↓
calendar.get_today_events()
         ↓
Format results as text
         ↓
LLM generates natural response:
"You have 3 events today:
- CS50 study session at 4:00 PM
- Vocabulary review at 7:00 PM
- Hackathon prep at 9:00 PM"
```

**Action Flow:**
```
User: "Schedule a meeting with John at 3 PM tomorrow"
         ↓
Intent Classifier: CALENDAR_ACTION
         ↓
Extract parameters:
- title: "Meeting with John"
- start_time: tomorrow 3:00 PM
- end_time: tomorrow 4:00 PM (default 1 hour)
         ↓
calendar.create_event(title, start_time, end_time)
         ↓
┌─────────────────────────────────────┐
│  MEMORY INTEGRATION                 │
├─────────────────────────────────────┤
│  memory.store_event(               │
│      description="Meeting with John",│
│      event_date=tomorrow_3pm        │
│  )                                  │
└─────────────────────────────────────┘
         ↓
LLM generates confirmation:
"Done. I've scheduled your meeting with John for tomorrow at 3:00 PM."
```

### 6.4 Calendar in Voice Commands

**Voice Command Patterns:**
- "What's on my calendar?" → Query
- "Am I free at [time]?" → Check availability
- "Schedule [event] at [time]" → Create
- "Move [event] to [time]" → Update
- "Cancel [event]" → Delete
- "When am I free?" → Find free time

**Voice Flow:**
```
User speaks command
         ↓
speech.listen() → text
         ↓
Intent classification
         ↓
Calendar service call
         ↓
speech.speech(response)
```

### 6.5 Calendar Reminders

**Reminder System:**
```
Background Thread (every minute)
         ↓
Check upcoming events (next 15 min)
         ↓
┌─────────────────────────────────────┐
│  FOR EACH UPCOMING EVENT           │
├─────────────────────────────────────┤
│  - Check if already reminded       │
│  - If not:                         │
│    - Generate reminder message     │
│    - speech.speech(reminder)       │
│    - Show notification in UI       │
│    - Mark as reminded in memory    │
└─────────────────────────────────────┘
```

**Reminder Memory:**
```python
memory.remember(
    content=f"Reminder sent for event: {event.title}",
    memory_type=MemoryType.FACT,
    tags=["reminder", event.id],
    expires_at=event.start_time
)
```

---

## 7. Document Flow

### 7.1 Document Loading

```
User provides file path or drags file
         ↓
document_reader.load_document(path)
         ↓
┌─────────────────────────────────────┐
│  FILE TYPE DETECTION               │
├─────────────────────────────────────┤
│  - .pdf → _load_pdf()              │
│  - .docx → _load_docx()            │
│  - .txt → _load_txt()              │
│  - .md → _load_markdown()          │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  TEXT EXTRACTION                    │
├─────────────────────────────────────┤
│  - Extract full text               │
│  - Extract metadata                │
│  - Extract headings (if available) │
│  - Count words/pages              │
└─────────────────────────────────────┘
         ↓
Return Document object
```

### 7.2 Document to Memory Conversion

```
Document Loaded
         ↓
┌─────────────────────────────────────┐
│  AUTOMATIC MEMORY STORAGE          │
├─────────────────────────────────────┤
│  memory.remember(                   │
│      content=f"Document loaded: {path}",│
│      memory_type=MemoryType.FACT,  │
│      tags=["document", filename]   │
│  )                                  │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  EXTRACT KEY POINTS (OPTIONAL)      │
├─────────────────────────────────────┤
│  parser.extract_key_points(doc)    │
│  - Store each as separate memory   │
│  - Type: FACT or TASK              │
│  - Tags: [document_name, "key_point"]│
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  EXTRACT TODOS (OPTIONAL)           │
├─────────────────────────────────────┤
│  parser.extract_todos(doc)          │
│  - Store each as TASK memory       │
│  - Include priority from doc      │
│  - Tags: [document_name, "todo"]    │
└─────────────────────────────────────┘
```

### 7.3 Document Search

```
User: "Search my documents for Python"
         ↓
Intent: DOCUMENT_QUERY
         ↓
┌─────────────────────────────────────┐
│  CHECK LOADED DOCUMENTS             │
├─────────────────────────────────────┤
│  - Maintain list of recent docs    │
│  - In memory or on disk?           │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  SEARCH STRATEGY                    │
├─────────────────────────────────────┤
│  IF document in memory:            │
│    - parser.search(doc, keyword)   │
│  IF document on disk:               │
│    - Load document                  │
│    - parser.search(doc, keyword)   │
│  IF no specific document:           │
│    - Search all recent documents   │
│    - Aggregate results             │
└─────────────────────────────────────┘
         ↓
Return SearchResult object
         ↓
LLM formats natural response
```

### 7.4 Document Summarization

```
User: "Summarize this document"
         ↓
Intent: DOCUMENT_ACTION (SUMMARIZE)
         ↓
┌─────────────────────────────────────┐
│  CHECK DOCUMENT LOADED              │
├─────────────────────────────────────┤
│  IF loaded:                         │
│    - summarizer.summarize(doc)     │
│  IF not:                            │
│    - Ask for file path             │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  SUMMARY GENERATION                 │
├─────────────────────────────────────┤
│  - Extractive summarization        │
│  - Select top N sentences          │
│  - Extract key points              │
│  - Estimate reading time           │
└─────────────────────────────────────┘
         ↓
Return DocumentSummary object
         ↓
┌─────────────────────────────────────┐
│  MEMORY INTEGRATION                 │
├─────────────────────────────────────┤
│  memory.remember(                   │
│      content=f"Document summarized: {title}",│
│      memory_type=MemoryType.FACT,  │
│      tags=["document", "summary"]  │
│  )                                  │
└─────────────────────────────────────┘
```

### 7.5 Document as Searchable Memory

**Indexing Strategy:**
```
Document Loaded
         ↓
┌─────────────────────────────────────┐
│  CHUNKING (for large documents)     │
├─────────────────────────────────────┤
│  - Split into sections             │
│  - Each section = separate memory  │
│  - Link via metadata (doc_id)      │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  EMBEDDING (Future with Cognee)     │
├─────────────────────────────────────┤
│  - Generate embeddings for chunks  │
│  - Store in vector database        │
│  - Enable semantic search          │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  RETRIEVAL                         │
├─────────────────────────────────────┤
│  - User queries memory             │
│  - Search includes document chunks │
│  - Return relevant sections       │
│  - Cite source document           │
└─────────────────────────────────────┘
```

**Current Implementation (Keyword-based):**
- Store document title and key points as memories
- Tag with document name for filtering
- Search via memory.recall()

**Future Implementation (Semantic):**
- Use Cognee to embed document chunks
- Semantic search across all documents
- Return most relevant passages with citations

---

## 8. Error Handling

### 8.1 Internet Unavailable

**Detection:**
- Connection timeout on API calls
- HTTP 502/503/504 errors
- DNS resolution failures

**Graceful Degradation:**

| Module | Offline Behavior | User Experience |
|--------|-----------------|----------------|
| AI Conversation | Use cached responses or error message | "I'm having trouble reaching my reasoning systems right now, Boss." |
| Calendar | Use cached events from memory | "Showing last known schedule. Calendar sync unavailable." |
| Document | Local file operations still work | No change (documents are local) |
| Memory | Local JSON backend unaffected | No change |

**Retry Strategy:**
- Exponential backoff: 1s, 2s, 4s, 8s, 16s
- Max 5 retries before giving up
- Background thread retries periodically

### 8.2 Calendar Authentication Fails

**Failure Modes:**
- credentials.json missing
- OAuth flow interrupted
- Token expired and refresh fails
- API quota exceeded

**Handling:**

```
Calendar Service Call
         ↓
┌─────────────────────────────────────┐
│  CHECK AUTHENTICATION               │
├─────────────────────────────────────┤
│  IF credentials missing:            │
│    - Show "Calendar: Not Connected" │
│    - Offer to set up credentials   │
│  IF token expired:                  │
│    - Attempt refresh                │
│    - IF refresh fails: trigger OAuth│
│  IF OAuth fails:                    │
│    - Show error message            │
│    - Log error                     │
│    - Allow retry                   │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  FALLBACK TO MEMORY                 │
├─────────────────────────────────────┤
│  - Search memory for cached events │
│  - Display with "Last synced" label │
│  - Allow manual refresh            │
└─────────────────────────────────────┘
```

**UI Indicators:**
- Red badge on calendar widget
- Tooltip: "Calendar: Authentication required"
- Setup button in settings

### 8.3 Memory Backend Unavailable

**Failure Modes:**
- JSON file corrupted
- File permissions error
- Disk full
- Cognee connection failed (future)

**Handling:**

```
Memory Operation
         ↓
┌─────────────────────────────────────┐
│  TRY OPERATION                      │
├─────────────────────────────────────┤
│  try:                               │
│    - memory.remember()              │
│  except Exception:                  │
│    - Log error                      │
│    - Return None (graceful fail)   │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  RECOVERY MODE                      │
├─────────────────────────────────────┤
│  - Create new empty backend         │
│  - Migrate recoverable data        │
│  - Notify user of data loss        │
│  - Continue in degraded mode       │
└─────────────────────────────────────┘
```

**User Notification:**
- "Memory system encountered an error. Some data may be unavailable."
- Show in status bar
- Log full error for debugging

### 8.4 LLM Fails

**Failure Modes:**
- API key invalid
- Rate limit exceeded
- Service outage
- Invalid response format

**Handling:**

```
AI Call
         ↓
┌─────────────────────────────────────┐
│  TRY API CALL                       │
├─────────────────────────────────────┤
│  try:                               │
│    - ask_jarvis(user_input)         │
│  except Exception:                  │
│    - Return ERROR_RESPONSE          │
│    - Log error                      │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  FALLBACK RESPONSES                 │
├─────────────────────────────────────┤
│  - "I'm having trouble reaching    │
│    my reasoning systems"            │
│  - "Let me try that again"          │
│  - Suggest text-only mode          │
└─────────────────────────────────────┘
```

**Rate Limit Handling:**
- Detect 429 status code
- Wait specified retry-after
- Queue requests during limit
- Notify user of delay

### 8.5 Speech Recognition Fails

**Failure Modes:**
- Microphone not accessible
- SpeechRecognition API error
- Audio too quiet/noisy
- Network error (Google Speech API)

**Handling:**

```
Speech Input Request
         ↓
┌─────────────────────────────────────┐
│  TRY MICROPHONE ACCESS              │
├─────────────────────────────────────┤
│  try:                               │
│    - speech.listen()               │
│  except Exception:                  │
│    - Log error                      │
│    - Show "Mic unavailable"         │
│    - Fall back to text input        │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  FALLBACK OPTIONS                   │
├─────────────────────────────────────┤
│  - Text input box in UI            │
│  - Keyboard shortcut to activate   │
│  - "Type your message instead"     │
└─────────────────────────────────────┘
```

**Audio Quality Issues:**
- If recording returns None: "Sorry, I couldn't understand."
- If recognition fails: "Sorry, I couldn't understand."
- Allow retry without re-triggering clap

### 8.6 Text-to-Speech Fails

**Failure Modes:**
- pyttsx3 initialization fails
- Audio device unavailable
- Engine runtime error

**Handling:**

```
Speech Output Request
         ↓
┌─────────────────────────────────────┐
│  TRY TTS                            │
├─────────────────────────────────────┤
│  try:                               │
│    - speech.speech(text)            │
│  except Exception:                  │
│    - Log error                      │
│    - Display text in UI only       │
│    - Show "Audio unavailable"      │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│  FALLBACK MODE                      │
├─────────────────────────────────────┤
│  - Text-only mode                  │
│  - Visual indicators for audio     │
│  - Option to re-enable in settings │
└─────────────────────────────────────┘
```

---

## 9. Future Expansion

### 9.1 Extension Points

**1. New Service Integration**

**Pattern:**
```
new_service/
├── __init__.py
├── service.py          # Main service class
├── models.py           # Data models
├── auth.py             # If authentication needed
└── utils.py            # Helper functions
```

**Integration Steps:**
1. Implement service with clean API
2. Add to requirements.txt
3. Add intent classifier rules in conversation flow
4. Add routing in orchestrator
5. Add UI widget if needed
6. Add memory integration hooks

**Example: Email Service**
```python
# email_service.py
class EmailService:
    def send_email(self, to, subject, body): ...
    def get_unread(self): ...
    def search_emails(self, query): ...

# Integration
# 1. Add to intent classifier:
#    - "send email" → EMAIL_ACTION
#    - "check emails" → EMAIL_QUERY
# 2. Add to orchestrator routing
# 3. Add memory hooks: remember_email(), recall_emails()
```

**2. New Memory Types**

**Pattern:**
```python
# In memory_models.py
class MemoryType(Enum):
    # ... existing types ...
    EMAIL = "email"           # New type
    CONTACT = "contact"       # New type
    LOCATION = "location"     # New type
```

**Integration:**
- Add to MemoryType enum
- Add convenience method in MemoryEngine:
  ```python
  def store_email(self, subject, sender, date): ...
  def store_contact(self, name, email, phone): ...
  ```
- Update retrieval logic if needed
- No changes to backend interface

**3. New Briefing Types**

**Pattern:**
```python
# In briefing_engine.py
def generate_weekly_briefing(name, now): ...
def generate_project_briefing(project_name, now): ...
```

**Integration:**
- Add new function to briefing_engine.py
- Add trigger condition in orchestrator
- Add UI display logic
- No changes to existing briefings

**4. New UI Widgets**

**Pattern:**
```
ui/
├── widgets/
│   ├── calendar_widget.py    # Existing
│   ├── email_widget.py       # New
│   └── weather_widget.py     # New
```

**Integration:**
- Create widget following existing pattern
- Add to main window layout
- Connect to service via signals/slots
- Add to dashboard configuration

**5. New Voice Commands**

**Pattern:**
```python
# In intent classifier
VOICE_COMMANDS = {
    "send email": EMAIL_ACTION,
    "check weather": WEATHER_QUERY,
    "play music": MUSIC_ACTION,
}
```

**Integration:**
- Add command pattern to classifier
- Add service call in routing
- Add response formatting
- Test with speech recognition

### 9.2 Plugin Architecture (Future)

**Plugin Interface:**
```python
class JarvisPlugin:
    def __init__(self, memory_engine, config): ...
    def get_intents(self) -> List[str]: ...
    def handle_intent(self, intent: str, params: dict): ...
    def get_ui_widget(self) -> Optional[QWidget]: ...
    def on_startup(self): ...
    def on_shutdown(self): ...
```

**Plugin Loading:**
```python
# In main.py
plugins_dir = Path("plugins")
for plugin_file in plugins_dir.glob("*.py"):
    plugin = load_plugin(plugin_file)
    plugin.register(orchestrator)
```

**Benefits:**
- No core code changes for new features
- Community can contribute plugins
- Easy enable/disable per plugin
- Isolated testing

### 9.3 Configuration-Driven Features

**config.yaml:**
```yaml
features:
  calendar:
    enabled: true
    auto_sync: true
    reminders: true
  
  documents:
    enabled: true
    auto_index: true
  
  email:
    enabled: false  # Not yet implemented
  
  weather:
    enabled: false
```

**Feature Flags:**
```python
# In orchestrator
if config.get("features.calendar.enabled"):
    calendar_service = CalendarService()
else:
    calendar_service = None
```

**Benefits:**
- Easy A/B testing
- Gradual feature rollout
- User customization
- Debugging isolation

### 9.4 Web Dashboard (Future)

**API Layer:**
```python
# api.py
from fastapi import FastAPI
from jarvis.orchestrator import JarvisOrchestrator

app = FastAPI()
orchestrator = JarvisOrchestrator()

@app.post("/chat")
async def chat(message: str):
    return orchestrator.process_input(message)

@app.get("/calendar")
async def get_calendar():
    return orchestrator.calendar_service.get_today_events()
```

**Benefits:**
- Remote access
- Mobile companion app
- Integration with other services
- Webhook support

---

## 10. Master Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         J.A.R.V.I.S.                            │
│                      Desktop Application                        │
└─────────────────────────────────────────────────────────────────┘
                                  │
                    ┌─────────────┴─────────────┐
                    │                           │
            ┌───────▼────────┐          ┌──────▼──────┐
            │   PySide6 UI   │          │  Clap Detector│
            │   (MainWindow) │          │   (Thread)    │
            └───────┬────────┘          └──────┬──────┘
                    │                           │
        ┌───────────┼───────────┐               │
        │           │           │               │
  ┌─────▼─────┐ ┌─▼────────┐ ┌─▼────────┐     │
  │  Chat UI  │ │ Dashboard│ │Settings  │     │
  └─────┬─────┘ └─┬────────┘ └─┬────────┘     │
        │          │           │              │
        └──────────┼───────────┘              │
                   │                          │
        ┌──────────▼──────────┐              │
        │   Orchestrator      │◄─────────────┘
        │  (Central Controller)│
        └──────────┬──────────┘
                   │
    ┌──────────────┼──────────────┬──────────────┬─────────────┐
    │              │              │              │             │
┌───▼────┐   ┌────▼────┐   ┌────▼────┐   ┌────▼────┐  ┌────▼────┐
│ Speech │   │   AI    │   │ Memory  │   │Calendar │  │ Document │
│ Engine │   │ Engine  │   │ Engine  │   │ Service │  │ Service │
└───┬────┘   └────┬────┘   └────┬────┘   └────┬────┘  └────┬────┘
    │             │             │             │            │
    │             │             │             │            │
┌───▼────┐   ┌────▼────┐   ┌────▼────┐   ┌────▼────┐  ┌────▼────┐
│  TTS   │   │ OpenAI  │   │ Memory  │   │ Google  │  │  PDF    │
│  STT   │   │  API     │   │ Backend │   │ Calendar│  │  DOCX   │
└────────┘   └─────────┘   └─────────┘   └─────────┘  └─────────┘
                                   │
                            ┌──────▼──────┐
                            │ JSON / Cognee│
                            │  Storage     │
                            └─────────────┘

═════════════════════════════════════════════════════════════════════

DATA FLOW ARROWS:

User Input (Voice/Text)
    ↓
Clap Detector → Speech.listen() → Text
    ↓
Orchestrator.receive_input(text)
    ↓
Intent Classifier
    ↓
┌──────────┬──────────┬──────────┬──────────┐
│          │          │          │          │
▼          ▼          ▼          ▼          ▼
Memory    Calendar   Document   AI        General
Recall     Query      Search     Call      Fallback
│          │          │          │          │
└──────────┴──────────┴──────────┴──────────┘
    ↓
Context Assembly
    ↓
AI.ask_jarvis(context + input)
    ↓
Response Generation
    ↓
┌──────────┬──────────┐
│          │          │
▼          ▼          ▼
Display    Speech     Memory
in UI      speak()    store()
│          │          │
└──────────┴──────────┘

═════════════════════════════════════════════════════════════════════

SERVICE INTERACTIONS:

Morning Briefing Flow:
Orchestrator → Calendar.get_today_events()
Orchestrator → Memory.recall("yesterday")
Orchestrator → BriefingEngine.generate_morning_briefing()
Orchestrator → Speech.speech(briefing)
Orchestrator → Memory.store_event("briefing delivered")

Evening Flow:
Orchestrator → BriefingEngine.generate_evening_prompt()
Orchestrator → Speech.speech(prompt)
User Response → Orchestrator
Orchestrator → Memory.recall("tasks today")
Orchestrator → BriefingEngine.generate_end_of_day_response()
Orchestrator → Memory.store_task(unfinished) OR Memory.store_completion()

Calendar Integration:
User Query → Orchestrator → Calendar.get_today_events()
Orchestrator → AI.format_response()
Orchestrator → Speech.speech(response)
Orchestrator → Memory.store_event(event)

Document Integration:
User provides file → Orchestrator → DocumentReader.load_document()
Orchestrator → DocumentParser.extract_key_points()
Orchestrator → Memory.remember(key_points)
User query → Orchestrator → DocumentParser.search()
Orchestrator → AI.format_response()

Memory Integration:
All services → Memory.remember() (store results)
All queries → Memory.recall() (provide context)
Periodic → Memory.run_maintenance() (cleanup)

═════════════════════════════════════════════════════════════════════

ERROR HANDLING FLOW:

Any Service Call
    ↓
Try Block
    ↓
Success → Return Result
    ↓
Exception
    ↓
Log Error
    ↓
┌──────────────┬──────────────┬──────────────┐
│              │              │              │
▼              ▼              ▼              ▼
Graceful      Fallback       User          Retry
Degradation   Response       Notification  (if applicable)
│              │              │              │
└──────────────┴──────────────┴──────────────┘
    ↓
Continue Operation (if possible)
```

---

## Appendix A: Module Responsibilities

| Module | Responsibility | Dependencies |
|--------|---------------|--------------|
| **main.py** | Application entry point | PySide6 |
| **ui/** | All PySide6 widgets and windows | PySide6 |
| **speech.py** | TTS and STT | pyttsx3, sounddevice, SpeechRecognition |
| **ai.py** | LLM conversation | OpenAI |
| **briefing/** | Time-aware greetings and briefings | None (standalone) |
| **memory/** | Persistent storage and retrieval | None (JSON) / Cognee (future) |
| **google_calendar/** | Google Calendar API | google-api-python-client |
| **document/** | Document reading and parsing | pypdf, python-docx |
| **orchestrator.py** | Central coordination (TO BE CREATED) | All services |

---

## Appendix B: Integration Checklist

**Phase 1: Core Integration**
- [ ] Create Orchestrator class
- [ ] Implement intent classifier
- [ ] Wire speech to orchestrator
- [ ] Wire chat UI to orchestrator
- [ ] Wire AI to orchestrator
- [ ] Wire memory to orchestrator

**Phase 2: Service Integration**
- [ ] Wire calendar to orchestrator
- [ ] Wire documents to orchestrator
- [ ] Wire briefing to orchestrator
- [ ] Implement calendar in morning briefing
- [ ] Implement memory in morning briefing
- [ ] Implement evening flow with memory

**Phase 3: UI Integration**
- [ ] Add calendar widget to dashboard
- [ ] Add document upload to UI
- [ ] Add memory viewer to UI
- [ ] Add settings panel
- [ ] Add error notifications

**Phase 4: Polish**
- [ ] Add loading states
- [ ] Add error recovery
- [ ] Add offline mode
- [ ] Performance optimization
- [ ] User testing

---

## Appendix C: Key Design Decisions

**1. Why Orchestrator Pattern?**
- Centralizes routing logic
- Decouples UI from services
- Enables easy testing
- Simplifies error handling

**2. Why Memory-First?**
- Single source of truth
- Enables context-aware conversations
- Survives service failures
- Future-proofs for Cognee

**3. Why Service Isolation?**
- Each service independently testable
- Easy to swap implementations
- Clear boundaries
- Parallel development

**4. Why Intent Classification?**
- Natural language understanding
- Flexible command parsing
- Extensible without code changes
- Better user experience

**5. Why Graceful Degradation?**
- Voice assistants must always respond
- Network failures are common
- Partial functionality better than none
- Professional user experience

---

**Document Status:** Complete  
**Next Step:** Implement Orchestrator class based on this architecture  
**Estimated Integration Time:** 2-3 days for core, 1 week for full polish
