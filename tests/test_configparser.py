"""Tests of validation and defaults for the YAML configuration."""

import copy

import pytest
import yaml
from pydantic import ValidationError

from grid3d_maps.avghc import _configparser

HC = "grid3d_hc_thickness"
AVG = "grid3d_average_map"

MAPSETTINGS = {
    "xori": 458300,
    "xinc": 50,
    "yori": 5928800,
    "yinc": 50,
    "ncol": 200,
    "nrow": 200,
}


def test_hc_thickness_defaults():
    """Missing settings get defaults, while optional settings are not added."""
    config = {"input": {"eclroot": "REEK", "dates": [19991201, "20010101-19991201"]}}

    assert _configparser.yconfig_set_defaults(config, HC) == {
        "input": {"eclroot": "REEK", "dates": ["19991201", "20010101-19991201"]},
        "title": "SomeField",
        "computesettings": {
            "tuning": {"zone_avg": False, "coarsen": 1},
            "mask_zeros": False,
            "mode": "oil",
            "method": "use_poro",
            "unit": "m",
            "mask_outside": False,
            "shc_interval": [0.0001, 1.0],
            "critmode": None,
            "zone": False,
            "all": True,
        },
        "plotsettings": {},
        "zonation": {"zname": "all", "yamlfile": None, "zonefile": None},
        "mapsettings": None,
        "output": {
            "mapfile": "hc_thickness",
            "plotfile": None,
            "legacydateformat": False,
            "mapfolder": "fmu-dataio",
            "plotfolder": None,
            "tag": None,
            "prefix": None,
            "lowercase": True,
        },
    }


def test_average_map_gets_no_hc_thickness_defaults():
    config = {"input": {"PORO": "$eclroot.INIT"}, "computesettings": {"all": True}}

    newconfig = _configparser.yconfig_set_defaults(config, AVG)

    assert newconfig["input"] == {"PORO": "$eclroot.INIT"}
    assert newconfig["computesettings"] == {
        "all": True,
        "tuning": {"zone_avg": False, "coarsen": 1},
        "mask_zeros": False,
    }


def test_given_settings_are_kept_as_given():
    config = {
        "title": None,
        "input": {
            "PORO": "$eclroot.INIT",
            "eclroot": "REEK",
            "stoiip": {None: "stoiip.roff"},
            "unknown": {"any": ["thing"]},
        },
        "computesettings": {
            "mode": "stoiip",
            "shc_interval": [0, 1],
            "mask_outside": 1,
            "tuning": {"coarsen": 3, "unknown": 1},
        },
        "plotsettings": None,
        "mapsettings": {"templatefile": "template.gri"},
        "filters": None,
        "output": {"tag": "mytag", "lowercase": False},
        "unknown": 1,
    }
    given = copy.deepcopy(config)

    newconfig = _configparser.yconfig_set_defaults(config, HC)

    assert config == given
    assert list(newconfig["input"]) == [*given["input"], "dates", "xhcpv"]

    def assert_given_is_kept(given, new):
        for key, value in given.items():
            if isinstance(value, dict):
                assert_given_is_kept(value, new[key])
            else:
                assert new[key] == value
                assert type(new[key]) is type(value)

    assert_given_is_kept(given, newconfig)


@pytest.mark.parametrize(
    "appname, section, value, location",
    [
        (HC, "input", None, "input"),
        (HC, "input", {"dates": 19991201}, "input.dates"),
        (HC, "computesettings", {"zone": "yes"}, "computesettings.zone"),
        (HC, "computesettings", {"shc_interval": [1]}, "computesettings.shc_interval"),
        (HC, "output", {"mapfolder": None}, "output.mapfolder"),
        (HC, "zonation", {"zranges": [{"Z1": [1, 5.5]}]}, "zonation.zranges.0.Z1.1"),
        (HC, "filters", [{"name": "PORO", "intvrange": [0, 1]}], "filters.0"),
        (HC, "filters", [{"name": "PORO", "source": "x.roff"}], "filters.0"),
        (HC, "mapsettings", {**MAPSETTINGS, "ncol": 200.0}, "mapsettings.ncol"),
        (AVG, "mapsettings", {"xori": 0, "yori": 0, "ncol": 2}, "mapsettings"),
        (AVG, "computesettings", {"zone": True}, "computesettings.all"),
    ],
)
def test_invalid_settings_are_rejected(appname, section, value, location):
    config = {
        "input": {"eclroot": "REEK", "dates": [19991201]},
        "computesettings": {"all": True},
        section: value,
    }

    with pytest.raises(ValidationError) as error:
        _configparser.yconfig_set_defaults(config, appname)

    errors = error.value.errors()
    assert [".".join(str(loc) for loc in err["loc"]) for err in errors] == [location]


def test_zonation_from_file_is_validated(tmp_path):
    zonefile = tmp_path / "zonation.yml"
    zonefile.write_text(yaml.dump({"zranges": [{"Z1": [1]}]}))
    config = {
        "input": {"eclroot": "REEK", "dates": [19991201]},
        "zonation": {"yamlfile": str(zonefile)},
    }
    config = _configparser.yconfig_set_defaults(config, HC)

    with pytest.raises(ValidationError, match="zranges"):
        _configparser.yconfig_addons(config, HC)
