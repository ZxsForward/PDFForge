from enum import Enum


class SplitMode(str, Enum):
    EVERY_PAGE = "every_page"
    EVERY_N = "every_n"
    RANGES = "ranges"
