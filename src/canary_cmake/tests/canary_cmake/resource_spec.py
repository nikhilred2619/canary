# Copyright NTESS. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: MIT

from canary_cmake.ctest import validate_resource_specs


def test_ctest_schema():
    data = {
        "local": {
            "cpus": [{"id": "0", "slots": 1}, {"id": "1", "slots": 1}],
            "gpus": [{"id": "0", "slots": 1}],
        }
    }
    validate_resource_specs(data)


def test_ctest_resource_spec_file_format():
    data = {
        "version": {"major": 1, "minor": 0},
        "local": [{"gpus": [{"id": "0", "slots": 4}, {"id": "1"}], "crypto_chips": []}],
    }
    assert validate_resource_specs(data)["local"] == {
        "gpus": [{"id": "0", "slots": 4}, {"id": "1", "slots": 1}],
        "crypto_chips": [],
    }


def test_resource_sets_are_merged():
    data = {"local": [{"gpus": [{"id": "0"}]}, {"gpus": [{"id": "1"}]}]}
    assert validate_resource_specs(data)["local"] == {
        "gpus": [{"id": "0", "slots": 1}, {"id": "1", "slots": 1}]
    }
