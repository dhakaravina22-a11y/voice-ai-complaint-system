"""Recording or typing a problem, and checking the draft."""
from __future__ import annotations

from ..models import AppError, Draft, Priority, ServiceUnavailable
from ..speech import read_audio_file


class VoiceScreens:
    def _record(self) -> None:
        self.ui.show("\nSpeak in English, Hindi or both. Say the problem and your seat number.")
        self.ui.wait("Press Enter to start recording, and Enter again to stop. ")
        self._from_audio(lambda: (self.recorder.record(lambda: self.ui.wait("[Recording...] ")), "audio/wav"))

    def _audio_file(self) -> None:
        path = self.ui.ask("Full path of the audio file")
        self._from_audio(lambda: read_audio_file(path))

    def _from_audio(self, get_audio) -> None:
        try:
            text = self.s.drafts.transcribe(*get_audio())
        except ServiceUnavailable as error:
            self.ui.show(f"\n{error}")
            if self.ui.yes("Would you like to type the complaint instead?"):
                self._type()
            return
        self.ui.show(f"\nYou said: {text}")
        self._from_text(text)

    def _type(self) -> None:
        self._from_text(self.ui.ask("Describe the problem, with your seat number"))

    def _from_text(self, text: str) -> None:
        try:
            draft = self.s.drafts.draft(text)
        except ServiceUnavailable as error:
            self.ui.show(f"\n{error}\nYour words have been kept. Please fill in the details yourself.")
            draft = Draft(transcript=text)
        if not draft.it_related:
            raise AppError("This system handles IT complaints only.")
        if draft.multiple_problems:
            raise AppError("You described more than one problem. Please raise each one as a separate complaint.")
        self._review(draft)

    def _review(self, draft: Draft) -> None:
        self._fill_missing(draft)
        while True:
            self.ui.heading("Your complaint")
            for label, value in (("Title", draft.title), ("Description", draft.description),
                                 ("Seat", draft.seat), ("Category", draft.category),
                                 ("Priority", draft.priority)):
                self.ui.show(f"{label + ':':<13}{value}")
            self.ui.show()
            choice = self.ui.choose(["Submit", "Edit", "Re-record", "Discard"])
            if choice == 0:
                return self._submit(draft)
            if choice == 1:
                self._edit(draft)
            elif choice == 2:
                return self._record()
            else:
                self.ui.show("Discarded.")
                return

    def _fill_missing(self, draft: Draft) -> None:
        if not draft.description:
            draft.description = self.ui.ask("What is the problem?")
        if not draft.title:
            draft.title = draft.description[:60]
        if not draft.seat:
            draft.seat = self.ui.ask("What is your seat number? (Enter Remote if you have none)")
        if not draft.category:
            draft.category = self._pick_category()

    def _pick_category(self) -> str:
        names = self.s.drafts.category_names()
        self.ui.show("\nCategory:")
        return names[self.ui.choose(names)]

    def _pick_priority(self) -> Priority:
        levels = list(Priority)
        self.ui.show("\nPriority:")
        return levels[self.ui.choose(levels)]

    def _edit(self, draft: Draft) -> None:
        choice = self.ui.choose(["Title", "Description", "Seat", "Category", "Priority", "Back"])
        if choice == 0:
            draft.title = self.ui.ask("Title", draft.title)
        elif choice == 1:
            draft.description = self.ui.ask("Description", draft.description)
        elif choice == 2:
            draft.seat = self.ui.ask("Seat", draft.seat)
        elif choice == 3:
            draft.category = self._pick_category()
        elif choice == 4:
            draft.priority = self._pick_priority()

    def _submit(self, draft: Draft) -> None:
        self.ui.show("Submitting is added in Module 3.")
