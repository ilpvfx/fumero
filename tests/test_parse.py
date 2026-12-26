from collections.abc import Callable
from pathlib import Path
from textwrap import dedent
from typing import cast

import griffe
import pytest

from fumero.config import Config, Dialect
from fumero.error import ModuleNotFound
from fumero.parse import (
    load_module,
    module_attributes,
    parse_class,
    parse_class_definition,
    parse_docstring,
    parse_function,
    parse_function_definition,
    public_members,
    strip_module_prefix,
    strip_stdlib_prefixes,
)


@pytest.fixture
def visit() -> Callable[[str], griffe.Module]:
    def visited(source: str) -> griffe.Module:
        with griffe.temporary_visited_module(
            dedent(source), module_name="example", docstring_parser=griffe.Parser.google
        ) as module:
            return module

    return visited


def test_load_module_reads_a_package_on_the_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    package = tmp_path / "example"
    package.mkdir()
    _ = (package / "__init__.py").write_text('"""An example package."""')
    monkeypatch.syspath_prepend(tmp_path)

    module = load_module("example")

    assert module.name == "example"
    assert module.docstring is not None
    assert module.docstring.value == "An example package."


def test_load_module_reads_a_package_split_across_the_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Each half is installed by its own distribution, so they land on different path entries."""

    core = tmp_path / "core" / "example"
    core.mkdir(parents=True)
    _ = (core / "__init__.py").write_text(
        dedent(
            '''
            """An example package."""

            import pkgutil

            __path__ = pkgutil.extend_path(__path__, __name__)

            __all__ = []
            '''
        )
    )
    qt = tmp_path / "qt" / "example" / "qt"
    qt.mkdir(parents=True)
    _ = (qt / "__init__.py").write_text('"""The Qt half."""')
    monkeypatch.syspath_prepend(tmp_path / "qt")
    monkeypatch.syspath_prepend(tmp_path / "core")

    module = load_module("example")

    assert module.docstring is not None
    assert module.docstring.value == "An example package."
    qt_docstring = cast(griffe.Module, module.members["qt"]).docstring
    assert qt_docstring is not None
    assert qt_docstring.value == "The Qt half."
    assert load_module("example.qt").path == "example.qt"
    # `__all__` cannot name a half that may not be installed, so it does not hide one
    assert [member.name for member in public_members(module, griffe.Kind.MODULE, Config())] == [
        "qt"
    ]


def test_load_module_hands_inspection_to_griffe(monkeypatch: pytest.MonkeyPatch):
    captured: dict[str, object] = {}

    def load(loader: griffe.GriffeLoader, name: str, **_: object) -> griffe.Module:
        captured["allow_inspection"] = loader.allow_inspection

        return griffe.Module(name)

    monkeypatch.setattr(griffe.GriffeLoader, "load", load)

    _ = load_module("example")
    assert captured["allow_inspection"] is True

    _ = load_module("example", Config(no_inspect=True))
    assert captured["allow_inspection"] is False


def test_load_module_parses_a_docstring_that_opens_with_a_section(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """A generated client writes no summary, so `Attributes:` lands on the first line.

    griffe's style heuristics look for a section header preceded by a newline, which a docstring
    that opens with one does not have. Left undetected, the whole docstring renders as prose.
    """

    package = tmp_path / "example"
    package.mkdir()
    _ = (package / "__init__.py").write_text(
        dedent(
            '''
            """An example package."""


            class Request:
                """
                Attributes:
                    collection_type_id (int):
                    name (str):
                """

                collection_type_id: int
                name: str
            '''
        )
    )
    monkeypatch.syspath_prepend(tmp_path)

    module = load_module("example", Config(dialect=Dialect.AUTO))
    parsed = parse_class(cast(griffe.Class, module.members["Request"]))

    assert parsed.docstring.description is None
    assert [(entry.name, entry.annotation) for entry in parsed.attributes] == [
        ("collection_type_id", "int"),
        ("name", "str"),
    ]


def test_load_module_reports_a_module_it_cannot_import():
    with pytest.raises(ModuleNotFound) as raised:
        _ = load_module("example_that_is_not_installed")

    assert raised.value.name == "example_that_is_not_installed"


@pytest.mark.parametrize(
    "kind, expected",
    [
        pytest.param(griffe.Kind.CLASS, ["Client"], id="class"),
        pytest.param(griffe.Kind.FUNCTION, ["connect"], id="function"),
        pytest.param(griffe.Kind.ATTRIBUTE, ["TIMEOUT"], id="attribute"),
    ],
)
def test_public_members_select_one_kind(
    visit: Callable[[str], griffe.Module], kind: griffe.Kind, expected: list[str]
):
    module = visit("""
        TIMEOUT = 30


        class Client: ...


        def connect() -> None: ...
    """)

    assert [member.name for member in public_members(module, kind, Config())] == expected


def test_public_members_follow_dunder_all(visit: Callable[[str], griffe.Module]):
    module = visit("""
        __all__ = ["Client"]


        class Client: ...


        class Server: ...
    """)

    members = public_members(module, griffe.Kind.CLASS, Config())

    assert [member.name for member in members] == ["Client"]


def test_public_members_treat_underscored_names_as_private(visit: Callable[[str], griffe.Module]):
    module = visit("""
        def connect() -> None: ...


        def _retry() -> None: ...
    """)

    members = public_members(module, griffe.Kind.FUNCTION, Config())

    assert [member.name for member in members] == ["connect"]


def test_public_members_drop_excluded_members(visit: Callable[[str], griffe.Module]):
    module = visit("""
        class Client: ...


        class Server: ...
    """)

    members = public_members(module, griffe.Kind.CLASS, Config(exclude=("*.Server",)))

    assert [member.name for member in members] == ["Client"]


def test_public_members_leave_out_a_module_a_submodule_imports():
    # a stub that writes `import package` inside its own submodule binds the whole package there,
    # and walking that as a child leads back to the root and never terminates
    modules = {
        "__init__.py": '"""An example package."""',
        "core.py": dedent('''
            """The core module."""

            import example
            import example.core
        '''),
    }

    with griffe.temporary_visited_package("example", modules) as package:
        core = cast(griffe.Module, package.members["core"])

        assert [
            member.name for member in public_members(package, griffe.Kind.MODULE, Config())
        ] == ["core"]
        assert public_members(core, griffe.Kind.MODULE, Config()) == []


def test_public_members_keep_a_class_the_package_re_exports():
    modules = {
        "__init__.py": dedent('''
            """An example package."""

            from example.core import Client
        '''),
        "core.py": dedent('''
            """The core module."""

            class Client:
                """A connection."""
        '''),
    }

    with griffe.temporary_visited_package("example", modules) as package:
        members = public_members(package, griffe.Kind.CLASS, Config())

        assert [member.name for member in members] == ["Client"]


def test_parse_class_leaves_out_a_nested_class_it_imports():
    # a class body may import a name, and two classes importing each other would otherwise be
    # walked into one another until the recursion runs out
    modules = {
        "__init__.py": '"""An example package."""',
        "core.py": dedent('''
            """The core module."""

            class Options:
                """How to connect."""

            class Client:
                """A connection."""

                from example.core import Options
        '''),
    }

    with griffe.temporary_visited_package("example", modules) as package:
        core = cast(griffe.Module, package.members["core"])
        parsed = parse_class(cast(griffe.Class, core.members["Client"]))

        assert parsed.classes == []


def test_module_attributes_are_public_and_sorted(visit: Callable[[str], griffe.Module]):
    module = visit("""
        import pathlib

        TIMEOUT: int = 30
        ROOT: pathlib.Path = pathlib.Path(".")
        _CACHE: dict[str, str] = {}
    """)

    attributes = module_attributes(module, Config())

    assert [attribute.name for attribute in attributes] == ["ROOT", "TIMEOUT"]
    assert attributes[0].annotation == "pathlib.Path"
    assert attributes[1].value == "30"


def test_module_attributes_follow_dunder_all(visit: Callable[[str], griffe.Module]):
    module = visit("""
        __all__ = ["TIMEOUT"]

        TIMEOUT = 30
        RETRIES = 3
    """)

    attributes = module_attributes(module, Config())

    assert [attribute.name for attribute in attributes] == ["TIMEOUT"]


def test_module_attributes_are_described_by_their_own_docstrings(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        TIMEOUT: int = 30
        """Seconds to wait for an answer."""

        RETRIES = 3
    ''')

    attributes = module_attributes(module, Config())

    assert {attribute.name: attribute.description for attribute in attributes} == {
        "RETRIES": None,
        "TIMEOUT": "Seconds to wait for an answer.",
    }


@pytest.mark.parametrize(
    "source, expected",
    [
        pytest.param(
            "class Client:\n    def __init__(self, host: str = 'localhost') -> None: ...",
            "Client(host: str = 'localhost')",
            id="constructor call",
        ),
        pytest.param("class Client: ...", "Client()", id="no constructor"),
        pytest.param(
            "class Client:\n    def __new__(cls, host: str): ...",
            "Client(host: str)",
            id="constructed through new",
        ),
        pytest.param(
            "class Client:\n"
            "    def __init__(self, host: str, port: int, timeout: float, retries: int) -> None:"
            " ...",
            "Client(\n    host: str,\n    port: int,\n    timeout: float,\n    retries: int,\n)",
            id="wrapped",
        ),
    ],
)
def test_parse_class_definition(visit: Callable[[str], griffe.Module], source: str, expected: str):
    cls = cast(griffe.Class, visit(source)["Client"])

    assert parse_class_definition(cls, width=40) == expected


def test_parse_class_records_the_call_that_builds_one(visit: Callable[[str], griffe.Module]):
    module = visit('''
        class Client:
            """A connection."""

            def __init__(self, host: str) -> None: ...
    ''')

    assert parse_class(cast(griffe.Class, module["Client"])).definition == "Client(host: str)"


def test_parse_class_lists_public_methods_sorted(visit: Callable[[str], griffe.Module]):
    module = visit('''
        class Client:
            """A connection."""

            def send(self) -> None: ...

            def close(self) -> None: ...

            def _retry(self) -> None: ...
    ''')

    parsed = parse_class(cast(griffe.Class, module["Client"]))

    assert [function.name for function in parsed.functions] == ["close", "send"]


def test_parse_class_drops_excluded_members(visit: Callable[[str], griffe.Module]):
    module = visit('''
        class Client:
            """A connection."""

            host: str = "localhost"
            port: int = 8080

            def send(self) -> None: ...

            def close(self) -> None: ...
    ''')

    parsed = parse_class(cast(griffe.Class, module["Client"]), Config(exclude=("close", "port")))

    assert [function.name for function in parsed.functions] == ["send"]
    assert [attribute.name for attribute in parsed.attributes] == ["host"]


def test_parse_class_describes_constructor_parameters_from_the_class_docstring(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        class Client:
            """A connection.

            Args:
                host: Where to connect.
            """

            def __init__(self, host: str) -> None: ...
    ''')

    parsed = parse_class(cast(griffe.Class, module["Client"]))

    assert parsed.constructor is not None
    assert parsed.constructor.name == "__init__"
    assert [entry.description for entry in parsed.constructor.docstring.parameters] == [
        "Where to connect."
    ]


def test_parse_class_describes_dataclass_parameters_from_its_attributes(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        from dataclasses import dataclass


        @dataclass
        class Client:
            """A connection.

            Attributes:
                host: Where to connect.
            """

            host: str = "localhost"
    ''')

    parsed = parse_class(cast(griffe.Class, module["Client"]))

    assert parsed.attributes[0].description == "Where to connect."


def test_parse_class_prefers_an_attributes_own_docstring(visit: Callable[[str], griffe.Module]):
    module = visit('''
        class Client:
            """A connection.

            Attributes:
                host: Named by the section.
            """

            host: str = "localhost"
            """Named by the attribute."""
    ''')

    parsed = parse_class(cast(griffe.Class, module["Client"]))

    assert parsed.attributes[0].description == "Named by the attribute."


def test_parse_class_without_a_constructor(visit: Callable[[str], griffe.Module]):
    module = visit('''
        class Timeout(Exception):
            """The host did not answer."""
    ''')

    assert parse_class(cast(griffe.Class, module["Timeout"])).constructor is None


def test_parse_class_collects_nested_classes(visit: Callable[[str], griffe.Module]):
    module = visit('''
        class Client:
            """A connection."""

            class Options:
                """How to connect."""

            class _Internal:
                """Not documented."""
    ''')

    parsed = parse_class(cast(griffe.Class, module["Client"]))

    assert [nested.name for nested in parsed.classes] == ["Options"]
    assert parsed.classes[0].docstring.description == "How to connect."


def test_parse_function_reads_its_signature_docstring_and_source(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        def connect(host: str) -> None:
            """Open a connection."""
    ''')

    function = parse_function(cast(griffe.Function, module["connect"]))

    assert function.name == "connect"
    assert function.definition == "def connect(host: str) -> None"
    assert function.docstring.description == "Open a connection."
    assert function.source.startswith("def connect(host: str) -> None:")


def test_parse_function_reads_each_overload_in_source_order(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        from typing import Any, overload

        @overload
        def parse(value: str) -> int: ...
        @overload
        def parse(value: bytes, encoding: str = "utf-8") -> float: ...
        def parse(value: Any, encoding: str = "utf-8") -> Any:
            """Parse a value."""
    ''')

    function = parse_function(cast(griffe.Function, module["parse"]))

    assert [overload.definition for overload in function.overloads] == [
        "def parse(value: str) -> int",
        "def parse(value: bytes, encoding: str = 'utf-8') -> float",
    ]
    first, second = function.overloads
    assert [(p.name, p.annotation, p.value) for p in first.parameters] == [("value", "str", None)]
    assert [(p.name, p.annotation, p.value) for p in second.parameters] == [
        ("value", "bytes", None),
        ("encoding", "str", "'utf-8'"),
    ]
    assert first.returns is not None and first.returns.annotation == "int"
    assert second.returns is not None and second.returns.annotation == "float"


def test_parse_function_reads_the_overloads_of_a_method_without_its_receiver(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        from typing import overload

        class Box:
            @overload
            def get(self, key: int) -> str: ...
            @overload
            def get(self, key: str) -> bytes: ...
            def get(self, key):
                """Get an item."""
    ''')

    box = cast(griffe.Class, module["Box"])
    function = parse_function(box.functions["get"])

    assert [overload.definition for overload in function.overloads] == [
        "def get(key: int) -> str",
        "def get(key: str) -> bytes",
    ]
    assert [p.name for p in function.overloads[0].parameters] == ["key"]


def test_parse_function_reads_overloads_declared_in_a_stub(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    package = tmp_path / "example"
    package.mkdir()
    _ = (package / "__init__.py").write_text(
        dedent('''
            def parse(value, encoding="utf-8"):
                """Parse a value."""
        ''')
    )
    _ = (package / "__init__.pyi").write_text(
        dedent("""
            from typing import overload

            @overload
            def parse(value: str) -> int: ...
            @overload
            def parse(value: bytes, encoding: str = "utf-8") -> int: ...
        """)
    )
    monkeypatch.syspath_prepend(tmp_path)

    function = parse_function(cast(griffe.Function, load_module("example")["parse"]))

    assert [overload.definition for overload in function.overloads] == [
        "def parse(value: str) -> int",
        "def parse(value: bytes, encoding: str = 'utf-8') -> int",
    ]


def test_parse_function_shows_an_overloaded_function_as_its_first_overload(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        from typing import Any, overload

        @overload
        def search(text: str, limit: int = 10) -> list[str]: ...
        @overload
        def search(text: list[str], limit: int = 10) -> list[list[str]]: ...
        def search(text: Any, limit: int = 10) -> Any:
            """Find things.

            Args:
                text: What to look for.
                limit: The most to find.

            Returns:
                What was found.

            Raises:
                ValueError: If the text is empty.
            """
    ''')

    function = parse_function(cast(griffe.Function, module["search"]))

    assert function.definition == "def search(text: str, limit: int = 10) -> list[str]"
    assert [
        (p.name, p.annotation, p.value, p.description) for p in function.docstring.parameters
    ] == [
        ("text", "str", None, "What to look for."),
        ("limit", "int", "10", "The most to find."),
    ]
    assert function.docstring.returns is not None
    assert function.docstring.returns.annotation == "list[str]"
    assert function.docstring.returns.description == "What was found."
    assert function.docstring.description == "Find things."
    assert [raised.name for raised in function.docstring.raises] == ["ValueError"]
    assert "Any" not in function.definition


def test_parse_function_lists_the_parameters_only_some_overloads_take(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        from typing import overload

        @overload
        def parse(value: str) -> int: ...
        @overload
        def parse(value: bytes, encoding: str = "utf-8", *, strict: bool) -> int: ...
        def parse(value, *args, **kwargs):
            """Parse a value.

            Args:
                value: The thing to parse.
                encoding: Used for bytes.
                strict: Refuse what does not parse cleanly.
                *args: Passed on.
            """
    ''')

    function = parse_function(cast(griffe.Function, module["parse"]))

    assert [
        (p.name, p.annotation, p.value, p.description) for p in function.docstring.parameters
    ] == [
        ("value", "str", None, "The thing to parse."),
        ("encoding", None, None, "Used for bytes."),
        ("strict", None, None, "Refuse what does not parse cleanly."),
    ]


def test_parse_function_ignores_the_docstring_of_an_overload(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        from typing import overload

        @overload
        def parse(value: str) -> int:
            """Only for strings."""
        @overload
        def parse(value: bytes) -> int:
            """Only for bytes."""
        def parse(value):
            """Parse a value."""
    ''')

    function = parse_function(cast(griffe.Function, module["parse"]))

    assert function.docstring.description == "Parse a value."
    assert "Only for" not in repr(function)


def test_parse_function_shows_a_lone_overload_the_same_way(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        from typing import Any, overload

        @overload
        def parse(value: str) -> int: ...
        def parse(value: Any) -> Any:
            """Parse a value."""
    ''')

    function = parse_function(cast(griffe.Function, module["parse"]))

    assert len(function.overloads) == 1
    assert function.definition == "def parse(value: str) -> int"
    assert [p.annotation for p in function.docstring.parameters] == ["str"]


def test_parse_function_keeps_a_returns_section_any_overload_annotates(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        from typing import overload

        @overload
        def run(job: str) -> None: ...
        @overload
        def run(job: int) -> int: ...
        def run(job):
            """Run a job."""
    ''')

    function = parse_function(cast(griffe.Function, module["run"]))

    assert function.docstring.returns is not None
    assert function.docstring.returns.annotation == "None"


def test_parse_function_drops_the_returns_section_when_no_overload_returns_anything(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        from typing import overload

        @overload
        def log(message: str) -> None: ...
        @overload
        def log(message: bytes) -> None: ...
        def log(message):
            """Write a message."""
    ''')

    assert parse_function(cast(griffe.Function, module["log"])).docstring.returns is None


def test_parse_class_shows_an_overloaded_constructor_as_its_first_call(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        from collections.abc import Iterable
        from typing import Any, overload

        class Client:
            """A connection.

            Args:
                host: Where to connect.
                hosts: Hosts to pool.
                options: Passed on.
            """

            @overload
            def __init__(self, host: str, timeout: float = 1.0) -> None:
                """Only for one host."""
            @overload
            def __init__(self, *, hosts: Iterable[str], timeout: float = 1.0) -> None: ...
            def __init__(self, host: Any = None, timeout: Any = 1.0, **options: Any) -> None:
                """Open it.

                Args:
                    timeout: Seconds to wait.
                """
    ''')

    parsed = parse_class(cast(griffe.Class, module["Client"]))

    assert parsed.definition == "Client(host: str, timeout: float = 1.0)"
    assert parsed.constructor is not None
    assert [overload.definition for overload in parsed.constructor.overloads] == [
        "Client(host: str, timeout: float = 1.0)",
        "Client(*, hosts: Iterable[str], timeout: float = 1.0)",
    ]
    assert [overload.label for overload in parsed.constructor.overloads] == [
        "Client(host: str)",
        "Client(hosts: Iterable[str])",
    ]
    assert all(overload.returns is None for overload in parsed.constructor.overloads)
    assert [
        (p.name, p.annotation, p.value, p.description)
        for p in parsed.constructor.docstring.parameters
    ] == [
        ("host", "str", None, "Where to connect."),
        ("timeout", "float", "1.0", "Seconds to wait."),
        ("hosts", None, None, "Hosts to pool."),
    ]
    assert "Only for one host." not in repr(parsed)
    assert "Any" not in parsed.definition


@pytest.mark.parametrize(
    ("source", "definition", "overloads"),
    [
        pytest.param(
            """
            class Client:
                @overload
                def __init__(self, host: str) -> None: ...
                def __init__(self, host: Any) -> None: ...
            """,
            "Client(host: str)",
            ["Client(host: str)"],
            id="one overload",
        ),
        pytest.param(
            """
            class Client:
                @overload
                def __new__(cls, host: str) -> Client: ...
                @overload
                def __new__(cls, host: bytes) -> Client: ...
                def __new__(cls, host: Any) -> Client: ...
            """,
            "Client(host: str)",
            ["Client(host: str)", "Client(host: bytes)"],
            id="__new__",
        ),
        pytest.param(
            """
            class Client:
                @overload
                def __init__(self) -> None: ...
                @overload
                def __init__(self, host: str) -> None: ...
                def __init__(self, host: Any = None) -> None: ...
            """,
            "Client()",
            ["Client()", "Client(host: str)"],
            id="an overload that takes nothing",
        ),
    ],
)
def test_parse_class_reads_each_shape_of_overloaded_constructor(
    visit: Callable[[str], griffe.Module], source: str, definition: str, overloads: list[str]
):
    module = visit("from typing import Any, overload\n" + dedent(source))

    parsed = parse_class(cast(griffe.Class, module["Client"]))

    assert parsed.definition == definition
    assert parsed.constructor is not None
    assert [overload.definition for overload in parsed.constructor.overloads] == overloads
    assert [p.name for p in parsed.constructor.docstring.parameters] == ["host"]


def test_parse_class_reads_constructor_overloads_declared_in_a_stub(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    package = tmp_path / "example"
    package.mkdir()
    _ = (package / "__init__.py").write_text(
        dedent('''
            class Client:
                """A connection.

                Args:
                    host: Where to connect.
                """

                def __init__(self, host):
                    pass
        ''')
    )
    _ = (package / "__init__.pyi").write_text(
        dedent("""
            from typing import overload

            class Client:
                @overload
                def __init__(self, host: str) -> None: ...
                @overload
                def __init__(self, host: bytes) -> None: ...
        """)
    )
    monkeypatch.syspath_prepend(tmp_path)

    parsed = parse_class(cast(griffe.Class, load_module("example")["Client"]))

    assert parsed.definition == "Client(host: str)"
    assert parsed.constructor is not None
    assert [o.definition for o in parsed.constructor.overloads] == [
        "Client(host: str)",
        "Client(host: bytes)",
    ]
    assert parsed.constructor.docstring.parameters[0].description == "Where to connect."


@pytest.mark.parametrize("heading", ["Other Parameters:", "Keyword Args:"])
def test_parse_class_takes_constructor_prose_from_the_last_parameter_section(
    visit: Callable[[str], griffe.Module], heading: str
):
    # what fumero has always done for a class without overloads: the later section is the one the
    # rows are described from, and changing that would change pages that never had overloads
    module = visit(f'''
        class TwoSections:
            """Two sections.

            Args:
                a: First.

            {heading}
                b: Second.
            """

            def __init__(self, a, b=0) -> None: ...
    ''')

    parsed = parse_class(cast(griffe.Class, module["TwoSections"]))

    assert parsed.constructor is not None
    assert [(p.name, p.description) for p in parsed.constructor.docstring.parameters] == [
        ("a", None),
        ("b", "Second."),
    ]


def test_parse_class_keeps_the_order_constructor_prose_is_taken_in(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        from typing import Any, overload

        class Plain:
            """A field-style class, whose constructor takes what its attributes hold.

            Attributes:
                size: How big.
            """

            size: int

            def __init__(self, size: int) -> None: ...

        class Client:
            """A connection.

            Args:
                host: From the class.
                port: From the class.

            Attributes:
                port: From the attributes.
                retries: From the attributes.
            """

            port: int
            retries: int

            @overload
            def __init__(self, host: str, port: int, retries: int) -> None: ...
            @overload
            def __init__(self, host: bytes, port: int, retries: int) -> None: ...
            def __init__(self, host: Any, port: int, retries: int) -> None:
                """Open it.

                Args:
                    host: From the constructor.
                """
    ''')

    plain = parse_class(cast(griffe.Class, module["Plain"]))
    client = parse_class(cast(griffe.Class, module["Client"]))

    assert plain.constructor is not None
    assert [p.description for p in plain.constructor.docstring.parameters] == ["How big."]
    assert client.constructor is not None
    assert [p.description for p in client.constructor.docstring.parameters] == [
        "From the constructor.",
        "From the class.",
        "From the attributes.",
    ]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(
            """
            @overload
            def search(text: str, limit: int = 10) -> list[str]: ...
            @overload
            def search(text: Iterable[str], limit: int = 10) -> list[list[str]]: ...
            """,
            ["search(text: str)", "search(text: Iterable[str])"],
            id="a parameter typed differently",
        ),
        pytest.param(
            """
            @overload
            def parse(value: str) -> int: ...
            @overload
            def parse(value: bytes, encoding: str = "utf-8") -> int: ...
            """,
            ["parse(value: str)", "parse(value: bytes, encoding: str)"],
            id="a parameter only one takes",
        ),
        pytest.param(
            """
            @overload
            def read(path: str) -> str: ...
            @overload
            def read(path: str, binary: bool) -> bytes: ...
            """,
            ["read(path: str)", "read(binary: bool)"],
            id="an overload that takes none of what tells them apart",
        ),
        pytest.param(
            """
            @overload
            def load(path: str, lazy: bool) -> str: ...
            @overload
            def load(path: str, lazy: bool) -> bytes: ...
            """,
            ["load(path: str, lazy: bool)", "load(path: str, lazy: bool)"],
            id="overloads that differ only in what they return",
        ),
    ],
)
def test_parse_function_labels_each_overload_by_what_tells_it_apart(
    visit: Callable[[str], griffe.Module], source: str, expected: list[str]
):
    name = expected[0].split("(")[0]
    module = visit(
        "from collections.abc import Iterable\nfrom typing import overload\n"
        + dedent(source)
        + f"def {name}(*args, **kwargs): ...\n"
    )

    function = parse_function(cast(griffe.Function, module[name]))

    assert [overload.label for overload in function.overloads] == expected


def test_parse_function_leaves_out_a_parameter_no_overload_takes(
    visit: Callable[[str], griffe.Module],
):
    module = visit("""
        from typing import Any, overload

        @overload
        def parse(value: str) -> int: ...
        def parse(value: Any, *args: Any, **options: Any) -> Any:
            \"\"\"Parse a value.

            Args:
                value: The thing to parse.
                *args: Passed on.
                **options: Passed on.
            \"\"\"
    """)

    function = parse_function(cast(griffe.Function, module["parse"]))

    assert [p.name for p in function.docstring.parameters] == ["value"]


def test_parse_class_has_no_constructor_parameters_when_no_overload_takes_any(
    visit: Callable[[str], griffe.Module],
):
    module = visit("""
        from typing import Any, overload

        class Client:
            @overload
            def __init__(self) -> None: ...
            @overload
            def __init__(self) -> None: ...
            def __init__(self, *args: Any, **kwargs: Any) -> None: ...

        class Lone:
            @overload
            def __init__(self, host: str) -> None: ...
            def __init__(self, host: Any, **options: Any) -> None: ...
    """)

    client = parse_class(cast(griffe.Class, module["Client"]))
    lone = parse_class(cast(griffe.Class, module["Lone"]))

    assert client.constructor is not None
    assert client.constructor.docstring.parameters == []
    assert lone.constructor is not None
    assert [p.name for p in lone.constructor.docstring.parameters] == ["host"]


def test_parse_function_has_no_overloads_for_a_plain_function(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        def connect(host: str) -> None:
            """Open a connection."""
    ''')

    assert parse_function(cast(griffe.Function, module["connect"])).overloads == []


def test_parse_docstring_takes_parameters_from_the_signature(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        def connect(host: str, port: int = 8080, timeout: float = 1.0) -> None:
            """Open a connection.

            Args:
                timeout: Seconds to wait.
                host: Where to connect.
            """
    ''')

    docstring = parse_docstring(cast(griffe.Function, module["connect"]))

    assert docstring.description == "Open a connection."
    assert [parameter.name for parameter in docstring.parameters] == ["host", "port", "timeout"]
    assert [parameter.description for parameter in docstring.parameters] == [
        "Where to connect.",
        None,
        "Seconds to wait.",
    ]
    assert docstring.parameters[1].value == "8080"


def test_parse_docstring_describes_variadic_parameters(visit: Callable[[str], griffe.Module]):
    module = visit('''
        def commit(*references: str, **options: str) -> str:
            """Register them.

            Args:
                *references: The representations.
                **options: How to register them.
            """
    ''')

    parameters = parse_docstring(cast(griffe.Function, module["commit"])).parameters

    assert [
        (parameter.name, parameter.value, parameter.description) for parameter in parameters
    ] == [
        ("references", None, "The representations."),
        ("options", None, "How to register them."),
    ]


def test_parse_docstring_describes_the_return_value(visit: Callable[[str], griffe.Module]):
    module = visit('''
        import pathlib


        def resolve() -> pathlib.Path:
            """Find the root.

            Returns:
                The directory everything is relative to.
            """
    ''')

    docstring = parse_docstring(cast(griffe.Function, module["resolve"]))

    assert docstring.returns is not None
    assert docstring.returns.annotation == "pathlib.Path"
    assert docstring.returns.description == "The directory everything is relative to."


def test_parse_docstring_records_what_a_function_raises(visit: Callable[[str], griffe.Module]):
    module = visit('''
        def connect() -> None:
            """Open a connection.

            Raises:
                TimeoutError: The host did not answer.
            """
    ''')

    docstring = parse_docstring(cast(griffe.Function, module["connect"]))

    assert [raised.annotation for raised in docstring.raises] == ["TimeoutError"]
    assert docstring.raises[0].description == "The host did not answer."


def test_parse_docstring_splits_examples_into_prose_and_code(
    visit: Callable[[str], griffe.Module],
):
    module = visit('''
        def connect() -> None:
            """Open a connection.

            Examples:
                Point it at a host.

                >>> connect()
            """
    ''')

    docstring = parse_docstring(cast(griffe.Function, module["connect"]))

    assert [admonition.kind for admonition in docstring.admonitions] == ["markdown", "example"]
    assert docstring.admonitions[0].content == "Point it at a host."
    assert docstring.admonitions[1].content == ">>> connect()"


def test_parse_docstring_keeps_an_admonition_as_a_callout(visit: Callable[[str], griffe.Module]):
    module = visit('''
        def connect() -> None:
            """Open a connection.

            Warning:
                The socket stays open.
            """
    ''')

    docstring = parse_docstring(cast(griffe.Function, module["connect"]))

    assert [admonition.kind for admonition in docstring.admonitions] == ["warning"]
    assert docstring.admonitions[0].content == "The socket stays open."


def test_parse_docstring_describes_declared_attributes(visit: Callable[[str], griffe.Module]):
    module = visit('''
        class Client:
            """A connection.

            Attributes:
                host: Where it points.
            """

            host: str = "localhost"
            port: int = 8080
            _retries: int = 3
    ''')

    docstring = parse_docstring(cast(griffe.Class, module["Client"]))

    assert [attribute.name for attribute in docstring.attributes] == ["host", "port"]
    assert docstring.attributes[0].description == "Where it points."
    assert docstring.attributes[1].description is None


def test_parse_docstring_of_an_undocumented_function_still_reads_the_signature(
    visit: Callable[[str], griffe.Module],
):
    module = visit("def connect(host: str) -> bool: ...")

    docstring = parse_docstring(cast(griffe.Function, module["connect"]))

    assert docstring.description is None
    assert [parameter.name for parameter in docstring.parameters] == ["host"]
    assert docstring.returns is not None
    assert docstring.returns.annotation == "bool"


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("def close() -> None: ...", id="returns None"),
        pytest.param("def close(): ...", id="unannotated"),
        pytest.param('def close() -> None:\n    """Close it."""', id="documented"),
    ],
)
def test_parse_docstring_has_no_return_for_a_function_that_returns_nothing(
    visit: Callable[[str], griffe.Module], source: str
):
    module = visit(source)

    assert parse_docstring(cast(griffe.Function, module["close"])).returns is None


def test_a_default_that_names_something_private_is_shown_as_an_ellipsis(
    visit: Callable[[str], griffe.Module],
):
    module = visit("""
        _KEEP = object()


        def change(tag: str | None = _KEEP, name: str = "ball", debug: bool = __debug__): ...
    """)
    function = cast(griffe.Function, module["change"])

    assert [parameter.value for parameter in parse_docstring(function).parameters] == [
        "...",
        "'ball'",
        "__debug__",
    ]
    assert parse_function_definition(function, width=200) == (
        "def change(tag: str | None = ..., name: str = 'ball', debug: bool = __debug__)"
    )


def test_a_value_that_names_something_private_is_left_off_an_attribute(
    visit: Callable[[str], griffe.Module],
):
    module = visit("""
        from dataclasses import field as _field


        class Model:
            extra: dict[str, str] = _field(default_factory=dict)
            kind: str = "asset"
    """)

    attributes = parse_class(cast(griffe.Class, module["Model"])).attributes

    assert {attribute.name: attribute.value for attribute in attributes} == {
        "extra": None,
        "kind": "'asset'",
    }


@pytest.mark.parametrize(
    "source, expected",
    [
        pytest.param(
            "def connect(host: str) -> None: ...",
            "def connect(host: str) -> None",
            id="annotated",
        ),
        pytest.param("def connect(host): ...", "def connect(host)", id="unannotated"),
        pytest.param(
            "def connect(host: str = 'localhost'): ...",
            "def connect(host: str = 'localhost')",
            id="annotated default",
        ),
        pytest.param(
            "def connect(host='localhost'): ...",
            "def connect(host='localhost')",
            id="unannotated default",
        ),
        pytest.param(
            "def connect(*args, **kwargs): ...",
            "def connect(*args, **kwargs)",
            id="variadic",
        ),
        pytest.param(
            "def connect(host, /, port, *, timeout): ...",
            "def connect(host, /, port, *, timeout)",
            id="kind markers",
        ),
        pytest.param(
            "def connect(host, /): ...",
            "def connect(host, /)",
            id="trailing positional marker",
        ),
        pytest.param(
            "import pathlib\n\n\ndef connect() -> pathlib.Path: ...",
            "def connect() -> pathlib.Path",
            id="return annotation",
        ),
    ],
)
def test_parse_function_definition(
    visit: Callable[[str], griffe.Module], source: str, expected: str
):
    function = cast(griffe.Function, visit(source)["connect"])

    assert parse_function_definition(function) == expected


def test_parse_function_definition_drops_the_receiver(visit: Callable[[str], griffe.Module]):
    module = visit("""
        class Client:
            def connect(self, host: str) -> None: ...
    """)

    function = cast(griffe.Function, module["Client.connect"])

    assert parse_function_definition(function) == "def connect(host: str) -> None"


def test_parse_function_definition_wraps_a_long_signature(
    visit: Callable[[str], griffe.Module],
):
    module = visit("""
        def connect(
            host: str, port: int, timeout: float, retries: int, backoff: float
        ) -> None: ...
    """)

    function = cast(griffe.Function, module["connect"])

    assert parse_function_definition(function) == dedent("""\
        def connect(
            host: str,
            port: int,
            timeout: float,
            retries: int,
            backoff: float,
        ) -> None""")


@pytest.mark.parametrize(
    "input, expected",
    [
        pytest.param("builtins.int", "int", id="builtin"),
        pytest.param("pathlib.Path", "Path", id="pathlib"),
        pytest.param("typing.Optional[builtins.str]", "Optional[str]", id="nested"),
        pytest.param("collections.abc.Sequence[str]", "Sequence[str]", id="collections.abc"),
        pytest.param("datetime.datetime", "datetime", id="datetime"),
        pytest.param("griffe.Module", "griffe.Module", id="another package is left alone"),
        pytest.param("int", "int", id="unqualified"),
    ],
)
def test_strip_stdlib_prefixes(input: str, expected: str):
    assert strip_stdlib_prefixes(input) == expected


@pytest.mark.parametrize(
    "input, expected",
    [
        pytest.param("fumero.Config", "Config", id="the documented module"),
        pytest.param("fumero.model.Module", "Module", id="one of its submodules"),
        pytest.param("list[fumero.Config]", "list[Config]", id="nested"),
        pytest.param("griffe.Module", "griffe.Module", id="another package is left alone"),
        pytest.param("fumero", "fumero", id="the module itself"),
        pytest.param("Config", "Config", id="already unqualified"),
    ],
)
def test_strip_module_prefix(input: str, expected: str):
    assert strip_module_prefix(input, "fumero") == expected
