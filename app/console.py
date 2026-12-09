"""Reading from and printing to the console."""
from __future__ import annotations

import getpass
from typing import Callable

from .models import AppError


class GoBack(Exception):
    """The user pressed Ctrl+C to leave the current screen."""


class Console:
    def __init__(self, read: Callable[[str], str] = input, write: Callable[[str], None] = print):
        self._read = read
        self._write = write

    def show(self, text: str = "") -> None:
        # Drop control characters, so stored text cannot interfere with the screen.
        self._write("".join(ch for ch in text if ch.isprintable() or ch in "\n "))

    def heading(self, text: str) -> None:
        self.show(f"\n=== {text} ===")

    def _ask(self, prompt: str) -> str:
        try:
            return self._read(prompt).strip()
        except KeyboardInterrupt:
            self.show()
            raise GoBack

    def ask(self, prompt: str, default: str = "") -> str:
        """Ask until something is entered. With a default, Enter keeps it."""
        while True:
            answer = self._ask(f"{prompt} [{default}]: " if default else f"{prompt}: ")
            if answer or default:
                return answer or default
            self.show("Please enter a value, or press Ctrl+C to go back.")

    def wait(self, prompt: str) -> None:
        self._ask(prompt)

    def password(self, prompt: str) -> str:
        try:
            try:
                return getpass.getpass(prompt + ": ", echo_char="*")
            except TypeError:  # Before Python 3.14
                return getpass.getpass(prompt + ": ")
        except KeyboardInterrupt:
            self.show()
            raise GoBack

    def choose(self, options: list[str]) -> int:
        """Show a numbered list and return the position chosen."""
        for number, option in enumerate(options, 1):
            self.show(f"{number}. {option}")
        while True:
            answer = self._ask("> ")
            if answer.isascii() and answer.isdigit() and 1 <= int(answer) <= len(options):
                return int(answer) - 1
            self.show(f"That is not on the menu. Please enter a number from 1 to {len(options)}.")

    def yes(self, question: str) -> bool:
        while True:
            answer = self._ask(f"{question} (y/n): ").lower()
            if answer in ("y", "yes", "n", "no"):
                return answer.startswith("y")

    def table(self, headers: list[str], rows: list[list]) -> None:
        cells = [[str(v)[:38] for v in row] for row in [headers, *rows]]
        widths = [max(len(row[i]) for row in cells) for i in range(len(headers))]
        for number, row in enumerate(cells):
            self.show("  ".join(v.ljust(w) for v, w in zip(row, widths)).rstrip())
            if number == 0:
                self.show("  ".join("-" * w for w in widths))

    def attempt(self, action: Callable[[], None]) -> bool:
        """Run one action. Show expected problems instead of crashing."""
        try:
            action()
            return True
        except GoBack:
            return False
        except AppError as error:
            self.show(f"\n{error}")
            return False
