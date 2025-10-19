from argparse import ArgumentParser
from dataclasses import dataclass
from functools import cmp_to_key
from pathlib import Path
from typing import Generator, Generic, TypeVar

from pdfminer.high_level import extract_pages
from pdfminer.layout import (LTChar, LTComponent, LTPage, LTTextContainer,
                             LTTextLineHorizontal)
from typing_extensions import Self

T = TypeVar("T", bound=LTComponent)


class Component(Generic[T]):
    source: T
    left: float
    top: float
    right: float
    bottom: float

    def __init__(self, source: T, **kwargs) -> None:
        super().__init__(**kwargs)
        self.source = source
        (self.left, self.bottom, self.right, self.top) = self.source.bbox

    def expand(self, other: Self) -> Self:
        self.left = min(self.left, other.left)
        self.bottom = min(self.bottom, other.bottom)
        self.right = max(self.right, other.right)
        self.top = max(self.top, other.top)
        return self

    def translate(self, x: float, y: float) -> Self:
        self.left += x
        self.right += x
        self.top += y
        self.bottom += y

        return self

    def height(self) -> float:
        return self.source.height

    def is_inline_with(self, other: Self) -> bool:
        return self.top > other.bottom and self.bottom < other.top

    def is_before(self, other: Self) -> bool:
        if self.is_inline_with(other):
            return self.left < other.left
        return self.top > other.top

    def hoffset(self, other: Self) -> float:
        return self.left - other.left

    def voffset(self, other: Self) -> float:
        return self.bottom - other.top


class Char(Component[LTChar]):
    def __str__(self) -> str:
        return str(self.source.get_text())


class Line(Component[LTTextLineHorizontal]):
    _chars: list[Char] = []

    def __init__(self, source: LTTextLineHorizontal, **kwargs) -> None:
        super().__init__(source, **kwargs)
        self._chars = [Char(char) for char in self.source if isinstance(char, LTChar)]

    def add(self, other: Self) -> Self:
        self.expand(other)
        self._chars.extend(other.chars())

        return self

    def chars(self) -> list[Char]:
        return self._chars

    def __str__(self) -> str:
        return "".join([str(char) for char in self.chars()])


class Page(Component[LTPage]):
    def id(self) -> int:
        return self.source.pageid

    def lines(self) -> list[Line]:
        return sorted(
            [
                Line(text)
                for component in self.source
                if isinstance(component, LTTextContainer)
                for text in component
                if isinstance(text, LTTextLineHorizontal)
            ],
            key=cmp_to_key(lambda a, b: -1 if a.is_before(b) else 1),
        )


@dataclass
class Args:
    input: Path
    page: int
    take: int
    min_line_height: float
    min_char_height: float
    min_indent_width: float
    min_top_offset: float

    @staticmethod
    def make() -> "Args":
        parser = ArgumentParser()
        parser.add_argument("input", type=Path)
        parser.add_argument("--page", type=int, default=7)
        parser.add_argument("--take", type=int, default=3)
        parser.add_argument("--min-line-height", type=float, default=9.5)
        parser.add_argument("--min-char-height", type=float, default=8.1)
        parser.add_argument("--min-indent-width", type=float, default=10.0)
        parser.add_argument("--min-top-offset", type=float, default=70.0)
        data = parser.parse_args()
        args = Args(**vars(data))
        return args

    def pages(self) -> Generator[Page, None, None]:
        page_range = range(self.page, self.page + self.take)
        for page in extract_pages(self.input):
            if page.pageid < page_range.start:
                continue
            if page.pageid >= page_range.stop:
                break
            yield Page(page)

    def lines(self, page: Page) -> Generator[Line, None, None]:
        for line in page.lines():
            if (
                line.height() >= self.min_line_height
                and page.top - line.bottom >= self.min_top_offset
            ):
                yield line

    def text(self, line: Line) -> str:
        chars = [
            str(char) for char in line.chars() if char.height() >= self.min_char_height
        ]
        return "".join(chars)

    def is_newline(self, subject: Component, other: Component) -> bool:
        return other.bottom - subject.top >= self.min_line_height


if __name__ == "__main__":
    args = Args.make()

    previous: Line | None = None
    for page in args.pages():
        for current in args.lines(page):
            if previous == None:
                previous = current
                continue

            if current.is_inline_with(previous):
                previous.add(current)
                continue

            print(args.text(previous))

            if args.is_newline(current, previous):
                print("")

            previous = current

    if previous != None:
        print(args.text(previous))
