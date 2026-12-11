"""Pydantic models for validation and default values of the YAML configuration.

The models describe the configuration as it enters ``yconfig_set_defaults`` in
``_configparser``; i.e. after the command line overrides, and after the alternative
formats for dates and properties are converted.

Validation is strict, so values are never converted to the expected type. Settings
that are unknown to the models are accepted and kept as given. This goes e.g. for the
properties in ``input`` and for the settings per zone or property in ``plotsettings``.
"""

import copy
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _NotGiven:
    def __repr__(self):
        return "NOT_GIVEN"


# Default for settings that are validated when given, and left out when they are not.
# The code using the configuration tests if such settings are present.
NOT_GIVEN: Any = _NotGiven()

Number = int | float

# yes/no settings which the code only tests for truth, so 0 and 1 work as well.
# This does not go for 'zone' and 'all', where the code takes all but True as no.
Flag = bool | Literal[0, 1]

# [min, max]
Interval = Annotated[list[Number], Field(min_length=2)]
PlotRange = Annotated[list[Number | None], Field(min_length=2)]

# a file, or {name of the property in the file: file}
HcVolumeSource = str | Annotated[dict[str | None, str], Field(min_length=1)]

# {zone name: [first layer, last layer]}
ZoneLayers = Annotated[
    dict[str, Annotated[list[int], Field(min_length=2)]], Field(min_length=1)
]
# {zone name: [zone numbers in the zone property]}
ZoneNumbers = Annotated[dict[str, list[int]], Field(min_length=1)]
# {super zone name: [zone names]}
SuperZone = Annotated[dict[str, list[str]], Field(min_length=1)]


class _Settings(BaseModel):
    model_config = ConfigDict(extra="allow", strict=True)

    def apply_defaults(self, given: dict) -> None:
        """Add the default values to ``given`` for the settings it does not have."""
        for name in type(self).model_fields:
            value = getattr(self, name)
            if isinstance(value, _Settings):
                value.apply_defaults(given.setdefault(name, {}))
            elif name not in given and value is not NOT_GIVEN:
                given[name] = copy.deepcopy(value)


class InputSettings(_Settings):
    """The ``input`` section; the other settings here are the properties to read."""

    eclroot: str | None = NOT_GIVEN
    folderroot: str | None = NOT_GIVEN
    grid: str = NOT_GIVEN
    dates: list[int | str] = NOT_GIVEN


class HcInputSettings(InputSettings):
    """The ``input`` section for HC thickness, where HC volumes may be read directly."""

    stooip: HcVolumeSource = NOT_GIVEN
    goip: HcVolumeSource = NOT_GIVEN
    hcpv: HcVolumeSource = NOT_GIVEN
    stoiip: HcVolumeSource = NOT_GIVEN
    giip: HcVolumeSource = NOT_GIVEN


class Tuning(_Settings):
    zone_avg: Flag = False
    coarsen: int = 1


class ComputeSettings(_Settings):
    tuning: Tuning = Field(default_factory=Tuning)
    mask_zeros: Flag = False


class AverageComputeSettings(ComputeSettings):
    # 'zone' is only read when zones are defined, while 'all' is always read
    zone: bool = NOT_GIVEN
    all: bool


class HcComputeSettings(ComputeSettings):
    # oil, gas, both, comb or rock when computing from saturations. It is also used
    # to name the result, which is all it does when HC volumes are read directly.
    mode: str = "oil"
    # use_poro, use_porv, dz_only or rock
    method: str = "use_poro"
    unit: str = "m"
    mask_outside: Flag = False
    shc_interval: Interval = [0.0001, 1.0]
    # name of a critical saturation property in the INIT file
    critmode: str | Literal[False] | None = None
    zone: bool = False
    all: bool = True


class PlotSettings(_Settings):
    """The general settings in the ``plotsettings`` section."""

    xlabelrotation: Number = NOT_GIVEN
    valuerange: PlotRange = NOT_GIVEN
    diffvaluerange: PlotRange = NOT_GIVEN
    faultpolygons: str | None = NOT_GIVEN
    colortable: str = NOT_GIVEN


class ZoneProperty(_Settings):
    name: str | None
    source: str
    zones: list[ZoneNumbers]


class ZonationSettings(_Settings):
    zname: str = "all"
    yamlfile: str | None = None
    zonefile: str | None = None
    zranges: list[ZoneLayers] = NOT_GIVEN
    superranges: list[SuperZone] = NOT_GIVEN
    zproperty: ZoneProperty = NOT_GIVEN


class MapSettings(_Settings):
    """A template map, or else the geometry of an unrotated map."""

    templatefile: str = NOT_GIVEN
    xori: Number = NOT_GIVEN
    yori: Number = NOT_GIVEN
    xinc: Number = NOT_GIVEN
    yinc: Number = NOT_GIVEN
    ncol: int = NOT_GIVEN
    nrow: int = NOT_GIVEN

    @model_validator(mode="after")
    def _geometry_is_complete(self):
        geometry = ("xori", "yori", "xinc", "yinc", "ncol", "nrow")
        missing = [name for name in geometry if getattr(self, name) is NOT_GIVEN]
        if self.templatefile is NOT_GIVEN and missing:
            raise ValueError(
                f"{', '.join(missing)} must be given when 'templatefile' is not"
            )
        return self


class OutputSettings(_Settings):
    mapfile: str = "hc_thickness"
    plotfile: str | None = None
    legacydateformat: Flag = False
    mapfolder: str = "fmu-dataio"
    plotfolder: str | None = None
    tag: str | None = None
    prefix: str | None = None
    lowercase: Flag = True


class FilterSettings(_Settings):
    """A filter on a property (``name``), and/or on depth (``tvdrange``)."""

    name: str = NOT_GIVEN
    source: str = NOT_GIVEN
    discrete: Flag = NOT_GIVEN
    # the codes to keep, optionally as {code: code name}
    discrange: list[int] | dict[int, Any] | None = NOT_GIVEN
    intvrange: Interval | None = NOT_GIVEN
    tvdrange: Interval = NOT_GIVEN

    @model_validator(mode="after")
    def _property_filter_is_complete(self):
        if self.name is NOT_GIVEN:
            return self
        if self.source is NOT_GIVEN:
            raise ValueError("'source' must be given together with 'name'")
        is_discrete = self.discrete is not NOT_GIVEN and bool(self.discrete)
        has_intvrange = self.intvrange is not NOT_GIVEN and self.intvrange is not None
        if not is_discrete and not has_intvrange:
            raise ValueError("'intvrange' must be given unless the filter is discrete")
        return self


class Config(_Settings):
    """The settings which are common for all scripts."""

    # only used in plots, where it must be a string
    title: str | None = "SomeField"
    input: InputSettings
    computesettings: ComputeSettings = Field(default_factory=ComputeSettings)
    plotsettings: PlotSettings | None = Field(default_factory=PlotSettings)
    zonation: ZonationSettings = Field(default_factory=ZonationSettings)
    mapsettings: MapSettings | None = None
    output: OutputSettings = Field(default_factory=OutputSettings)
    filters: list[FilterSettings] | None = NOT_GIVEN


class AverageMapConfig(Config):
    computesettings: AverageComputeSettings


class HcThicknessConfig(Config):
    input: HcInputSettings
    computesettings: HcComputeSettings = Field(default_factory=HcComputeSettings)


def config_model(appname: str) -> type[Config]:
    """Get the model for the configuration of the given script."""
    if appname == "grid3d_hc_thickness":
        return HcThicknessConfig
    if appname == "grid3d_average_map":
        return AverageMapConfig
    return Config
