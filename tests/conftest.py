import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from cti import content  # noqa: E402


# These tests look for facts of the original content: Ukrainian clusters, groups and reports. In a copy about another country they are skipped.
ORIGINAL = "UA"
ABOUT_FACTS = {"test_campaigns", "test_clusters", "test_facts", "test_knowledge", "test_landscape", "test_links_girs", "test_readings", "test_site", "test_sourced", "test_ttps",
               "test_the_engine_holds_no_facts", "test_another_country_needs_no_change_in_the_engine", "test_a_bulletin_on_the_site"}


def pytest_collection_modifyitems(items):
    if content.PLACE.code != ORIGINAL:
        for item in items:
            if {item.module.__name__, item.originalname} & ABOUT_FACTS:
                item.add_marker(pytest.mark.skip(reason="it checks the content about the original country"))
