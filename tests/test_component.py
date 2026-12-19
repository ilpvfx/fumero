from pathlib import Path

import pytest

from fumero.component import component_source, init, overloads_source, plugin_source


def test_init_writes_every_file_and_makes_the_directories(tmp_path: Path):
    directory = tmp_path / "src" / "components" / "mdx"

    written = init(directory)

    assert written == [
        directory / "pdx-components.tsx",
        directory / "pdx-plugin.tsx",
        directory / "pdx-overloads.tsx",
    ]
    assert (directory / "pdx-components.tsx").read_text() == component_source()
    assert (directory / "pdx-plugin.tsx").read_text() == plugin_source()
    assert (directory / "pdx-overloads.tsx").read_text() == overloads_source()


def test_the_components_import_the_picker_from_the_file_init_writes_beside_them():
    assert "from './pdx-overloads'" in component_source()
    assert overloads_source().startswith("'use client';")


def test_the_plugin_reads_the_frontmatter_fumero_writes():
    source = plugin_source()

    assert "'_fumero' in file.data" in source
    assert "transformPageTree" in source


@pytest.mark.parametrize("source", [component_source(), overloads_source()])
def test_the_components_carry_no_palette_of_their_own(source: str):
    assert "oklch(" not in source
    assert "color-mix(" not in source
    assert "--color-pdx" not in source
