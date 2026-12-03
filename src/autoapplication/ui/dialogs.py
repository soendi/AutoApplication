"""Dialoge: Outlook-Anmeldung (Geraetecode) und fehlende Kontaktdaten."""

from __future__ import annotations

import re
from typing import Any, Callable

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
)

from .workers import Task


class DeviceLoginDialog(QDialog):
    """Zeigt den Code an und fragt im Hintergrund nach der Freigabe."""

    def __init__(self, parent: Any, auth: Any) -> None:
        super().__init__(parent)
        self.auth = auth
        self.login: Any = None
        self._tasks: list[Task] = []
        self._polling = False

        self.setWindowTitle("Mit Outlook verbinden")
        self.resize(520, 300)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        heading = QLabel("Anmeldung bei Microsoft")
        heading.setObjectName("CardTitle")
        layout.addWidget(heading)

        self.info = QLabel(
            "AutoApplication öffnet gleich die Anmeldeseite von Microsoft. "
            "Dort den angezeigten Code eingeben und die Freigabe erteilen."
        )
        self.info.setWordWrap(True)
        self.info.setObjectName("Hint")
        layout.addWidget(self.info)

        self.code = QLabel("…")
        self.code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = QFont()
        font.setPointSizeF(20)
        font.setBold(True)
        self.code.setFont(font)
        self.code.setStyleSheet(
            "background:#252b36; border:1px solid #4f5a6b; border-radius:8px;"
            "padding:12px; letter-spacing:3px;"
        )
        layout.addWidget(self.code)

        self.status = QLabel("Anmeldung wird vorbereitet …")
        self.status.setObjectName("Hint")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        buttons = QHBoxLayout()
        self.open_button = QPushButton("Anmeldeseite öffnen")
        self.open_button.setObjectName("Primary")
        self.open_button.setEnabled(False)
        self.open_button.clicked.connect(self._open_page)
        self.cancel_button = QPushButton("Abbrechen")
        self.cancel_button.clicked.connect(self.reject)
        buttons.addStretch(1)
        buttons.addWidget(self.open_button)
        buttons.addWidget(self.cancel_button)
        layout.addLayout(buttons)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._start()

    # ------------------------------------------------------------------
    def _run(self, function: Callable[[], Any], done: Callable[[Any], None],
             failed: Callable[[str], None]) -> None:
        task = Task(function, self)
        self._tasks.append(task)
        task.done.connect(done)
        task.failed.connect(failed)
        task.finished.connect(lambda: self._tasks.remove(task) if task in self._tasks else None)
        task.start()

    def _start(self) -> None:
        self._run(self.auth.start_device_flow, self._ready, self._failed)

    def _ready(self, login: Any) -> None:
        self.login = login
        self.code.setText(login.user_code)
        self.status.setText(
            "Code eingeben, anmelden und die Freigabe erteilen. "
            "Dieses Fenster schliesst sich, sobald die Anmeldung abgeschlossen ist."
        )
        self.open_button.setEnabled(True)
        self._open_page()
        self._timer.start(max(5, int(login.interval or 5)) * 1000)

    def _open_page(self) -> None:
        if self.login is not None:
            QDesktopServices.openUrl(QUrl(self.login.verification_uri))

    def _poll(self) -> None:
        if self.login is None or self._polling:
            return
        self._polling = True
        self._run(
            lambda: self.auth.poll_device_flow(self.login),
            self._polled,
            self._failed,
        )

    def _polled(self, finished: Any) -> None:
        self._polling = False
        if finished:
            self._timer.stop()
            self.status.setText("Verbunden. Outlook ist bereit.")
            self.status.setObjectName("Ok")
            self.accept()

    def _failed(self, message: str) -> None:
        self._polling = False
        self._timer.stop()
        self.status.setText(message)
        self.status.setObjectName("Danger")

    def closeEvent(self, event: Any) -> None:  # noqa: N802 - Qt-Namensschema
        self._timer.stop()
        super().closeEvent(event)


class ContactDialog(QDialog):
    """Fragt E-Mail-Adresse und Ansprechperson ab, bevor der Entwurf entsteht."""

    def __init__(
        self,
        parent: Any,
        *,
        title: str = "",
        company: str = "",
        email: str = "",
        person: str = "",
        need_email: bool = True,
        need_person: bool = True,
    ) -> None:
        super().__init__(parent)
        self.need_email = need_email
        self.need_person = need_person

        self.setWindowTitle("Kontakt für die Bewerbung")
        self.resize(520, 0)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        heading = QLabel("Kontaktdaten ergänzen")
        heading.setObjectName("CardTitle")
        layout.addWidget(heading)

        info = QLabel(
            "In der Anzeige fehlt, an wen die Bewerbung geht. Bitte die Angaben "
            "ergänzen – sie werden bei der Stelle gespeichert und für die Anrede "
            "im Entwurf verwendet."
        )
        info.setWordWrap(True)
        info.setObjectName("Hint")
        layout.addWidget(info)

        if title or company:
            job = QLabel(" – ".join(part for part in (title, company) if part))
            job.setWordWrap(True)
            layout.addWidget(job)

        layout.addWidget(QLabel("E-Mail-Adresse"))
        self.email = QLineEdit(email)
        self.email.setPlaceholderText("z. B. bewerbung@firma.ch")
        layout.addWidget(self.email)

        layout.addWidget(QLabel("Ansprechperson"))
        self.person = QLineEdit(person)
        self.person.setPlaceholderText("z. B. Frau Meier")
        layout.addWidget(self.person)

        hint = QLabel(
            "Für eine persönliche Anrede «Herr …» oder «Frau …» angeben. Leer "
            "lassen nur, wenn die Anzeige keine Person nennt."
        )
        hint.setWordWrap(True)
        hint.setObjectName("Hint")
        layout.addWidget(hint)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Abbrechen")
        cancel.clicked.connect(self.reject)
        confirm = QPushButton("Entwurf erstellen")
        confirm.setObjectName("Primary")
        confirm.setDefault(True)
        confirm.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(confirm)
        layout.addLayout(buttons)

    def values(self) -> tuple[str, str]:
        return self.email.text().strip(), self.person.text().strip()

    def accept(self) -> None:
        email, person = self.values()
        if not email or "@" not in email or "." not in email.rsplit("@", 1)[-1]:
            QMessageBox.warning(
                self,
                "E-Mail-Adresse",
                "Bitte eine vollständige E-Mail-Adresse angeben, "
                "z. B. bewerbung@firma.ch.",
            )
            self.email.setFocus()
            return
        if not person:
            answer = QMessageBox.question(
                self,
                "Anrede",
                "Ohne Ansprechperson fortfahren? Die Anrede lautet dann "
                "«Sehr geehrte Damen und Herren».",
            )
            if answer != QMessageBox.StandardButton.Yes:
                self.person.setFocus()
                return
        elif not re.match(r"(?i)^(herr|herrn|frau)\s+\S+", person):
            QMessageBox.warning(
                self,
                "Ansprechperson",
                "Bitte mit «Herr …» oder «Frau …» angeben, z. B. «Frau Meier».",
            )
            self.person.setFocus()
            return
        super().accept()


class ContactChoiceDialog(QDialog):
    """Mehrere Funde fuer Name oder E-Mail: eines auswaehlen lassen."""

    def __init__(
        self,
        parent: Any,
        *,
        choice: Any,
        label: str = "",
        stored_email: str = "",
        stored_name: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Kontaktdaten wählen")
        self.resize(640, 0)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        heading = QLabel("Kontaktdaten wählen")
        heading.setObjectName("CardTitle")
        layout.addWidget(heading)

        info = QLabel(
            "Auf der Anzeige und der Stellenseite stehen mehrere Angaben. "
            "Bitte auswählen, welche in die Bewerbung gehört."
        )
        info.setWordWrap(True)
        info.setObjectName("Hint")
        layout.addWidget(info)

        if label:
            job = QLabel(label)
            job.setWordWrap(True)
            layout.addWidget(job)

        self._emails = self._add_group(
            layout, "E-Mail-Adresse", list(choice.emails), stored_email
        )
        self._names = self._add_group(
            layout, "Ansprechperson", list(choice.names), stored_name
        )

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Abbrechen")
        cancel.setToolTip("Die gespeicherten Angaben bleiben stehen.")
        cancel.clicked.connect(self.reject)
        confirm = QPushButton("Übernehmen")
        confirm.setObjectName("Primary")
        confirm.setDefault(True)
        confirm.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(confirm)
        layout.addLayout(buttons)

    @staticmethod
    def _add_group(
        layout: QVBoxLayout,
        title: str,
        candidates: list[Any],
        stored: str,
    ) -> list[tuple[QRadioButton, str]]:
        """Eine Gruppe Auswahlknoepfe - der erste Fund ist vorgewaehlt."""
        box = QGroupBox(title)
        inner = QVBoxLayout(box)
        inner.setSpacing(6)
        options: list[tuple[QRadioButton, str]] = []
        for candidate in candidates:
            button = QRadioButton(f"{candidate.value}   ({candidate.source})")
            inner.addWidget(button)
            options.append((button, candidate.value))
        known = {candidate.value.casefold() for candidate in candidates}
        if stored and stored.casefold() not in known:
            button = QRadioButton(f"{stored}   (gespeichert)")
            inner.addWidget(button)
            options.append((button, stored))
        if not options:
            button = QRadioButton("keine Angabe")
            inner.addWidget(button)
            options.append((button, ""))
        options[0][0].setChecked(True)
        layout.addWidget(box)
        return options

    @staticmethod
    def _selected(options: list[tuple[QRadioButton, str]]) -> str:
        for button, value in options:
            if button.isChecked():
                return value
        return options[0][1] if options else ""

    def values(self) -> tuple[str, str]:
        """Gewaehlte E-Mail-Adresse und Ansprechperson."""
        return self._selected(self._emails), self._selected(self._names)


class DraftPreviewDialog(QDialog):
    """Zeigt Anschrift, Empfänger, Anrede, Betreff und Text vor dem Entwurf."""

    def __init__(
        self,
        parent: Any,
        *,
        email: str = "",
        address: str = "",
        warnings: list[str] | None = None,
        salutation: str = "",
        subject: str = "",
        body: str = "",
        title: str = "",
        company: str = "",
        heading: str = "Bewerbung prüfen",
        intro: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(heading)
        self.resize(760, 680)
        self._salutation = salutation
        self._original_body = body
        self._tasks: list[Task] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        caption = QLabel(heading)
        caption.setObjectName("CardTitle")
        layout.addWidget(caption)

        info = QLabel(
            intro
            or "Anschrift, Empfänger, Anrede, Betreff und Text lassen sich hier "
            "noch ändern. Erst mit „Entwurf erstellen“ entsteht die Mail im "
            "Mailkonto."
        )
        info.setWordWrap(True)
        info.setObjectName("Hint")
        layout.addWidget(info)

        if title or company:
            job = QLabel(" – ".join(part for part in (title, company) if part))
            job.setWordWrap(True)
            layout.addWidget(job)

        if address.strip():
            # Nur zeigen, wenn es auch ein PDF-Anschreiben gibt: der
            # Empfängerblock steht so da, wie er gedruckt wird.
            layout.addWidget(QLabel("Anschrift im Anschreiben"))
            self.anschrift = QPlainTextEdit()
            self.anschrift.setPlainText(address.strip())
            self.anschrift.setReadOnly(True)
            self.anschrift.setFixedHeight(76)
            self.anschrift.setToolTip(
                "Empfängerblock im PDF: Firma, Strasse, PLZ und Ort. Die "
                "Anschrift stammt aus dem Portal oder von der Firmenwebsite."
            )
            layout.addWidget(self.anschrift)

        # Hinweise zum Anschreiben (z. B. Vorlage ohne Adress-Platzhalter)
        # stehen direkt beim Empfängerblock, damit nichts still fehlt.
        for message in warnings or []:
            warning = QLabel(f"⚠ {message}")
            warning.setObjectName("Danger")
            warning.setWordWrap(True)
            warning.setTextInteractionFlags(Qt.TextSelectableByMouse)
            layout.addWidget(warning)

        layout.addWidget(QLabel("Empfänger"))
        self.email = QLineEdit(email)
        self.email.setPlaceholderText("z. B. bewerbung@firma.ch")
        layout.addWidget(self.email)

        layout.addWidget(QLabel("Anrede"))
        self.anrede = QLineEdit(salutation)
        self.anrede.setPlaceholderText("z. B. Sehr geehrte Frau Meier")
        self.anrede.setToolTip(
            "Wird geändert, ersetzt die neue Anrede die erste Zeile des Textes."
        )
        layout.addWidget(self.anrede)

        layout.addWidget(QLabel("Betreff"))
        self.betreff = QLineEdit(subject)
        layout.addWidget(self.betreff)

        layout.addWidget(QLabel("Text"))
        self.text = QPlainTextEdit()
        self.text.setPlainText(body)
        self.text.setMinimumHeight(280)
        layout.addWidget(self.text, 1)

        self.status = QLabel("")
        self.status.setObjectName("Hint")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Abbrechen")
        cancel.clicked.connect(self.reject)
        confirm = QPushButton("Entwurf erstellen")
        confirm.setObjectName("Primary")
        confirm.setDefault(True)
        confirm.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(confirm)
        layout.addLayout(buttons)

    # ------------------------------------------------------------------
    def body(self) -> str:
        return self.text.toPlainText()

    def set_status(self, message: str) -> None:
        self.status.setText(message)

    def track(self, task: Task) -> None:
        """Hält den Hintergrundauftrag am Leben, solange der Dialog offen ist."""
        self._tasks.append(task)

    def apply_correction(self, text: str) -> None:
        """Korrigierten Text übernehmen - ausser der Text wurde schon geändert."""
        corrected = (text or "").strip()
        if not corrected:
            self.set_status("Rechtschreibprüfung ohne Ergebnis.")
            return
        current = self.text.toPlainText()
        if current.strip() != self._original_body.strip():
            self.set_status(
                "Rechtschreibung geprüft – dein bereits bearbeiteter Text "
                "bleibt stehen."
            )
            return
        self.text.setPlainText(corrected)
        self._original_body = corrected
        self.set_status("Rechtschreibung geprüft.")

    def values(self) -> tuple[str, str, str, str]:
        anrede = self.anrede.text().strip()
        text = self.text.toPlainText()
        if anrede and anrede != self._salutation:
            lines = text.splitlines()
            for index, line in enumerate(lines):
                if line.strip():
                    lines[index] = anrede
                    break
            text = "\n".join(lines)
        return (
            self.email.text().strip(),
            anrede,
            self.betreff.text().strip(),
            text.strip(),
        )

    def accept(self) -> None:
        email, _anrede, subject, _text = self.values()
        if not email or "@" not in email or "." not in email.rsplit("@", 1)[-1]:
            QMessageBox.warning(
                self,
                "Empfänger",
                "Bitte eine vollständige E-Mail-Adresse angeben, "
                "z. B. bewerbung@firma.ch.",
            )
            self.email.setFocus()
            return
        if not subject:
            QMessageBox.warning(
                self, "Betreff", "Bitte einen Betreff angeben."
            )
            self.betreff.setFocus()
            return
        super().accept()
