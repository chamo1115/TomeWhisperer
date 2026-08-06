"""M1.68 Phase 4 — plain paste import (titles only)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.action_runner import run_action_plan
from app.nodes.intake import intake_node
from app.onboarding import (
    MAX_IMPORT_TITLES,
    infer_import_target,
    looks_like_annotated_paste,
    looks_like_paste_import,
    parse_combined_import,
    parse_import_entries,
    parse_plain_import_titles,
    render_welcome,
)

pytestmark = pytest.mark.usefixtures("bind_stores")


# --- Detection & parsing ---


def test_looks_like_paste_import_multiline():
    msg = "Dune\nThe Martian\nProject Hail Mary"
    assert looks_like_paste_import(msg)


def test_looks_like_paste_import_comma_three_titles():
    assert looks_like_paste_import("Dune, The Martian, Project Hail Mary")


def test_looks_like_paste_import_bullets_and_by_author():
    msg = "- Dune by Frank Herbert\n- The Martian by Andy Weir"
    assert looks_like_paste_import(msg)
    titles, _ = parse_plain_import_titles(msg)
    assert "Dune by Frank Herbert" in titles
    assert "The Martian by Andy Weir" in titles


def test_parse_plain_import_strips_iphone_checklist():
    msg = "- [x] Fahrenheit 451 by Ray Bradbury\n- [x] Dune by Frank Herbert"
    titles, _ = parse_plain_import_titles(msg)
    assert titles == ["Fahrenheit 451 by Ray Bradbury", "Dune by Frank Herbert"]


def test_parse_plain_import_skips_want_to_read_section_header():
    msg = (
        "WANT TO READ\n\n"
        "- [ ] Brothers Karamazov by Fyodor Dostoyevsky\n"
        "- [ ] Anna Kanerina by Leo Tolstoy\n"
        "- [ ] Why Fish Don't Exist by Lulu Miller"
    )
    titles, _ = parse_plain_import_titles(msg)
    assert "TO READ" not in titles
    assert "To Read" not in titles
    assert len(titles) == 3
    assert any("Brothers Karamazov" in t for t in titles)


def test_parse_plain_import_skips_to_read_checklist_subheader():
    msg = (
        "Want to read:\n"
        "- [ ] To Read\n"
        "- [ ] Dune by Frank Herbert\n"
        "- [ ] Hyperion by Dan Simmons"
    )
    titles, _ = parse_plain_import_titles(msg)
    assert "To Read" not in titles
    assert len(titles) == 2


def test_parse_combined_import_splits_read_and_want_sections():
    from app.onboarding import parse_combined_import

    msg = (
        "HAVE READ\n"
        "- [x] Animal Farm by George Orwell\n"
        "- [x] Dune by Frank Herbert\n"
        "WANT TO READ\n"
        "- [ ] Hyperion by Dan Simmons\n"
        "- [ ] Foundation by Isaac Asimov"
    )
    combined = parse_combined_import(msg)
    assert combined.is_combined
    read_titles = [e.fragment for e in combined.read_entries]
    want_titles = [e.fragment for e in combined.want_entries]
    assert len(read_titles) == 2
    assert len(want_titles) == 2
    assert any("Animal Farm" in t for t in read_titles)
    assert any("Hyperion" in t for t in want_titles)


@pytest.mark.asyncio
async def test_intake_routes_combined_paste_to_import_both(test_store):
    from app.onboarding import parse_combined_import

    msg = (
        "HAVE READ\n"
        "- [x] Animal Farm by George Orwell\n"
        "- [x] Dune by Frank Herbert\n"
        "WANT TO READ\n"
        "- [ ] Hyperion by Dan Simmons\n"
        "- [ ] Foundation by Isaac Asimov"
    )
    combined = parse_combined_import(msg)
    assert combined.is_combined

    state = await intake_node(
        {
            "phone": "+15559999350",
            "user_msg": msg,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_both"]
    assert len(state["entities"]["import_read_entries"]) == 2
    assert len(state["entities"]["import_want_entries"]) == 2


def test_infer_import_target_want_to_read_header():
    assert infer_import_target("WANT TO READ\nDune\nHyperion") == "want"


def test_infer_import_target_checked_checklist_is_read():
    msg = (
        "- [x] Sophie's World by Josteen Gardner\n"
        "- [x] Ishmael by Daniel Quinn\n"
        "- [x] Crime and Punishment by Fyodor Dostoyevsky"
    )
    assert infer_import_target(msg) == "read"


def test_infer_import_target_unchecked_checklist_is_want():
    msg = (
        "WANT TO READ\n"
        "- [ ] Brothers Karamazov by Fyodor Dostoyevsky\n"
        "- [ ] Dune by Frank Herbert"
    )
    assert infer_import_target(msg) == "want"


def test_parse_plain_import_splits_title_author_note():
    from app.onboarding import parse_import_entries

    msg = (
        "- [x] The Martian by Andy Weir - loved the science\n"
        "- [x] Dune by Frank Herbert - epic worldbuilding"
    )
    entries, _ = parse_import_entries(msg)
    assert len(entries) == 2
    assert entries[0].fragment == "The Martian by Andy Weir"
    assert entries[0].read_note == "loved the science"
    assert entries[1].read_note == "epic worldbuilding"


def test_looks_like_paste_import_rejects_compound_log_rec():
    msg = "I finished Dune. What should I read next?"
    assert not looks_like_paste_import(msg)


def test_looks_like_paste_import_rejects_single_title():
    assert not looks_like_paste_import("Dune")


def test_looks_like_paste_import_accepts_two_comma_titles_with_want_prefix():
    assert looks_like_paste_import("To read: Dune, The Martian")


def test_looks_like_annotated_paste_em_dash():
    msg = "Dune — loved the worldbuilding\nThe Martian"
    assert looks_like_annotated_paste(msg)
    assert looks_like_paste_import(msg)


def test_looks_like_annotated_paste_paren_note():
    msg = "Siddhartha (beautiful but slow)\nDune"
    assert looks_like_annotated_paste(msg)


def test_infer_import_target_want_prefix():
    assert infer_import_target("To read: Dune, Hyperion") == "want"
    assert infer_import_target("want list:\nDune\nHyperion") == "want"


def test_infer_import_target_read_default():
    assert infer_import_target("Dune\nThe Martian") == "read"


def test_parse_plain_import_truncates_at_max():
    lines = [f"Book Title {i}" for i in range(55)]
    msg = "\n".join(lines)
    titles, truncated = parse_plain_import_titles(msg)
    assert len(titles) == MAX_IMPORT_TITLES
    assert truncated is True


def test_default_welcome_leads_with_notes_paste():
    text = render_welcome("default")
    assert "paste" in text.lower()
    assert "Notes" in text
    assert "reading memory" in text
    assert "Goodreads" not in text


# --- Intake routing ---


@pytest.mark.asyncio
async def test_intake_routes_multiline_paste_to_import_reads(test_store):
    state = await intake_node(
        {
            "phone": "+15559999300",
            "user_msg": "Dune\nThe Martian\nProject Hail Mary",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_reads"]
    assert state["intent"] == "add_read"
    assert len(state["entities"]["import_titles"]) == 3


@pytest.mark.asyncio
async def test_intake_routes_want_paste_to_import_wants(test_store):
    state = await intake_node(
        {
            "phone": "+15559999301",
            "user_msg": "To read: Dune, Hyperion, Foundation",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_wants"]
    assert state["intent"] == "add_want"
    assert state["entities"]["import_target"] == "want"


@pytest.mark.asyncio
async def test_intake_paste_before_find_book_with_linky_want_header(test_store):
    """TW-REG-086: paste import must win over find_book when headers overlap."""
    msg = (
        "where to get next:\n"
        "- [ ] Hyperion by Dan Simmons\n"
        "- [ ] Foundation by Isaac Asimov"
    )
    state = await intake_node(
        {
            "phone": "+15559999304",
            "user_msg": msg,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_wants"]


@pytest.mark.asyncio
async def test_intake_demo_script_paste_routes_to_import_both(test_store):
    msg = (
        "Books I've finished recently:\n"
        "Dune (absolutely loved it)\n"
        "Project Hail Mary (also incredible)\n"
        "The Elegant Universe (DNF around halfway)\n"
        "Need to get to:\n"
        "Hyperion\n"
        "River of Doubt\n"
        "Code of Capital because Martin recommended it"
    )
    state = await intake_node(
        {
            "phone": "+15559999305",
            "user_msg": msg,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_both"]


@pytest.mark.asyncio
async def test_intake_compound_karamazov_shorter_fast_path(test_store):
    msg = "I finished brothers karamazov and wanted something shorter"
    state = await intake_node(
        {
            "phone": "+15559999306",
            "user_msg": msg,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["recommend", "log_read"]
    assert state["entities"].get("title") == "brothers karamazov"


@pytest.mark.asyncio
async def test_intake_annotated_paste_routes_to_import_reads(test_store):
    state = await intake_node(
        {
            "phone": "+15559999302",
            "user_msg": "Dune — loved it\nThe Martian",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_reads"]
    assert len(state["entities"]["import_titles"]) == 2
    assert state["entities"]["import_entries"][0]["read_note"] == "loved it"


@pytest.mark.asyncio
async def test_intake_compound_not_paste_import(test_store):
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        state = await intake_node(
            {
                "phone": "+15559999303",
                "user_msg": "I finished Dune. What should I read next?",
                "conversation_context": "",
                "parse_fail": False,
                "book_ids_recommended": [],
            }
        )
    assert state["action_plan"] == ["recommend", "log_read"]
    assert state["entities"].get("title") == "Dune"
    mock_plan.assert_not_awaited()


# --- Action runner ---


@pytest.mark.asyncio
async def test_run_import_reads_logs_catalog_books(test_store):
    phone = "+15559999310"
    titles = ["Dune", "The Martian", "Project Hail Mary"]
    reply, _ = await run_action_plan(
        {
            "phone": phone,
            "user_msg": "\n".join(titles),
            "action_plan": ["import_reads"],
            "entities": {"import_titles": titles, "import_truncated": False},
            "read_list": [],
        },
        test_store,
    )
    assert "Added 3 book(s) to Reading Memory (read list)." in reply
    read_list = await test_store.get_read_list(phone)
    assert len(read_list) == 3


@pytest.mark.asyncio
async def test_run_import_reads_truncation_message(test_store):
    phone = "+15559999311"
    titles = [f"Unknown Book {i}" for i in range(MAX_IMPORT_TITLES)]
    reply, _ = await run_action_plan(
        {
            "phone": phone,
            "user_msg": "paste",
            "action_plan": ["import_reads"],
            "entities": {"import_titles": titles, "import_truncated": True},
            "read_list": [],
        },
        test_store,
    )
    assert f"Imported first {MAX_IMPORT_TITLES} books" in reply
    assert "paste again" in reply


@pytest.mark.asyncio
async def test_run_import_wants_adds_to_want_list(test_store):
    phone = "+15559999312"
    titles = ["Dune", "The Martian"]
    reply, _ = await run_action_plan(
        {
            "phone": phone,
            "user_msg": "To read: Dune, The Martian",
            "action_plan": ["import_wants"],
            "entities": {
                "import_titles": titles,
                "import_truncated": False,
                "import_target": "want",
            },
            "read_list": [],
        },
        test_store,
    )
    assert "want list" in reply.lower()
    want_ids = await test_store.get_want_list_ids(phone)
    assert len(want_ids) == 2


@pytest.mark.asyncio
async def test_run_import_wants_adds_custom_titles(test_store):
    phone = "+15559999314"
    titles = ["Obscure Indie Novel XYZ", "Another Unknown Title ABC"]
    reply, _ = await run_action_plan(
        {
            "phone": phone,
            "user_msg": "Want to read:\n" + "\n".join(titles),
            "action_plan": ["import_wants"],
            "entities": {
                "import_titles": titles,
                "import_truncated": False,
                "import_target": "want",
            },
            "read_list": [],
        },
        test_store,
    )
    assert "saved them anyway" in reply.lower()
    want_list = await test_store.get_want_list(phone)
    assert len(want_list) == 2
    want_titles = {item["title"] for item in want_list}
    assert "Obscure Indie Novel XYZ" in want_titles
    assert "Another Unknown Title ABC" in want_titles


@pytest.mark.asyncio
async def test_run_import_reads_persists_ratings(test_store):
    phone = "+15559999320"
    from app.paste_import import parse_combined_import, import_entries_to_dicts

    msg = "Loved Dune.\nDidn't really enjoy Foundation."
    combined = parse_combined_import(msg)
    entries = import_entries_to_dicts(combined.read_entries, for_want=False)
    reply, _ = await run_action_plan(
        {
            "phone": phone,
            "user_msg": msg,
            "action_plan": ["import_reads"],
            "entities": {
                "import_titles": [e["fragment"] for e in entries],
                "import_entries": entries,
                "import_truncated": False,
            },
            "read_list": [],
        },
        test_store,
    )
    assert "Added" in reply
    read_list = await test_store.get_read_list(phone)
    by_title = {b["title"]: b for b in read_list}
    assert by_title.get("Dune", {}).get("rating") == 5
    assert by_title.get("Foundation", {}).get("rating") == 2


@pytest.mark.asyncio
async def test_run_import_reads_skips_duplicates(test_store):
    phone = "+15559999313"
    await test_store.add_to_read_list(phone, 3)
    titles = ["Dune", "The Martian"]
    reply, _ = await run_action_plan(
        {
            "phone": phone,
            "user_msg": "\n".join(titles),
            "action_plan": ["import_reads"],
            "entities": {"import_titles": titles, "import_truncated": False},
            "read_list": [3],
        },
        test_store,
    )
    assert (
        "nothing new added" in reply.lower()
        or "already on your read list" in reply.lower()
        or "already in reading memory" in reply.lower()
    )
    assert "Added 1" not in reply
    assert "added 2" not in reply.lower()


@pytest.mark.asyncio
async def test_run_import_reads_all_duplicates_fuzzy_title_match(test_store):
    """Foundation on list as custom row — re-import bare title counts as skip, not add."""
    phone = "+15559999314"
    await test_store.add_custom_read(phone, "Foundation by Unknown", None)
    titles = ["Dune", "Hyperion", "Foundation"]
    await test_store.add_to_read_list(phone, 3)  # Dune catalog
    await test_store.add_custom_read(phone, "Hyperion", None)

    from app.paste_import import import_entries_to_dicts, parse_combined_import

    combined = parse_combined_import("\n".join(titles))
    entries = import_entries_to_dicts(combined.read_entries, for_want=False)
    reply, _ = await run_action_plan(
        {
            "phone": phone,
            "user_msg": "\n".join(titles),
            "action_plan": ["import_reads"],
            "entities": {
                "import_titles": [e["fragment"] for e in entries],
                "import_entries": entries,
                "import_truncated": False,
            },
            "read_list": [],
        },
        test_store,
    )
    assert "nothing new added" in reply.lower()
    read_list = await test_store.get_read_list(phone)
    assert len(read_list) == 3
