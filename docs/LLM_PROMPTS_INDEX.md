# LLM system prompts — where they live

All primary **system** strings for Ollama chat live in [`app/prompts.py`](../app/prompts.py) unless noted. User/context blocks are built in [`app/llm.py`](../app/llm.py) and task-specific modules (discuss, recommend, memory).

| Feature / job | System prompt (read here) | User/context assembly |
|---------------|---------------------------|------------------------|
| **Turn planning** (legacy planner) | `PLAN_SYSTEM` in `app/prompts.py` | `app/llm.py` — `parse_with_retry` / plan turn |
| **Intent classification** | `INTENT_SYSTEM` in `app/prompts.py` | `app/llm.py` |
| **Catalog What next?** (discover new books) | `get_recommend_system()` / `get_recommend_stream_system()` → `RECOMMEND_*` | `app/llm.py` — candidates from retrieve/rerank + read taste block |
| **Catalog explain** (after vector picks) | `get_recommend_explain_system()` / stream variant | `app/llm.py` |
| **Backlog What next?** (saved TBR only) | `get_backlog_recommend_system()` / `get_backlog_recommend_stream_system()` → `BACKLOG_RECOMMEND_*` | `app/llm.py` — `_build_backlog_user_prompt` (ranked candidates, reader state, read memory) |
| **Discuss / follow-up** (picks, justify, Q&A) | `get_discuss_system()` / `get_discuss_stream_system()` → `DISCUSS_*` + sub-mode addenda | `app/llm.py` — `_discuss_books_prompt`; card path in `app/telegram_card_adapter.py` |
| **Rec query decompose** (catalog search facets) | `get_rec_query_decompose_system()` → `REC_QUERY_DECOMPOSE_SYSTEM` | `app/llm.py` |
| **Photo/spine OCR cleanup** | `ENRICH_SYSTEM` / `_CLEANER_SYSTEM` | `app/catalog_enrichment.py`, `app/photo_import_preview.py` |

**Shared blocks** (injected into many prompts above):

- `bot_capabilities_block()` — what the bot can/can’t do in follow-ups  
- `follow_up_rules_block()` — good vs bad closing questions  
- `REC_BLURB_QUALITY_RULES` — evidence, English catalog, paragraph style  

**Not LLM system prompts but shape the reply:**

- Backlog post-process (pinned intro, pick pool): `app/backlog_postprocess.py`  
- Discuss guards / stubs: `app/observability.py`  
- Memory Synthesis section assembly: `app/memory_retrieve.py` (`ensure_memory_raw_section`, etc.)

Context payloads worth reading alongside prompts:

- Reader snapshot for backlog: `app/reader_state.py` + cached `profile_json.reader_state_v1`  
- Discuss read context: `build_read_context_section_for_discuss` in `app/memory_retrieve.py`  
- Conversation + last rec list: `app/context.py` — `build_conversation_context`
