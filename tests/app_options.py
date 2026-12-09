# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

import argparse
import dataclasses
from typing import Any
from typing import Literal

import pydantic
import pytest

from _canary.api.dispatch import EndpointRegistry
from _canary.api.options import from_request
from _canary.api.options import request_model
from _canary.app.options import description
from _canary.app.options import field
from _canary.cli.options import Merge
from _canary.cli.options import argument_type
from _canary.cli.options import from_namespace


def seconds(value: str) -> dict[str, float]:
    key, sep, num = value.partition("=")
    if not sep:
        raise ValueError(f"expected key=value, got {value!r}")
    return {key: float(num)}


@dataclasses.dataclass
class Opts:
    """Options for a test."""

    paths: list[str] = field(default_factory=list, description="Paths")
    keyword: list[str] = field(default_factory=list, description="Keyword")
    workers: int | None = field(default=None, description="Workers")
    only: Literal["all", "failed"] | None = field(default=None, description="Only")
    fail_fast: bool = field(default=False, description="Fail fast")
    timeout: dict[str, float] = field(default_factory=dict, description="Timeouts")
    wipe: bool = field(default=False, description="Wipe")


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(exit_on_error=False)
    parser.add_argument("-k", dest="keyword", action="append")
    parser.add_argument("--workers", dest="workers", type=int)
    parser.add_argument("--only", dest="only", choices=("all", "failed"))
    parser.add_argument("--fail-fast", dest="fail_fast", action="store_true")
    parser.add_argument(
        "--timeout", dest="timeout", action=Merge, start=dict, type=argument_type(seconds)
    )
    parser.add_argument("-w", dest="wipe", action="store_true")
    parser.add_argument("paths", nargs="*")
    return parser


def parse(*argv: str) -> Opts:
    return from_namespace(Opts, make_parser().parse_args(argv))


def test_unset_arguments_take_the_dataclass_defaults():
    assert parse() == Opts()


def test_the_command_line_builds_the_dataclass():
    opts = parse(
        "-k", "a", "-k", "b", "--workers", "3", "--only", "failed", "--fail-fast",
        "--timeout", "session=10", "--timeout", "test=2", "-w", "x", "y",
    )  # fmt: skip
    assert opts == Opts(
        paths=["x", "y"],
        keyword=["a", "b"],
        workers=3,
        only="failed",
        fail_fast=True,
        timeout={"session": 10.0, "test": 2.0},
        wipe=True,
    )


def test_description_is_the_fields():
    assert description(Opts, "workers") == "Workers"
    with pytest.raises(KeyError, match="Opts has no field 'nodes'"):
        description(Opts, "nodes")


def test_parse_error_keeps_its_message(capsys):
    parser = make_parser()
    parser.exit_on_error = True
    with pytest.raises(SystemExit):
        parser.parse_args(["--timeout", "bogus"])
    assert "expected key=value, got 'bogus'" in capsys.readouterr().err


def test_request_model_takes_api_fields_as_json():
    model = request_model(Opts)
    assert "wipe" not in model.model_fields
    assert model.model_fields["workers"].description == "Workers"
    request = model.model_validate({"keyword": ["a"], "timeout": {"session": 600}})
    assert from_request(Opts, request) == Opts(keyword=["a"], timeout={"session": 600.0})
    with pytest.raises(pydantic.ValidationError):
        model.model_validate({"wipe": True})
    with pytest.raises(pydantic.ValidationError):
        model.model_validate({"only": "bogus"})


def test_endpoint_may_take_an_options_dataclass():
    def handler(request: Opts, ctx) -> dict:
        """Handle a test request."""
        return {"workers": request.workers}

    registry = EndpointRegistry()
    registry.register("/test", handler, lane="work")
    endpoint = registry.get("/test")
    assert endpoint is not None and endpoint.options is Opts
    body = endpoint.model.model_validate({"workers": 2})
    ctx: Any = None
    assert endpoint(body, ctx) == {"workers": 2}


@dataclasses.dataclass
class Point:
    x: int = 0
    y: int = 0


def coords(value: str) -> dict[str, int]:
    key, _, num = value.partition("=")
    return {key: int(num)}


@dataclasses.dataclass
class Merged:
    style: dict[str, str] = field(default_factory=lambda: {"name": "short"}, description="Style")
    point: Point | None = field(default=None, description="Point")


def test_repeated_dict_list_and_dataclass_options_merge_into_their_start():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--style",
        dest="style",
        action=Merge,
        start=lambda: {"name": "short"},
        type=argument_type(seconds),
    )
    parser.add_argument("--point", dest="point", action=Merge, start=Point, type=coords)
    parser.add_argument("--tags", dest="tags", action=Merge, start=list, type=str.split)
    assert from_namespace(Merged, parser.parse_args([])) == Merged()
    ns = parser.parse_args(
        ["--style", "live=1", "--point", "y=2", "--point", "x=1", "--tags", "a b", "--tags", "c"]
    )
    assert from_namespace(Merged, ns) == Merged(
        style={"name": "short", "live": 1.0}, point=Point(x=1, y=2)
    )
    assert ns.tags == ["a", "b", "c"]
