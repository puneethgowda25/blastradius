"""The shapes of data passed between collector, graph and ranker."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Asset:
    name: str
    asset_type: str
    data: dict
    location: str = ""


@dataclass(frozen=True)
class Policy:
    resource: str
    asset_type: str
    bindings: list  # [(role, [member, ...]), ...]


@dataclass(frozen=True)
class Use:
    asset_type: str
    name: str
    field: str            # where in the settings the account appears: the evidence
    state: str            # "running", "configured" or "stopped"
    public: bool = False

    @property
    def short_name(self) -> str:
        return self.name.rsplit("/", 1)[-1]


@dataclass(frozen=True)
class Grant:
    role: str
    resource: str
    member: str


@dataclass
class Impact:
    found: bool
    uses: list = field(default_factory=list)    # current dependencies
    past: list = field(default_factory=list)    # builds, old revisions, backups
    roles: list = field(default_factory=list)   # access the account holds
    actors: list = field(default_factory=list)  # who can act as it
    unchecked: list = field(default_factory=list)  # could use it, but the data can't say
