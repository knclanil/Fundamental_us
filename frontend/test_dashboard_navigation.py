"""Exercise all markets and categories against an isolated synthetic snapshot."""

import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest


def test_navigation(tmp_path, monkeypatch):
    pytest.importorskip("pyarrow")
    pytest.importorskip("streamlit")

    from streamlit.testing.v1 import AppTest
    from rotation.dashboard_model import universe

    files = {}
    groups = []

    def write(path, frame):
        p = tmp_path / path
        p.parent.mkdir(parents=True, exist_ok=True)

        frame.to_parquet(p, index=False)

        content = p.read_bytes()

        files[path] = {
            "bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
        }

    dates = pd.date_range(
        "2025-01-01",
        "2025-03-31",
        freq="B",
    )

    # Generate isolated test datasets for all ten rotation sections.
    for scope in ["Global", "USA", "India"]:

        categories = ["asset", "sector", "factor"]

        if scope == "Global":
            categories.append("country")

        for cat in categories:

            frame = pd.DataFrame(
                {
                    "date": dates,
                    "ticker": next(iter(universe(scope, cat))),
                    "label": "Test exposure",
                    "price": range(100, 100 + len(dates)),
                }
            )

            write(
                f"{scope}/{cat}/daily-2025.parquet",
                frame,
            )

            groups.append(
                {
                    "scope": scope,
                    "category": cat,
                }
            )

    write("overview.parquet", frame)

    manifest = {
        "schema": 1,
        "generation": "test",
        "published_at": "2025-03-31",
        "groups": groups,
        "files": files,
        "independent_prices": True,
    }

    (tmp_path / "manifest.json").write_text(
        json.dumps(manifest)
    )

    monkeypatch.setenv(
        "DASHBOARD_LOCAL",
        str(tmp_path),
    )

    app = AppTest.from_file(
        str(Path(__file__).with_name("app.py")),
        default_timeout=90,
    ).run()

    assert not app.exception
    assert not app.error

    # Test every market, Wiki, and navigation back to Global.
    for market in [
        "Global",
        "USA",
        "India",
        "Wiki",
        "Global",
    ]:

        app.radio(
            key="market_navigation"
        ).set_value(market).run()

        assert not app.exception, (
            f"Navigation exception in {market}"
        )

        assert not app.error, (
            f"Dashboard error in {market}"
        )

        if market == "Wiki":
            continue

        categories = (
            ["country", "asset", "sector", "factor"]
            if market == "Global"
            else ["asset", "sector", "factor"]
        )

        for cat in categories:

            app.radio(
                key=f"{market}rotation"
            ).set_value(cat).run()

            assert not app.exception, (
                f"Exception in {market}/{cat}"
            )

            assert not app.error, (
                f"Dashboard error in {market}/{cat}"
            )

            selection_key = (
                f"{market}:{cat}:selection"
            )

            highlight_key = (
                f"{market}:{cat}:rrg_focus"
            )

            widget_keys = {
                widget.key
                for widget in app.multiselect
            }

            # Validate required widgets by key instead of
            # requiring an exact number of multiselects.
            assert selection_key in widget_keys, (
                f"Exposure selector missing in {market}/{cat}"
            )

            assert highlight_key in widget_keys, (
                f"Highlight selector missing in {market}/{cat}"
            )

            exposure_selector = app.multiselect(
                key=selection_key
            )

            highlight_selector = app.multiselect(
                key=highlight_key
            )

            assert exposure_selector.value, (
                f"No default exposures in {market}/{cat}"
            )

            # Highlight options must belong to the included
            # exposure universe.
            assert set(highlight_selector.options).issubset(
                set(exposure_selector.options)
            ), (
                f"Invalid highlight options in {market}/{cat}"
            )

        # Verify that clearing the exposure selection does
        # not crash the dashboard.
        app.multiselect(
            key=f"{market}:{cat}:selection"
        ).set_value([]).run()

        assert not app.exception, (
            f"Empty selection exception in {market}/{cat}"
        )

        assert not app.error, (
            f"Empty selection error in {market}/{cat}"
        )
