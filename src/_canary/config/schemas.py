# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

import os
import typing
from typing import Any

from schema import And
from schema import Optional
from schema import Or
from schema import Regex
from schema import Schema
from schema import SchemaError
from schema import Use

from ..util import logging
from ..util.time import time_in_seconds

logger = logging.get_logger(__name__)


def vardict(arg: typing.Any) -> bool:
    if arg is None:
        return True
    if not isinstance(arg, dict):
        return False
    for key, value in arg.items():
        if not isinstance(key, str):
            return False
        if not isinstance(value, str):
            return False
    return True


def log_level_name(arg: typing.Any) -> str:
    logging_levels = ("TRACE", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
    if isinstance(arg, str):
        level_name = arg.upper()
        if level_name not in logging_levels:
            raise SchemaError(
                f"Wrong log level {level_name!r}, choose from {', '.join(logging_levels)}"
            )
        return level_name
    raise SchemaError(f"Wrong log level {arg!r}, choose from {', '.join(logging_levels)}")


def boolean(arg: typing.Any) -> bool:
    if isinstance(arg, str):
        return arg.lower() not in ("0", "off", "false", "no")
    return bool(arg)


positive_int = And(int, lambda x: x > 0)  # type: ignore
nonnegative_int = And(int, lambda x: x >= 0)  # type: ignore
optional_str = Or(str, None)  # type: ignore

any_schema = Schema({Optional(str): object}, ignore_extra_keys=True)

environment_schema = Schema(
    {
        Optional("set"): vardict,
        Optional("unset"): [str],
        Optional("prepend-path"): vardict,
        Optional("append-path"): vardict,
    }
)


default_view = {"name": "TestResults", "mode": "symlink", "when": "always", "only": "all"}
view_choices = {
    "mode": {"symlink", "hardlink", "copy"},
    "when": {"on_success", "on_failure", "always", "never"},
    "only": {"failed", "passed", "not_pass", "all"},
}


def validate_view(section: str) -> typing.Callable[[str], bool]:
    def inner(arg: str) -> bool:
        return arg in view_choices[section]

    return inner


workspace_schema = Schema(
    {
        Optional("view", default=default_view): {
            Optional("name", default=default_view["name"]): And(str, lambda s: os.pathsep not in s),
            Optional("mode", default=default_view["mode"]): And(str, validate_view("mode")),
            Optional("when", default=default_view["when"]): And(str, validate_view("when")),
            Optional("only", default=default_view["only"]): And(str, validate_view("only")),
        }
    }
)

#: Paths of the dissolved ``run`` section and the paths that replace them.
MOVED_PATHS = {"run:timeout": "timeout", "run:cache": "cache"}

_warned: set[str] = set()


def _deprecated(old: str, message: str) -> None:
    if old not in _warned:
        _warned.add(old)
        logger.warning(f"{old} is deprecated: {message}")


def moved_path(path: str) -> str:
    """*path*, with a prefix in :data:`MOVED_PATHS` replaced (with a warning) by its new one."""
    for old, new in MOVED_PATHS.items():
        if path == old or path.startswith(f"{old}:"):
            _deprecated(old, f"use {new}")
            return new + path[len(old) :]
    return path


def migrate_run_section(data: Any) -> Any:
    """*data*, with the settings of a ``run`` section moved to where they now live.

    ``run:timeout`` and ``run:cache`` become ``timeout`` and ``cache``; a setting given at
    both paths keeps the new path's value.  ``run:default_tag`` is dropped.
    """
    if not isinstance(data, dict) or "run" not in data:
        return data
    data = dict(data)
    run = data.pop("run")
    if not isinstance(run, dict):
        raise SchemaError(f"run: expected a mapping, got {run!r}")
    for key, value in run.items():
        if key in ("timeout", "cache"):
            _deprecated(f"run:{key}", f"use {key}")
            current = data.get(key)
            if isinstance(value, dict) and isinstance(current, dict):
                value = {**value, **current}
            elif current is not None:
                value = current
            data[key] = value
        elif key == "default_tag":
            _deprecated("run:default_tag", "it is ignored; a run without a path runs every test")
        else:
            raise SchemaError(f"run:{key} is not a configuration setting")
    return data


class ConfigSchema(Schema):
    """The configuration schema; it reads a ``run`` section's settings at their new paths."""

    def validate(self, data: typing.Any, **kwargs: typing.Any):
        if kwargs.pop("is_root_eval", True):
            data = migrate_run_section(data)
        return super().validate(data, is_root_eval=False, **kwargs)


plugin_schema = Schema({"name": str, Optional("path"): str})


config_schema = ConfigSchema(
    {
        Optional("debug"): Use(boolean),
        Optional("log_level"): Use(log_level_name),
        Optional("no_pager"): Use(boolean),
        Optional("workspace"): workspace_schema,
        Optional("plugins"): [Or(str, plugin_schema)],
        Optional("environment"): environment_schema,
        Optional("scratch"): any_schema,
        Optional("timeout"): {Optional(str): Use(time_in_seconds)},
        Optional("cache"): {Optional("dir"): optional_str},
        Optional("paths"): {Optional("remap"): [{"from": str, "to": str}]},
        Optional("system"): any_schema,
        Optional("aliases"): {str: str},
    },
    ignore_extra_keys=True,
)
testpaths_schema = Schema(
    {Optional("description"): str, "testpaths": [{"root": str, Optional("paths"): Or(None, [str])}]}
)


class EnvarSchema(Schema):
    def validate(self, data: typing.Any, **kwargs: typing.Any):
        is_root_eval = kwargs.pop("is_root_eval", True)
        kwargs["is_root_eval"] = False
        data = super().validate(data, **kwargs)
        if is_root_eval:
            validated: dict[str, typing.Any] = {}
            for key, val in data.items():
                name = key[7:].lower()
                if name.startswith(("timeout_",)):
                    root, _, leaf = name.partition("_")
                    validated.setdefault(root, {})[leaf] = val
                elif name.endswith("_polling_frequency"):
                    leaf, _, root = name.partition("_")
                    validated.setdefault(root, {})[leaf] = val
                elif name in ("history_mode", "disable_history"):
                    pass  # below: CANARY_HISTORY_MODE wins over CANARY_DISABLE_HISTORY
                else:
                    validated[name] = val
            if "CANARY_HISTORY_MODE" in data:
                validated["history"] = {"mode": data["CANARY_HISTORY_MODE"]}
            elif "CANARY_DISABLE_HISTORY" in data:
                validated["history"] = {"mode": "none" if data["CANARY_DISABLE_HISTORY"] else "rw"}
            return validated
        return data


def _history_mode(raw: str) -> str:
    """``CANARY_HISTORY_MODE``: an invalid value warns and reads and writes the history."""
    if raw in ("none", "r", "w", "rw"):
        return raw
    logger.warning(f"Invalid history mode: {raw}")
    return "rw"


environment_variable_schema = EnvarSchema(
    {
        Optional("CANARY_DEBUG"): Use(boolean),
        Optional("CANARY_LOG_LEVEL"): Use(log_level_name),
        Optional("CANARY_PLUGINS"): Use(lambda x: [_.strip() for _ in x.split(",") if _.strip()]),
        Optional(Regex(r"^CANARY_TIMEOUT_\w+$")): Use(time_in_seconds),
        Optional("CANARY_TESTCASE_POLLING_FREQUENCY"): Use(time_in_seconds),
        Optional("CANARY_HISTORY_MODE"): Use(_history_mode),
        Optional("CANARY_DISABLE_HISTORY"): Use(boolean),
    },
    ignore_extra_keys=True,
)

# -------------------------------------------------------------------------
# Learn capability / skill provider schemas
# -------------------------------------------------------------------------


def _non_empty_string(value: object) -> str:
    if not isinstance(value, str):
        raise TypeError(f"expected str, got {type(value).__name__}")
    value = value.strip()
    if not value:
        raise ValueError("expected non-empty string")
    return value


def _learn_namespace(value: object) -> str:
    """Validate a learn-data provider namespace.

    Provider namespaces are used as top-level query path components, e.g.

        core.overview
        pyt.directives
        hpc.batching

    Keep the character set conservative so selectors remain unambiguous.
    """
    text = _non_empty_string(value)
    if not text.replace("_", "").replace("-", "").isalnum():
        raise ValueError(
            "learn namespace must contain only letters, digits, underscores, "
            f"and hyphens; got {value!r}"
        )
    return text


json_scalar_schema: Or = Or(str, int, float, bool, type(None))

# Recursive JSON-like data.  The schema package does not make recursive schemas
# especially elegant, so for capability payloads we validate only that the root
# payload is a dict.  Individual nested values remain JSON-compatible by
# construction because they are loaded from JSON or returned by trusted plugins.
query_payload_schema = dict


skill_schema = Schema(
    {
        "name": And(str, Use(_non_empty_string)),
        "description": And(str, Use(_non_empty_string)),
        "body": str,
        Optional(str): object,
    },
    ignore_extra_keys=False,
)


skills_payload_schema = Schema({str: skill_schema})


query_document_base_schema: dict[str, Any] = {
    "schema_version": And(str, Use(_non_empty_string)),  # type: ignore[arg-type]
    "namespace": And(str, Use(_learn_namespace)),  # type: ignore[arg-type]
}


capabilities_provider_schema = Schema(
    {**query_document_base_schema, "capabilities": query_payload_schema}, ignore_extra_keys=False
)


skills_provider_schema = Schema(
    {**query_document_base_schema, "skills": skills_payload_schema}, ignore_extra_keys=False
)
