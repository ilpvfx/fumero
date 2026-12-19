import json
from collections.abc import Callable
from pathlib import Path
from textwrap import dedent
from typing import Any, cast

import griffe
import pytest

from fumero.config import Config
from fumero.render import Renderer, Result, generate


@pytest.fixture
def package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> griffe.Module:
    source = tmp_path / "src" / "example"
    source.mkdir(parents=True)

    _ = (source / "__init__.py").write_text(
        dedent('''
            """An example package."""

            __all__ = ["Client", "Failure", "Timeout", "core"]

            Timeout = float
            """How long to wait."""

            _RETRIES = 3


            class Client:
                """A connection.

                See [`Missing.gone`] for nothing at all.

                Args:
                    host: Where to connect.
                """

                def __init__(self, host: str) -> None: ...

                def close(self) -> None:
                    """Close it."""

                def _reset(self) -> None: ...

                class Options:
                    """How to connect."""

                    def apply(self) -> None:
                        """Apply them."""


            class Failure(Exception):
                """Something went wrong."""
        ''')
    )
    _ = (source / "core.py").write_text(
        dedent('''
            """The core module."""

            __all__ = ["TIMEOUT", "connect"]

            TIMEOUT = 1.0


            def connect(host: str) -> Timeout:
                """Open a connection.

                Args:
                    host: Where to connect.

                Raises:
                    Failure: When it does not answer.
                """
        ''')
    )

    monkeypatch.syspath_prepend(tmp_path / "src")

    return cast(griffe.Module, griffe.load("example", docstring_parser=griffe.Parser.google))


@pytest.fixture
def render(tmp_path: Path, package: griffe.Module) -> Callable[..., tuple[Path, Result]]:
    def rendered(**options: Any) -> tuple[Path, Result]:
        output = tmp_path / "out"
        result = Renderer(Config(output=output, **options)).render(package, output)

        return output, result

    return rendered


def test_render_writes_a_page_for_each_documented_thing(
    render: Callable[..., tuple[Path, Result]],
):
    output, result = render()

    written = sorted(page.relative_to(output).as_posix() for page in result.pages)

    assert written == [
        "example/Client/Options.mdx",
        "example/Client/index.mdx",
        "example/Failure.mdx",
        "example/core.mdx",
        "example/index.mdx",
    ]


def test_render_leaves_private_members_out(render: Callable[..., tuple[Path, Result]]):
    output, _ = render()

    index = (output / "example" / "index.mdx").read_text()
    client = (output / "example" / "Client" / "index.mdx").read_text()

    assert "_RETRIES" not in index
    assert "_reset" not in client


def test_render_states_each_page_kind_for_the_sidebar(render: Callable[..., tuple[Path, Result]]):
    output, _ = render()

    module = (output / "example" / "index.mdx").read_text()
    leaf_module = (output / "example" / "core.mdx").read_text()
    klass = (output / "example" / "Failure.mdx").read_text()

    # under one key, so letting it through the frontmatter schema is a single edit that keeps
    # working as fumero carries more into the page tree
    assert "_fumero: { kind: module }" in module
    assert "_fumero: { kind: module }" in leaf_module
    assert "_fumero: { kind: class }" in klass

    # the kind is the label, so no page also spends an icon saying the same thing
    assert "icon:" not in module
    assert "icon:" not in klass


def test_render_tints_a_member_kind_in_the_table_of_contents(
    render: Callable[..., tuple[Path, Result]],
):
    output, _ = render()

    core = (output / "example" / "core.mdx").read_text()
    client = (output / "example" / "Client" / "index.mdx").read_text()

    # one hue per question a reader has, so a method and a function share theirs
    assert ">func<" in core
    assert ">method<" in client
    assert "text-blue-600 dark:text-blue-400" in core
    assert "text-blue-600 dark:text-blue-400" in client

    # and an attribute, which is not a callable, does not
    assert ">attr<" in core
    assert "text-red-600 dark:text-red-400" in core


def test_render_reports_a_link_that_matched_nothing(render: Callable[..., tuple[Path, Result]]):
    output, result = render()

    assert not result.ok
    assert [link.path for link in result.unresolved] == ["Missing.gone"]
    assert result.unresolved[0].page == output / "example" / "Client" / "index.mdx"


def test_render_heads_the_constructor_with_the_call_that_builds_one(
    render: Callable[..., tuple[Path, Result]],
):
    output, _ = render()

    assert (
        '<PdxConstructor definition={"Client(host: str)"}>'
        in (output / "example" / "Client" / "index.mdx").read_text()
    )


def test_render_links_the_types_in_a_signature(render: Callable[..., tuple[Path, Result]]):
    output, _ = render(base_url="/docs/api")

    assert (
        'links={{"Timeout": "/docs/api/example#Timeout"}}'
        in (output / "example" / "core.mdx").read_text()
    )


def test_render_links_the_types_in_a_definition(render: Callable[..., tuple[Path, Result]]):
    output, _ = render(base_url="/docs/api")

    # `connect` is itself documented, so a map read from the rendered `def` line rather than from
    # the annotations behind it would link the function's own name in its own signature
    assert (
        '<PdxFunction name={"connect"} definition={"def connect(host: str) -> Timeout"} '
        'links={{"Timeout": "/docs/api/example#Timeout"}}>'
        in (output / "example" / "core.mdx").read_text()
    )


def test_render_links_a_documented_exception_it_raises(
    render: Callable[..., tuple[Path, Result]],
):
    output, _ = render(base_url="/docs/api")

    assert (
        '<PdxRef href={"/docs/api/example/Failure"}>Failure</PdxRef>'
        in (output / "example" / "core.mdx").read_text()
    )


@pytest.mark.parametrize(
    "options, expected",
    [
        pytest.param({}, False, id="left out by default"),
        pytest.param({"with_source": True}, True, id="included when asked"),
    ],
)
def test_render_includes_source_only_when_asked(
    render: Callable[..., tuple[Path, Result]], options: dict[str, bool], expected: bool
):
    output, _ = render(**options)

    assert ("<PdxSource>" in (output / "example" / "core.mdx").read_text()) is expected


@pytest.mark.parametrize(
    "options, expected",
    [
        pytest.param({}, False, id="left out by default"),
        pytest.param({"with_meta": True}, True, id="written when asked"),
    ],
)
def test_render_writes_meta_only_when_asked(
    render: Callable[..., tuple[Path, Result]], options: dict[str, bool], expected: bool
):
    output, _ = render(**options)

    assert (output / "example" / "meta.json").exists() is expected


def test_render_lists_submodules_before_classes_in_meta(
    render: Callable[..., tuple[Path, Result]],
):
    output, _ = render(with_meta=True)

    assert json.loads((output / "example" / "meta.json").read_text()) == {
        "pages": ["core", "Client", "Failure"]
    }


def test_render_writes_meta_for_a_nested_class(render: Callable[..., tuple[Path, Result]]):
    output, _ = render(with_meta=True)

    assert json.loads((output / "example" / "Client" / "meta.json").read_text()) == {
        "pages": ["Options"]
    }


def test_render_clean_removes_the_previous_output(render: Callable[..., tuple[Path, Result]]):
    output, _ = render()
    orphan = output / "example" / "Gone.mdx"
    _ = orphan.write_text("stale")

    _, _ = render(clean=True)

    assert not orphan.exists()
    assert (output / "example" / "index.mdx").exists()


def test_generate_loads_the_module_itself(tmp_path: Path, package: griffe.Module):
    output = tmp_path / "generated"

    result = generate("example", Config(output=output))

    assert result.pages
    assert (output / "example" / "index.mdx").exists()


def test_render_walks_a_package_that_imports_itself_once(tmp_path: Path):
    # PySide6 writes `import PySide6.QtWidgets` in nearly every stub it ships, which binds the
    # package inside its own submodule. Following that led the walk back to the root, and the run
    # never finished: every page was rendered again one level deeper, forever.
    modules = {
        "__init__.py": '"""An example package."""',
        "core.py": dedent('''
            """The core module."""

            import example
            import example.core

            class Client:
                """A connection."""
        '''),
    }

    with griffe.temporary_visited_package("example", modules) as package:
        output = tmp_path / "out"
        result = Renderer(Config(output=output)).render(package, output)

    written = sorted(page.relative_to(output).as_posix() for page in result.pages)

    assert written == ["example/core/Client.mdx", "example/core/index.mdx", "example/index.mdx"]


def test_render_lists_submodules_by_name_whatever_order_they_are_found_in(tmp_path: Path):
    # griffe finds submodules in the order the file system lists them, so a page generated on one
    # machine listed them differently from the same page generated on another
    modules = {
        "__init__.py": '"""An example package."""',
        "alpha.py": '"""The first module."""',
        "beta.py": '"""The second module."""',
        "gamma.py": '"""The third module."""',
    }

    with griffe.temporary_visited_package("example", modules) as package:
        package.members = {name: package.members[name] for name in ("gamma", "alpha", "beta")}
        output = tmp_path / "out"
        _ = Renderer(Config(output=output)).render(package, output)

    index = (output / "example" / "index.mdx").read_text()
    titles = [line.split('"')[1] for line in index.splitlines() if line.startswith("<Card ")]

    assert titles == ["alpha", "beta", "gamma"]


def test_render_leaves_the_description_off_a_card_that_has_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """An undocumented class still gets a card, but not an empty description prop.

    Fumadocs lays a card out around the description it is given. Handing it an empty string is not
    the same as handing it nothing: the card keeps the room the prose would have taken.
    """

    source = tmp_path / "src" / "bare"
    source.mkdir(parents=True)
    _ = (source / "__init__.py").write_text(
        dedent('''
            """A package."""


            class Request:
                """
                Attributes:
                    name (str):
                """

                name: str
        ''')
    )
    monkeypatch.syspath_prepend(tmp_path / "src")

    output = tmp_path / "out"
    module = cast(griffe.Module, griffe.load("bare", docstring_parser=griffe.Parser.google))
    _ = Renderer(Config(output=output)).render(module, output)

    index = (output / "bare" / "index.mdx").read_text()

    assert '<Card title={"Request"} href={"./Request/"} />' in index
    assert 'description={""}' not in index


def test_render_keeps_a_long_name_inside_its_navigation_card(
    render: Callable[..., tuple[Path, Result]],
):
    """A generated class name is one long unbreakable word.

    Fumadocs' `Card` sets no wrapping on its title and no overflow on its box, so such a name runs
    out past the border and under the opaque card beside it, where it reads as cut off mid-word.
    The grid holds the title to one line and ellipsises it instead, and clamps the description in
    the same breath, because cards sit in a grid and one long docstring otherwise sets the height
    of every card in its row.

    The rule is attached to the grid rather than to each card so that it is written once per
    section, not once per class, which matters on a generated client holding hundreds of models.
    """

    output, _ = render()

    index = (output / "example" / "index.mdx").read_text()
    klass = (output / "example" / "Client" / "index.mdx").read_text()

    for page in (index, klass):
        assert "[&_[data-card]>h3]:truncate" in page
        assert "[&_[data-card]>p]:line-clamp-3" in page

    # once per section, never on the cards themselves
    assert index.count("[&_[data-card]>h3]:truncate") == 2  # modules and classes
    assert "<Card className=" not in index


_OVERLOADED = dedent('''
    """An overloaded package."""

    from typing import Any, overload

    __all__ = ["Entity", "Store", "parse", "search", "single"]


    class Entity:
        """A thing found."""


    @overload
    def search(text: str, limit: int = 10) -> list[Entity]: ...
    @overload
    def search(text: list[str], limit: int = 10, *, strict: bool = False) -> list[list[Entity]]: ...
    def search(text: Any, limit: int = 10, **options: Any) -> Any:
        """Find things.

        Args:
            text: What to look for.
            limit: The most to find.
            strict: Refuse partial matches.
            **options: Passed on.

        Returns:
            What was found.
        """


    @overload
    def parse(value: str) -> int:
        """Only for strings."""
    @overload
    def parse(value: bytes) -> int: ...
    def parse(value: Any) -> Any:
        """Parse a value."""


    @overload
    def single(value: str) -> int: ...
    def single(value: Any) -> Any:
        """Only one overload."""


    class Store:
        """Where things are kept."""

        @overload
        def get(self, key: int) -> Entity: ...
        @overload
        def get(self, key: str) -> list[Entity]: ...
        def get(self, key: Any) -> Any:
            """Get an item.

            Args:
                key: What to get.
            """
''')


@pytest.fixture
def overloaded(tmp_path: Path) -> Path:
    with griffe.temporary_visited_package(
        "example", {"__init__.py": _OVERLOADED}, docstring_parser=griffe.Parser.google
    ) as package:
        output = tmp_path / "out"
        _ = Renderer(Config(output=output)).render(package, output)

    return output / "example"


def _element(page: str, tag: str, name: str) -> str:
    """The opening tag of the `tag` element named `name`."""

    marker = f'<{tag} name={{"{name}"}}'
    start = page.index(marker)

    return page[start : page.index(">\n", start)]


def _prop(element: str, name: str) -> object:
    """A prop's JSON value out of an opening tag that `jsx_props` wrote."""

    start = element.index(f" {name}={{") + len(name) + 3
    decoder = json.JSONDecoder()
    value, _ = decoder.raw_decode(element, start)

    return value


def test_render_gives_an_overloaded_function_its_overloads(overloaded: Path):
    page = (overloaded / "index.mdx").read_text()
    card = _element(page, "PdxFunction", "search")

    assert _prop(card, "definition") == "def search(text: str, limit: int = 10) -> list[Entity]"
    overloads = cast(list[dict[str, Any]], _prop(card, "overloads"))
    assert [overload["definition"] for overload in overloads] == [
        "def search(text: str, limit: int = 10) -> list[Entity]",
        (
            "def search(\n    text: list[str],\n    limit: int = 10,\n    *,\n    strict: bool = False,\n)"
            " -> list[list[Entity]]"
        ),
    ]
    assert [overload["label"] for overload in overloads] == [
        "search(text: str)",
        "search(text: list[str], strict: bool)",
    ]
    assert all(overload["links"] == {"Entity": "/example/Entity"} for overload in overloads)
    section = page[page.index("[#search]") : page.index("[#single]")]
    assert "Any" not in section
    assert page.count("[#search]") == 1


def test_render_has_each_parameter_follow_the_overloads(overloaded: Path):
    page = (overloaded / "index.mdx").read_text()

    text = _element(page, "PdxParameter", "text")
    assert _prop(text, "type") == "str"
    assert _prop(text, "overloads") == [{"type": "str"}, {"type": "list[str]"}]

    limit = _element(page, "PdxParameter", "limit")
    assert _prop(limit, "overloads") == [
        {"type": "int", "value": "10"},
        {"type": "int", "value": "10"},
    ]

    strict = _element(page, "PdxParameter", "strict")
    assert " type=" not in strict
    assert _prop(strict, "overloads") == [None, {"type": "bool", "value": "False"}]

    assert 'name={"options"}' not in page

    returns = page[page.index("<PdxReturns", page.index('name={"search"}')) :]
    returns = returns[: returns.index(">\n")]
    assert _prop(returns, "type") == "list[Entity]"
    assert _prop(returns, "overloads") == [
        {"type": "list[Entity]", "links": {"Entity": "/example/Entity"}},
        {"type": "list[list[Entity]]", "links": {"Entity": "/example/Entity"}},
    ]


def test_render_gives_an_overloaded_method_its_overloads(overloaded: Path):
    page = (overloaded / "Store.mdx").read_text()

    overloads = cast(list[dict[str, Any]], _prop(_element(page, "PdxFunction", "get"), "overloads"))
    assert [overload["label"] for overload in overloads] == ["get(key: int)", "get(key: str)"]
    assert _prop(_element(page, "PdxParameter", "key"), "overloads") == [
        {"type": "int"},
        {"type": "str"},
    ]


def test_render_writes_a_lone_overload_as_a_plain_card(overloaded: Path):
    page = (overloaded / "index.mdx").read_text()
    card = _element(page, "PdxFunction", "single")

    assert _prop(card, "definition") == "def single(value: str) -> int"
    assert " overloads=" not in card
    assert " overloads=" not in _element(page[page.index(card) :], "PdxParameter", "value")


def test_render_leaves_the_docstring_of_an_overload_off_the_page(overloaded: Path):
    page = (overloaded / "index.mdx").read_text()

    assert "Parse a value." in page
    assert "Only for strings." not in page


def test_render_writes_a_module_without_overloads_as_before(
    render: Callable[..., tuple[Path, Result]],
):
    output, result = render()

    for page in result.pages:
        assert "overloads=" not in page.read_text()

    core = (output / "example" / "core.mdx").read_text()
    assert (
        '<PdxFunction name={"connect"} definition={"def connect(host: str) -> Timeout"}'
        ' links={{"Timeout": "/example#Timeout"}}>'
    ) in core
    assert '<PdxParameter name={"host"} type={"str"}>' in core


_CONSTRUCTORS = dedent('''
    """Classes with overloaded constructors."""

    from collections.abc import Iterable
    from typing import Any, overload

    __all__ = ["Client", "Host", "Plain", "Pool", "Single"]


    class Host:
        """Somewhere to connect."""


    class Client:
        """A connection.

        Args:
            host: Where to connect.
            hosts: Hosts to pool.
            options: Passed on.
        """

        @overload
        def __init__(self, host: Host, timeout: float = 1.0) -> None: ...
        @overload
        def __init__(self, *, hosts: Iterable[Host], timeout: float = 1.0) -> None: ...
        def __init__(self, host: Any = None, timeout: Any = 1.0, **options: Any) -> None: ...


    class Single:
        """One overload.

        Args:
            host: Where to connect.
        """

        @overload
        def __init__(self, host: str) -> None: ...
        def __init__(self, host: Any) -> None: ...


    class Pool:
        """Empty or with a host.

        Args:
            host: Where to connect.
        """

        @overload
        def __init__(self) -> None: ...
        @overload
        def __init__(self, host: str) -> None: ...
        def __init__(self, host: Any = None) -> None: ...


    class Plain:
        """Not overloaded.

        Args:
            port: Where to listen.
        """

        def __init__(self, port: int = 8080) -> None: ...
''')


@pytest.fixture
def constructors(tmp_path: Path) -> Path:
    with griffe.temporary_visited_package(
        "example", {"__init__.py": _CONSTRUCTORS}, docstring_parser=griffe.Parser.google
    ) as package:
        output = tmp_path / "out"
        _ = Renderer(Config(output=output)).render(package, output)

    return output / "example"


def _constructor(page: str) -> str:
    """The opening tag of a class page's constructor card."""

    start = page.index("<PdxConstructor")

    return page[start : page.index(">\n", start)]


def test_render_gives_an_overloaded_constructor_its_calls(constructors: Path):
    page = (constructors / "Client.mdx").read_text()
    card = _constructor(page)

    assert _prop(card, "definition") == "Client(host: Host, timeout: float = 1.0)"
    assert _prop(card, "name") == "Client"
    assert _prop(card, "overloads") == [
        {
            "definition": "Client(host: Host, timeout: float = 1.0)",
            "label": "Client(host: Host)",
            "links": {"Host": "/example/Host"},
        },
        {
            "definition": "Client(*, hosts: Iterable[Host], timeout: float = 1.0)",
            "label": "Client(hosts: Iterable[Host])",
            "links": {"Host": "/example/Host"},
        },
    ]
    constructor = page[page.index("<PdxConstructor") : page.index("</PdxConstructor>")]
    assert "Any" not in constructor


def test_render_has_each_constructor_row_follow_the_overloads(constructors: Path):
    page = (constructors / "Client.mdx").read_text()

    host = _element(page, "PdxParameter", "host")
    assert _prop(host, "type") == "Host"
    assert _prop(host, "overloads") == [
        {"type": "Host", "links": {"Host": "/example/Host"}},
        None,
    ]

    timeout = _element(page, "PdxParameter", "timeout")
    assert _prop(timeout, "type") == "float"
    assert _prop(timeout, "value") == "1.0"

    hosts = _element(page, "PdxParameter", "hosts")
    assert " type=" not in hosts
    assert " value=" not in hosts
    assert _prop(hosts, "overloads") == [
        None,
        {"type": "Iterable[Host]", "links": {"Host": "/example/Host"}},
    ]
    assert "Hosts to pool." in page[page.index(hosts) :]

    assert 'name={"options"}' not in page


def test_render_writes_a_lone_constructor_overload_as_a_plain_card(constructors: Path):
    page = (constructors / "Single.mdx").read_text()
    card = _constructor(page)

    assert _prop(card, "definition") == "Single(host: str)"
    assert " overloads=" not in card
    assert " name=" not in card
    assert "overloads=" not in page


def test_render_shows_the_constructor_when_one_overload_takes_nothing(constructors: Path):
    page = (constructors / "Pool.mdx").read_text()
    card = _constructor(page)

    assert "## Constructor" in page
    assert _prop(card, "definition") == "Pool()"
    assert [
        entry["definition"] for entry in cast(list[dict[str, Any]], _prop(card, "overloads"))
    ] == [
        "Pool()",
        "Pool(host: str)",
    ]
    assert _prop(_element(page, "PdxParameter", "host"), "overloads") == [None, {"type": "str"}]


def test_render_skips_the_constructor_when_no_overload_takes_anything(tmp_path: Path):
    source = dedent('''
        """A package."""

        from typing import Any, overload

        __all__ = ["Empty", "Lone"]


        class Empty:
            """Nothing to pass."""

            @overload
            def __init__(self) -> None: ...
            @overload
            def __init__(self) -> None: ...
            def __init__(self, *args: Any) -> None: ...


        class Lone:
            """One overload behind a catch-all.

            Args:
                host: Where to connect.
                options: Passed on.
            """

            @overload
            def __init__(self, host: str) -> None: ...
            def __init__(self, host: Any, **options: Any) -> None: ...
    ''')

    with griffe.temporary_visited_package(
        "example", {"__init__.py": source}, docstring_parser=griffe.Parser.google
    ) as package:
        output = tmp_path / "out"
        _ = Renderer(Config(output=output)).render(package, output)

    empty = (output / "example" / "Empty.mdx").read_text()
    assert "## Constructor" not in empty
    assert "PdxConstructor" not in empty

    lone = (output / "example" / "Lone.mdx").read_text()
    assert 'name={"options"}' not in lone
    assert 'name={"host"}' in lone


def test_render_writes_a_constructor_without_overloads_as_before(constructors: Path):
    page = (constructors / "Plain.mdx").read_text()

    assert (
        '<PdxConstructor definition={"Plain(port: int = 8080)"}>\n\n'
        '<PdxParameter name={"port"} type={"int"} value={"8080"}>\n'
        "Where to listen.\n"
        "</PdxParameter>"
    ) in page
