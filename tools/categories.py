"""Subject categories on the homepage, and which tool domains each one shows."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    slug: str  # also the key for its links in tools/resources.py
    name: str
    icon: str  # Bootstrap Icons class
    domains: tuple[str, ...]  # tools whose Tool.domain is listed here appear as tiles


CATEGORIES = (
    Category("mathematics", "Mathematics", "bi-calculator", ("math", "stats")),
    Category("physics", "Physics", "bi-lightning-charge", ("physics",)),
    Category("chemistry", "Chemistry", "bi-droplet-half", ("chemistry",)),
    Category("computer-science", "Computer Science", "bi-cpu", ("cs",)),
    Category("biology", "Biology", "bi-tree", ("biology",)),
    Category("units", "Units & Measures", "bi-rulers", ("units",)),
    Category("constants", "Constants & Data", "bi-database", ("constants",)),
)
