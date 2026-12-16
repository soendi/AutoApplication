"""Dialoge: Outlook-Anmeldung (Geraetecode) und fehlende Kontaktdaten."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QDateTime, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QBrush, QColor, QDesktopServices, QFont, QTextCursor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDateTimeEdit,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core import addresses
from ..core.appointments import NextSteps
from ..core.salary import (
    add_salary_line,
    remove_salary_line,
    salary_needs_amount,
)
from .theme import tone
from .workers import Task, wait_for_tasks


class SearchProgressDialog(QDialog):
    """Zeigt Schritt fuer Schritt, was die Stellensuche gerade tut.

    Die Suche laeuft im Hintergrund und braucht oft Minuten. Das Fenster
    nennt jeden Schritt im Klartext, damit niemand ein haengendes Programm
    vermutet, und bietet einen Knopf zum Abbrechen.
    """

    cancel_requested = Signal()

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Stellensuche läuft")
        self.setMinimumWidth(560)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self._running = True
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        headline = QLabel("Stellen werden gesucht …")
        font = QFont(headline.font())
        font.setBold(True)
        headline.setFont(font)
        layout.addWidget(headline)

        self.step = QLabel("Vorbereitung läuft.")
        self.step.setObjectName("Hint")
        self.step.setWordWrap(True)
        layout.addWidget(self.step)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        # Nur die letzten Schritte behalten; ein Lauf kann Hunderte melden.
        self.log.setMaximumBlockCount(500)
        self.log.setMinimumHeight(170)
        layout.addWidget(self.log)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.cancel_button = QPushButton("Abbrechen")
        self.cancel_button.clicked.connect(self._cancel)
        buttons.addWidget(self.cancel_button)
        layout.addLayout(buttons)

    def show_step(self, message: str) -> None:
        """Einen Schritt anzeigen und im Verlauf festhalten."""
        text = (message or "").strip()
        if not text or not self._running:
            return
        self.step.setText(text)
        self.log.appendPlainText(text)

    def finish(self, message: str = "") -> None:
        """Lauf ist durch: Knopf aus, Fenster schliessen."""
        if message:
            self.show_step(message)
        self._running = False
        self.cancel_button.setEnabled(False)
        self.close()

    def _cancel(self) -> None:
        self.cancel_button.setEnabled(False)
        self.cancel_button.setText("Wird abgebrochen …")
        self.step.setText(
            "Die Suche wird abgebrochen. Die laufende Anfrage an das Portal "
            "endet zuerst."
        )
        self.log.appendPlainText("Abbruch angefordert.")
        self.cancel_requested.emit()

    def closeEvent(self, event: Any) -> None:  # noqa: N802 - Qt-Namensschema
        # Nicht waehrend des Laufs schliessen: der Knopf ist der Weg.
        if self._running:
            event.ignore()
            return
        super().closeEvent(event)

    def reject(self) -> None:  # pragma: no cover - Esc waehrend des Laufs
        if self._running:
            return
        super().reject()


class PlaceChoiceDialog(QDialog):
    """Mehrere Ortsvorschlaege: je Feld eine Auswahl, OK uebernimmt sie."""

    def __init__(self, parent: Any, options: list[Any]) -> None:
        super().__init__(parent)
        self.setWindowTitle("Ort auswählen")
        self.resize(560, 280)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        heading = QLabel("Mehrere Orte gefunden")
        heading.setObjectName("CardTitle")
        layout.addWidget(heading)
        info = QLabel(
            "Wählen Sie für jedes Feld den passenden Wert. «OK» trägt die "
            "Auswahl in die Einstellungen ein."
        )
        info.setWordWrap(True)
        info.setObjectName("Hint")
        layout.addWidget(info)

        form = QFormLayout()
        self.place = QComboBox()
        self.code = QComboBox()
        self.value = QComboBox()
        for field, values in (
            (self.place, [str(getattr(item, "place", "")) for item in options]),
            (self.code, [str(getattr(item, "code", "")) for item in options]),
            (self.value, [str(getattr(item, "value", "")) for item in options]),
        ):
            # Derselbe Wert einmal: die Liste zeigt nur, was es wirklich gibt.
            for text in dict.fromkeys(value for value in values if value):
                field.addItem(text)
        self._options = list(options)
        # Wer den Ort wechselt, bekommt Kennung und Ortswert passend dazu;
        # jedes Feld bleibt danach einzeln aenderbar.
        self.place.currentIndexChanged.connect(self._sync_from_place)
        form.addRow("Ort", self.place)
        form.addRow("Ortskennung (placeCode)", self.code)
        form.addRow("Ortswert (placeValue)", self.value)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _sync_from_place(self) -> None:
        """Kennung und Ortswert zum gewaehlten Ort nachfuehren."""
        place = self.place.currentText()
        match = next(
            (item for item in self._options if item.place == place), None
        )
        if match is None:
            return
        if match.code:
            self.code.setCurrentText(match.code)
        if match.value:
            self.value.setCurrentText(match.value)

    def chosen(self) -> dict[str, str]:
        """Die gewaehlten Werte, je Feld einzeln."""
        return {
            "place": self.place.currentText(),
            "code": self.code.currentText(),
            "value": self.value.currentText(),
        }


class PostalCodeChoiceDialog(QDialog):
    """Mehrere PLZ zu Strasse und Ort: eine auswaehlen, OK uebernimmt sie."""

    def __init__(self, parent: Any, codes: list[str]) -> None:
        super().__init__(parent)
        self.setWindowTitle("PLZ auswählen")
        self.resize(360, 160)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        heading = QLabel("Mehrere Postleitzahlen gefunden")
        heading.setObjectName("CardTitle")
        layout.addWidget(heading)
        info = QLabel(
            "Strasse und Ort passen zu mehreren PLZ. Bitte die richtige "
            "auswählen; «OK» trägt sie in das Feld ein."
        )
        info.setWordWrap(True)
        info.setObjectName("Hint")
        layout.addWidget(info)

        self.codes = QComboBox()
        for code in dict.fromkeys(str(item) for item in codes if str(item).strip()):
            self.codes.addItem(code)
        layout.addWidget(self.codes)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def chosen(self) -> str:
        """Die gewaehlte Postleitzahl."""
        return self.codes.currentText().strip()


class AddressDialog(QDialog):
    """Gefundene Adressen zeigen und von Hand überschreiben."""

    def __init__(
        self,
        parent: Any,
        *,
        label: str = "",
        candidates: list[dict[str, Any]] | None = None,
        street: str = "",
        zip_code: str = "",
        city: str = "",
        contact_street: str = "",
        contact_zip: str = "",
        contact_city: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Adresse manuell pflegen")
        self.resize(620, 540)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        heading = QLabel("Adresse manuell pflegen")
        heading.setObjectName("CardTitle")
        layout.addWidget(heading)
        if label:
            job_label = QLabel(label)
            job_label.setWordWrap(True)
            layout.addWidget(job_label)
        info = QLabel(
            "Gefundene Adressen für diese Stelle. Eine Adresse anklicken "
            "übernimmt sie in die Felder; die Felder lassen sich auch von "
            "Hand überschreiben. Gespeichert gilt Ihre Adresse und wird "
            "nicht mehr aus dem Internet überschrieben."
        )
        info.setWordWrap(True)
        info.setObjectName("Hint")
        layout.addWidget(info)

        layout.addWidget(QLabel("Gefundene Adressen"))
        self.candidates = QListWidget()
        self.candidates.setMaximumHeight(130)
        for entry in candidates or []:
            if not isinstance(entry, dict):
                continue
            source = str(entry.get("label") or "Gefunden")
            text = self._format(
                entry.get("street"), entry.get("zip"), entry.get("city")
            )
            item = QListWidgetItem(f"{source}: {text}" if text else source)
            item.setData(Qt.ItemDataRole.UserRole, dict(entry))
            self.candidates.addItem(item)
        if self.candidates.count() == 0:
            empty = QListWidgetItem("Keine Adresse gefunden – bitte von Hand eingeben.")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.candidates.addItem(empty)
        self.candidates.itemClicked.connect(self._pick_candidate)
        layout.addWidget(self.candidates)

        work_box = QGroupBox("Adresse der Arbeitsstelle")
        work_form = QFormLayout(work_box)
        self.street = QLineEdit(str(street or ""))
        self.zip_code = QLineEdit(str(zip_code or ""))
        self.city = QLineEdit(str(city or ""))
        self.zip_code.setMaximumWidth(100)
        work_form.addRow("Strasse", self.street)
        work_form.addRow("PLZ", self.zip_code)
        work_form.addRow("Ort", self.city)
        layout.addWidget(work_box)

        same = (
            not (contact_street or contact_zip or contact_city)
            or addresses.same_address(
                (str(street or ""), str(zip_code or ""), str(city or "")),
                (
                    str(contact_street or ""),
                    str(contact_zip or ""),
                    str(contact_city or ""),
                ),
            )
        )
        self.contact_same = QCheckBox(
            "Kontaktadresse für das Anschreiben ist gleich"
        )
        self.contact_same.setChecked(same)
        layout.addWidget(self.contact_same)

        self.contact_box = QGroupBox("Kontaktadresse für das Anschreiben")
        contact_form = QFormLayout(self.contact_box)
        self.contact_street = QLineEdit(
            str(contact_street or street or "")
        )
        self.contact_zip = QLineEdit(str(contact_zip or zip_code or ""))
        self.contact_city = QLineEdit(str(contact_city or city or ""))
        self.contact_zip.setMaximumWidth(100)
        contact_form.addRow("Strasse", self.contact_street)
        contact_form.addRow("PLZ", self.contact_zip)
        contact_form.addRow("Ort", self.contact_city)
        layout.addWidget(self.contact_box)

        self.contact_same.toggled.connect(self._sync_contact)
        for field in (self.street, self.zip_code, self.city):
            field.textChanged.connect(self._mirror_contact)
        self._sync_contact()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        save = buttons.button(QDialogButtonBox.StandardButton.Save)
        if save is not None:
            save.setText("Speichern")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @staticmethod
    def _format(street: Any, zip_code: Any, city: Any) -> str:
        place = " ".join(
            part
            for part in (str(zip_code or "").strip(), str(city or "").strip())
            if part
        )
        return ", ".join(
            part for part in (str(street or "").strip(), place) if part
        )

    def _pick_candidate(self, item: QListWidgetItem) -> None:
        entry = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(entry, dict):
            return
        self.street.setText(str(entry.get("street") or ""))
        self.zip_code.setText(str(entry.get("zip") or ""))
        self.city.setText(str(entry.get("city") or ""))
        self._mirror_contact()

    def _mirror_contact(self, *_args: Any) -> None:
        if not self.contact_same.isChecked():
            return
        self.contact_street.setText(self.street.text())
        self.contact_zip.setText(self.zip_code.text())
        self.contact_city.setText(self.city.text())

    def _sync_contact(self, *_args: Any) -> None:
        same = self.contact_same.isChecked()
        self.contact_box.setEnabled(not same)
        for field in (self.contact_street, self.contact_zip, self.contact_city):
            field.setReadOnly(same)
        if same:
            self._mirror_contact()

    def _save(self) -> None:
        street = self.street.text().strip()
        zip_code = self.zip_code.text().strip()
        city = self.city.text().strip()
        if not (street or zip_code or city):
            QMessageBox.warning(
                self,
                "Adresse manuell pflegen",
                "Bitte Strasse, PLZ oder Ort angeben.",
            )
            return
        if zip_code and not re.fullmatch(r"\d{4}", zip_code):
            QMessageBox.warning(
                self,
                "Adresse manuell pflegen",
                "Die PLZ braucht vier Ziffern.",
            )
            return
        if not self.contact_same.isChecked():
            contact = (
                self.contact_street.text().strip(),
                self.contact_zip.text().strip(),
                self.contact_city.text().strip(),
            )
            if not any(contact):
                QMessageBox.warning(
                    self,
                    "Adresse manuell pflegen",
                    "Bitte die Kontaktadresse angeben oder «gleich» anklicken.",
                )
                return
            if contact[1] and not re.fullmatch(r"\d{4}", contact[1]):
                QMessageBox.warning(
                    self,
                    "Adresse manuell pflegen",
                    "Die PLZ der Kontaktadresse braucht vier Ziffern.",
                )
                return
        self.accept()

    def values(self) -> dict[str, str]:
        """Die eingegebenen Werte; die Kontaktadresse folgt bei Bedarf."""
        values = {
            "street": self.street.text().strip(),
            "zip_code": self.zip_code.text().strip(),
            "city": self.city.text().strip(),
        }
        if self.contact_same.isChecked():
            values.update(
                {
                    "contact_street": values["street"],
                    "contact_zip": values["zip_code"],
                    "contact_city": values["city"],
                }
            )
        else:
            values.update(
                {
                    "contact_street": self.contact_street.text().strip(),
                    "contact_zip": self.contact_zip.text().strip(),
                    "contact_city": self.contact_city.text().strip(),
                }
            )
        return values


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
        # Anmeldung und Abfrage laufen im Hintergrund: kurz warten, damit der
        # Thread nicht mitten im Lauf zerstoert wird.
        wait_for_tasks(self._tasks)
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


class BrokerCandidatesDialog(QDialog):
    """Neue Jobvermittler aus dem letzten Lauf zum Anhaken anbieten."""

    def __init__(self, parent: Any, candidates: list[str]) -> None:
        super().__init__(parent)
        self.setWindowTitle("Neue Jobvermittler")
        self.resize(520, 420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        heading = QLabel("Neue Jobvermittler im letzten Lauf")
        heading.setObjectName("CardTitle")
        layout.addWidget(heading)
        info = QLabel(
            "Diese Firmen sehen nach Vermittlung aus und stehen noch nicht in "
            "der Liste. Anhaken, was wirklich ein Jobvermittler ist – die "
            "übrigen bleiben unverändert."
        )
        info.setWordWrap(True)
        info.setObjectName("Hint")
        layout.addWidget(info)

        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        for name in candidates:
            item = QListWidgetItem(name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.list.addItem(item)
        layout.addWidget(self.list, 1)

        buttons = QDialogButtonBox()
        buttons.addButton(
            "Ausgewählte übernehmen", QDialogButtonBox.ButtonRole.AcceptRole
        )
        buttons.addButton("Später", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected(self) -> list[str]:
        """Die angehakten Firmennamen in der Reihenfolge der Liste."""
        chosen: list[str] = []
        for row in range(self.list.count()):
            item = self.list.item(row)
            if item is not None and item.checkState() == Qt.CheckState.Checked:
                chosen.append(item.text())
        return chosen


class NextStepsDialog(QDialog):
    """Termin, Ort und Unterlagen einer Einladung bestätigen.

    Die Angaben sind erkannt, aber nicht übernommen: erst mit «Speichern»
    entsteht der Termin, und erst mit dem Häkchen die Kalenderdatei.
    """

    REMINDER_DAYS = 2

    def __init__(
        self,
        parent: Any,
        application: dict[str, Any],
        steps: Any,
        existing: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
    ) -> None:
        super().__init__(parent)
        self.application = application
        self.steps = steps
        self.existing = list(existing)
        self.setWindowTitle(f"Nächste Schritte – {application.get('company') or 'Firma'}")
        self.resize(560, 460)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        title = QLabel(
            f"{application.get('title') or 'Stelle'} – "
            f"{application.get('company') or 'Firma'}"
        )
        title.setObjectName("CardTitle")
        title.setWordWrap(True)
        layout.addWidget(title)

        hint = QLabel(
            "Aus der Antwort erkannt. Bitte prüfen: Übernommen wird nur, was "
            "hier bestätigt ist. Ein Termin landet nie ungeprüft im Kalender."
        )
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        form = QFormLayout()
        self.when = QDateTimeEdit()
        self.when.setCalendarPopup(True)
        self.when.setDisplayFormat("dd.MM.yyyy HH:mm")
        start = str(getattr(steps, "start", "") or "")
        if not start and self.existing:
            start = str(self.existing[-1].get("start_at") or "")
        if start:
            moment = QDateTime.fromString(start, Qt.DateFormat.ISODate)
            self.when.setDateTime(
                moment if moment.isValid() else QDateTime.currentDateTime()
            )
        else:
            self.when.setDateTime(QDateTime.currentDateTime())
        self.save_event = QCheckBox("Termin in der Liste «Übersicht» speichern")
        self.save_event.setChecked(bool(start))
        self.location = QLineEdit(str(getattr(steps, "location", "") or ""))
        self.location.setPlaceholderText("z. B. Muster AG, Hauptstrasse 1, 9000 St. Gallen")
        self.contact = QLineEdit(str(getattr(steps, "contact", "") or ""))
        self.contact.setPlaceholderText("z. B. Frau Meier")
        documents = tuple(getattr(steps, "documents", ()) or ())
        self.documents = QLineEdit(", ".join(documents))
        self.documents.setPlaceholderText("z. B. Lebenslauf, Zeugnisse")
        self.deadline = QLineEdit(str(getattr(steps, "deadline", "") or ""))
        self.deadline.setPlaceholderText("z. B. 20.12.2026")
        self.calendar = QCheckBox(
            "Kalenderdatei mit Erinnerung zwei Tage vorher schreiben"
        )
        self.video_url = str(getattr(steps, "video_url", "") or "")
        if self.video_url:
            video = QLabel(f"Videolink: {self.video_url}")
            video.setObjectName("Hint")
            video.setWordWrap(True)
            form.addRow("", video)
        form.addRow("Termin", self.when)
        form.addRow("", self.save_event)
        form.addRow("Ort", self.location)
        form.addRow("Ansprechperson", self.contact)
        form.addRow("Mitbringen", self.documents)
        form.addRow("Frist", self.deadline)
        form.addRow("", self.calendar)
        layout.addLayout(form)

        evidence = tuple(getattr(steps, "evidence", ()) or ())
        if evidence:
            source = QLabel("Aus der Antwort: " + " / ".join(evidence))
            source.setObjectName("Hint")
            source.setWordWrap(True)
            layout.addWidget(source)
        layout.addStretch(1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Übernehmen")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> dict[str, Any]:
        documents = [
            part.strip()
            for part in self.documents.text().split(",")
            if part.strip()
        ]
        return {
            "save_event": self.save_event.isChecked(),
            "calendar": self.calendar.isChecked(),
            "start_at": self.when.dateTime().toString(Qt.DateFormat.ISODate),
            "location": self.location.text().strip(),
            "contact": self.contact.text().strip(),
            "documents": documents,
            "deadline": self.deadline.text().strip(),
            "video_url": self.video_url,
        }


class DraftPreviewDialog(QDialog):
    """Mail links, Anschreiben rechts - vor dem Entwurf.

    Die Mail ist kurz: Fundort, passende Anforderungen und die Beilagen.
    Rechts steht der ganze Brief nach der Briefvorlage: Anschrift, Anrede und
    Text. Beide Texte lassen sich ändern; der Knopf «Rechtschreibprüfung»
    prüft sie per KI, ohne am Inhalt zu rütteln.
    """

    proofreadRequested = Signal()
    rewriteRequested = Signal()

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
        letter: str = "",
        documents: list[dict[str, str]] | None = None,
        letter_pdf: bool = True,
        title: str = "",
        company: str = "",
        company_source: str = "",
        salary_basis: str = "",
        salary_statement: str = "",
        salary_sentence: str = "",
        salary_amount: str = "",
        heading: str = "Bewerbung prüfen",
        intro: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(heading)
        self.resize(1180, 760)
        self.setMinimumSize(900, 560)
        self._salutation = salutation
        self._original_body = body
        self._original_letter = letter
        # Text, wie er zur Rechtschreibprüfung ging (je Bereich).
        self._checked_text: dict[str, str] = {}
        # Markierung, die gerade umformuliert wird: Bereich, Text, Anfang,
        # Ende und der ganze Text beim Klick.
        self._rewrite: tuple[str, str, int, int, str] | None = None
        self._last_editor: QPlainTextEdit | None = None
        self._has_letter = bool(letter.strip())
        self._letter_pdf = letter_pdf
        self._tasks: list[Task] = []
        # Unterlagen aus dem Ordner nach Art; eigene Dateien kommen dazu.
        self._cv_files: list[str] = []
        self._reference_files: list[str] = []
        self._other_files: list[str] = []
        for item in documents or []:
            path = str((item or {}).get("path") or "").strip()
            if not path:
                continue
            kind = str((item or {}).get("kind") or "andere")
            if kind == "lebenslauf":
                self._cv_files.append(path)
            elif kind == "zeugnisse":
                self._reference_files.append(path)
            else:
                self._other_files.append(path)
        self._extras: list[str] = []
        self._excluded: set[str] = set()
        self._attachment_paths: list[str] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        caption = QLabel(heading)
        caption.setObjectName("CardTitle")
        layout.addWidget(caption)

        info = QLabel(
            intro
            or "Links die kurze Mail, rechts das Anschreiben nach der "
            "Briefvorlage. Beide Texte lassen sich noch ändern; erst mit "
            "„Entwurf erstellen“ entsteht die Mail im Mailkonto."
        )
        info.setWordWrap(True)
        info.setObjectName("Hint")
        layout.addWidget(info)

        if title or company:
            job = QLabel(" – ".join(part for part in (title, company) if part))
            job.setWordWrap(True)
            layout.addWidget(job)

        if company_source:
            # Sichtbar machen, welche Seite den Firmen-Auszug liefert: so
            # fallen falsche Treffer vor dem Entwurf auf.
            source = QLabel(f"Firmen-Website gelesen: {company_source}")
            source.setObjectName("Hint")
            source.setWordWrap(True)
            source.setTextInteractionFlags(Qt.TextSelectableByMouse)
            source.setToolTip("Aus dieser Seite stammt der Firmen-Auszug.")
            layout.addWidget(source)

        if not self._has_letter:
            # Nachfrage ohne Brief: Hinweise stehen über der einen Spalte.
            for message in warnings or []:
                warning = QLabel(f"⚠ {message}")
                warning.setObjectName("Danger")
                warning.setWordWrap(True)
                warning.setTextInteractionFlags(Qt.TextSelectableByMouse)
                layout.addWidget(warning)

        columns = QHBoxLayout()
        columns.setSpacing(16)

        mail = QVBoxLayout()
        mail.setSpacing(6)
        mail_title = QLabel("E-Mail")
        mail_title.setObjectName("CardTitle")
        mail.addWidget(mail_title)

        mail.addWidget(QLabel("Empfänger"))
        self.email = QLineEdit(email)
        self.email.setPlaceholderText("z. B. bewerbung@firma.ch")
        mail.addWidget(self.email)

        mail.addWidget(QLabel("Betreff"))
        self.betreff = QLineEdit(subject)
        mail.addWidget(self.betreff)

        if not self._has_letter:
            mail.addWidget(QLabel("Anrede"))
            self.anrede = QLineEdit(salutation)
            self.anrede.setPlaceholderText("z. B. Sehr geehrte Frau Meier")
            mail.addWidget(self.anrede)

        mail.addWidget(QLabel("Text"))
        self.text = QPlainTextEdit()
        self.text.setPlainText(body)
        self.text.setMinimumHeight(240)
        self.text.setToolTip(
            "Kurze Bewerbungsmail: Stelle, Verweis auf das Anschreiben und "
            "die beiliegenden Unterlagen."
        )
        mail.addWidget(self.text, 1)
        self.text.selectionChanged.connect(
            lambda editor=self.text: self._remember_editor(editor)
        )

        if self._has_letter:
            self._add_attachment_controls(mail)
        columns.addLayout(mail, 1)

        if self._has_letter:
            letter_column = QVBoxLayout()
            letter_column.setSpacing(6)
            letter_title = QLabel("Anschreiben")
            letter_title.setObjectName("CardTitle")
            letter_column.addWidget(letter_title)

            # Hinweise zur Vorlage (z. B. fehlender Adress-Platzhalter)
            # stehen beim Brief, damit nichts still fehlt.
            for message in warnings or []:
                warning = QLabel(f"⚠ {message}")
                warning.setObjectName("Danger")
                warning.setWordWrap(True)
                warning.setTextInteractionFlags(Qt.TextSelectableByMouse)
                letter_column.addWidget(warning)

            letter_column.addWidget(QLabel("Anschrift im Anschreiben"))
            self.anschrift = QPlainTextEdit()
            self.anschrift.setPlainText(address.strip())
            self.anschrift.setReadOnly(True)
            self.anschrift.setFixedHeight(72)
            self.anschrift.setPlaceholderText("Keine Anschrift erkannt")
            self.anschrift.setToolTip(
                "Empfängerblock im PDF: Firma, Strasse, PLZ und Ort. Die "
                "Anschrift stammt aus dem Portal oder von der Firmenwebsite."
            )
            letter_column.addWidget(self.anschrift)

            letter_column.addWidget(QLabel("Anrede"))
            self.anrede = QLineEdit(salutation)
            self.anrede.setPlaceholderText("z. B. Sehr geehrte Frau Meier")
            self.anrede.setToolTip(
                "Wird geändert, ersetzt die neue Anrede die erste Zeile von "
                "Mail und Anschreiben."
            )
            letter_column.addWidget(self.anrede)

            letter_column.addWidget(QLabel("Text"))
            self.letter = QPlainTextEdit()
            self.letter.setPlainText(letter)
            self.letter.setMinimumHeight(240)
            self.letter.setToolTip(
                "Der ganze Brief nach der Briefvorlage. Er geht als PDF mit "
                "der Mail mit."
            )
            letter_column.addWidget(self.letter, 1)
            self.letter.selectionChanged.connect(
                lambda editor=self.letter: self._remember_editor(editor)
            )
            columns.addLayout(letter_column, 1)

        layout.addLayout(columns, 1)

        # Ob eine Lohnvorstellung im Brief steht, hängt von der Anzeige ab:
        # Sie muss ausdrücklich danach fragen. Diese Zeile nennt den Grund.
        self._salary_statement_base = str(salary_statement or "")
        self.salary_statement = QLabel(self._salary_statement_base)
        self.salary_statement.setObjectName("Hint")
        self.salary_statement.setWordWrap(True)
        self.salary_statement.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.salary_statement.setVisible(bool(salary_statement))
        layout.addWidget(self.salary_statement)

        # Der Haken schaltet den Lohnsatz im Anschreiben ein und aus. Er ist
        # immer bedienbar; daneben steht der berechnete Lohnwert. Ohne Betrag
        # bleibt das Feld leer, und der Entwurf entsteht nicht.
        self._salary_sentence = str(salary_sentence or "").strip()
        self._salary_amount = str(salary_amount or "").strip()
        salary_row = QHBoxLayout()
        self.salary_check = QCheckBox("Lohnvorstellung im Anschreiben erwähnen")
        self.salary_check.setToolTip(
            "Den berechneten Lohnsatz ins Anschreiben einsetzen oder wieder "
            "entfernen. Ohne belegten Median bleibt der Lohnwert leer; dann "
            "lässt sich der Entwurf nicht erstellen."
        )
        in_letter = bool(self._salary_sentence) and self._salary_sentence in letter
        self.salary_check.setChecked(in_letter)
        self.salary_check.toggled.connect(self._toggle_salary_line)
        salary_row.addWidget(self.salary_check)
        self.salary_amount = QLineEdit(self._salary_amount)
        self.salary_amount.setReadOnly(True)
        self.salary_amount.setMaximumWidth(160)
        self.salary_amount.setToolTip(
            "Berechneter Jahreslohn inklusive 13. Monatslohn. Das Feld bleibt "
            "leer, wenn kein belegter Median vorliegt."
        )
        salary_row.addWidget(self.salary_amount)
        salary_row.addStretch(1)
        layout.addLayout(salary_row)
        # Änderungen von Hand im Brief ändern auch Haken und Zeile.
        if self._has_letter:
            self.letter.textChanged.connect(self._sync_salary_state)

        # Worauf die Lohnvorstellung im Brief beruht: so lässt sich die Zahl
        # prüfen, bevor der Entwurf entsteht.
        self.salary_hint = QLabel(f"Lohnvorstellung im Brief: {salary_basis}")
        self.salary_hint.setObjectName("Hint")
        self.salary_hint.setWordWrap(True)
        self.salary_hint.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.salary_hint.setToolTip(
            "Grundlage der Zahl im Anschreiben: Ausbildungsniveau oder "
            "Berufsgruppe, Median, Altersband und Rundung."
        )
        self.salary_hint.setVisible(bool(salary_basis))
        layout.addWidget(self.salary_hint)

        self.status = QLabel("")
        self.status.setObjectName("Hint")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        buttons = QHBoxLayout()
        self.proofread_button = QPushButton("Rechtschreibprüfung")
        self.proofread_button.setToolTip(
            "Prüft Mail und Anschreiben per KI auf Rechtschreibung, Grammatik "
            "und Zeichensetzung. Der Inhalt bleibt unverändert."
        )
        self.proofread_button.clicked.connect(self.proofreadRequested.emit)
        buttons.addWidget(self.proofread_button)
        self.rewrite_button = QPushButton("Umformulieren")
        self.rewrite_button.setToolTip(
            "Schreibt nur den markierten Text neu – an derselben Stelle und "
            "mit demselben Sinn. Ohne Markierung passiert nichts."
        )
        self.rewrite_button.clicked.connect(self.rewriteRequested.emit)
        buttons.addWidget(self.rewrite_button)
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
    def _toggle_salary_line(self, checked: bool) -> None:
        """Den Lohnsatz im Anschreiben einsetzen oder wieder entfernen."""
        text = self.letter.toPlainText() if self._has_letter else ""
        if not self._has_letter or not self._salary_sentence:
            # Ohne berechneten Satz bleibt der Brief, wie er ist. Der Haken
            # merkt den Wunsch, und «Entwurf erstellen» hält an.
            self._salary_statement_note(checked)
            return
        new_text = (
            add_salary_line(text, self._salary_sentence)
            if checked
            else remove_salary_line(text, self._salary_sentence)
        )
        # Der Editor meldet die Änderung; ``_sync_salary_state`` stellt Haken
        # und Zeile danach richtig.
        if new_text != text:
            self.letter.setPlainText(new_text)
        else:
            self._salary_statement_note(checked)

    def _salary_statement_note(self, checked: bool) -> None:
        """Die Zeile über den Karten sagt, was der Haken gerade bedeutet."""
        if not checked:
            self.salary_statement.setText("Die Lohnvorstellung steht nicht im Brief.")
        elif self._salary_amount:
            self.salary_statement.setText("Die Lohnvorstellung steht im Brief.")
        else:
            self.salary_statement.setText(
                "Der Lohnwert fehlt. Darum steht keine Lohnvorstellung im "
                "Brief. Entweder den Haken entfernen oder ein Profil mit "
                "belegtem Median einsetzen; sonst lässt sich die E-Mail "
                "nicht erstellen."
            )
        self.salary_statement.setVisible(True)

    def _sync_salary_state(self) -> None:
        """Haken und Zeile folgen dem Brieftext, auch nach Änderungen von Hand."""
        if not hasattr(self, "salary_check") or not self._has_letter:
            return
        text = self.letter.toPlainText()
        if not self._salary_sentence:
            # Ohne berechneten Satz folgt der Haken dem Wunsch, nicht dem Text.
            self._salary_statement_note(self.salary_check.isChecked())
            return
        in_letter = self._salary_sentence in text
        if self.salary_check.isChecked() != in_letter:
            # Kein Signal: Das Setzen soll den Text nicht noch einmal ändern.
            self.salary_check.blockSignals(True)
            self.salary_check.setChecked(in_letter)
            self.salary_check.blockSignals(False)
        if in_letter:
            self.salary_statement.setText("Die Lohnvorstellung steht im Brief.")
        else:
            self.salary_statement.setText(
                "Die Lohnvorstellung steht nicht im Brief."
            )
        self.salary_statement.setVisible(bool(self.salary_statement.text()))

    def letter_text(self) -> str:
        return self.letter.toPlainText() if self._has_letter else ""

    def set_status(self, message: str) -> None:
        self.status.setText(message)

    def track(self, task: Task) -> None:
        """Hält den Hintergrundauftrag am Leben, solange der Dialog offen ist."""
        self._tasks.append(task)

    # ------------------------------------------------------------------
    def _add_attachment_controls(self, layout: QVBoxLayout) -> None:
        """Anhänge: zwei Häkchen, die Liste und eigene Dateien."""
        boxes = QHBoxLayout()
        boxes.setSpacing(12)
        self.cv_box = QCheckBox("Lebenslauf anhängen")
        self.references_box = QCheckBox("Zeugnisse anhängen")
        for box, files, missing in (
            (self.cv_box, self._cv_files, "Lebenslauf"),
            (self.references_box, self._reference_files, "Zeugnis"),
        ):
            if files:
                box.setChecked(True)
            else:
                # Nichts im Ordner: kein Häkchen, das nichts anhängen kann.
                box.setEnabled(False)
                box.setToolTip(f"Im Unterlagenordner liegt kein {missing}.")
            box.toggled.connect(self._files_toggled)
        boxes.addWidget(self.cv_box)
        boxes.addWidget(self.references_box)
        boxes.addStretch(1)
        layout.addLayout(boxes)

        layout.addWidget(QLabel("Anhänge"))
        self.files = QListWidget()
        self.files.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self.files.setMinimumHeight(92)
        self.files.setToolTip(
            "Diese Dateien gehen mit der Mail mit. Markierte Einträge mit "
            "«Entfernen» aus der Liste nehmen."
        )
        layout.addWidget(self.files, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        self.add_file_button = QPushButton("Zusätzliche Datei anhängen")
        self.add_file_button.setToolTip(
            "Eine Datei von aussen anhängen – auch ausserhalb des "
            "Unterlagenordners."
        )
        self.add_file_button.clicked.connect(self._pick_files)
        self.remove_file_button = QPushButton("Entfernen")
        self.remove_file_button.setToolTip(
            "Markierte Anhänge aus der Liste nehmen – sie gehen dann nicht mit."
        )
        self.remove_file_button.clicked.connect(self._remove_files)
        buttons.addWidget(self.add_file_button)
        buttons.addWidget(self.remove_file_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        hint = QLabel(
            "Das Anschreiben geht als PDF mit."
            if self._letter_pdf
            else "Ohne PDF-Anschreiben – nur die Unterlagen unten."
        )
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self._rebuild_files()

    def _files_toggled(self, _checked: bool = False) -> None:
        """Häkchen geändert: die Gruppe wieder aufnehmen oder weglassen."""
        if self.cv_box.isChecked():
            self._excluded.difference_update(self._cv_files)
        if self.references_box.isChecked():
            self._excluded.difference_update(self._reference_files)
        self._rebuild_files()

    def _rebuild_files(self) -> None:
        """Liste und Auswahl aus Häkchen, übrigen Dateien und eigenen zeigen."""
        chosen: list[str] = []
        if self.cv_box.isChecked():
            chosen.extend(self._cv_files)
        if self.references_box.isChecked():
            chosen.extend(self._reference_files)
        chosen.extend(self._other_files)
        chosen.extend(self._extras)
        ordered: list[str] = []
        for path in chosen:
            if path in ordered or path in self._excluded:
                continue
            ordered.append(path)
        self._attachment_paths = ordered
        self.files.clear()
        for path in ordered:
            item = QListWidgetItem(Path(path).name)
            item.setData(Qt.ItemDataRole.UserRole, path)
            item.setToolTip(path)
            self.files.addItem(item)

    def _pick_files(self) -> None:
        """Dateien von aussen wählen und an die Liste hängen."""
        start = str(Path(self._attachment_paths[0]).parent) if self._attachment_paths else ""
        paths, _filter = QFileDialog.getOpenFileNames(
            self,
            "Datei anhängen",
            start,
            "Unterlagen (*.pdf *.doc *.docx *.jpg *.jpeg *.png)",
        )
        added = 0
        for raw in paths:
            path = str(Path(raw))
            if path in self._excluded:
                self._excluded.discard(path)
            elif path in self._cv_files or path in self._reference_files:
                continue
            elif path in self._other_files or path in self._extras:
                continue
            else:
                self._extras.append(path)
            added += 1
        self._rebuild_files()
        if added:
            self.set_status(
                "1 Anhang ergänzt." if added == 1 else f"{added} Anhänge ergänzt."
            )

    def _remove_files(self) -> None:
        """Markierte Anhänge aus der Liste nehmen."""
        items = self.files.selectedItems()
        if not items:
            self.set_status("Bitte zuerst einen Anhang in der Liste markieren.")
            return
        for item in items:
            path = str(item.data(Qt.ItemDataRole.UserRole) or "")
            if not path:
                continue
            if path in self._extras:
                self._extras.remove(path)
            else:
                self._excluded.add(path)
        # Häkchen zeigt, ob von der Gruppe noch etwas dabei ist.
        for box, files in (
            (self.cv_box, self._cv_files),
            (self.references_box, self._reference_files),
        ):
            if files and box.isEnabled():
                box.blockSignals(True)
                box.setChecked(any(path not in self._excluded for path in files))
                box.blockSignals(False)
        self._rebuild_files()

    def attachment_values(self) -> list[str]:
        """Die Anhänge, die mitgehen sollen (ohne das PDF-Anschreiben)."""
        return list(self._attachment_paths)

    # ------------------------------------------------------------------
    def _remember_editor(self, editor: QPlainTextEdit) -> None:
        """Zuletzt markierter Bereich – dort setzt «Umformulieren» ein."""
        self._last_editor = editor

    def _selection_editor(self) -> QPlainTextEdit | None:
        """Der Bereich mit der Markierung; der zuletzt markierte zählt."""
        candidates = [self.text]
        letter = getattr(self, "letter", None)
        if letter is not None:
            candidates.append(letter)
        if self._last_editor in candidates:
            if self._last_editor.textCursor().hasSelection():
                return self._last_editor
        for editor in candidates:
            if editor.textCursor().hasSelection():
                return editor
        return None

    def rewrite_selection(self) -> tuple[str, str] | None:
        """Bereich und markierter Text fürs Umformulieren.

        Ohne Markierung gibt es nichts zu ersetzen; der Hinweis sagt das.
        """
        empty = "Bitte zuerst den Text markieren, der neu formuliert werden soll."
        editor = self._selection_editor()
        if editor is None:
            self.set_status(empty)
            return None
        cursor = editor.textCursor()
        # selectedText() trennt Absätze mit U+2029; im Text steht ein Umbruch.
        text = cursor.selectedText().replace("\u2029", "\n")
        if not text.strip():
            self.set_status(empty)
            return None
        kind = "letter" if editor is getattr(self, "letter", None) else "mail"
        self._rewrite = (
            kind,
            text,
            cursor.selectionStart(),
            cursor.selectionEnd(),
            editor.toPlainText(),
        )
        return kind, text

    def apply_rewrite(self, text: str) -> None:
        """Neu formulierten Text genau an die markierte Stelle setzen.

        Verglichen wird mit dem Text beim Klick: Hat der Nutzer während des
        Umformulierens getippt, bleibt sein Text stehen - die neue Fassung
        würde sonst an der falschen Stelle landen.
        """
        if self._rewrite is None:
            return
        kind, _source, start, end, original = self._rewrite
        rewritten = (text or "").strip()
        if not rewritten:
            self.set_status("Umformulieren ohne Ergebnis.")
            return
        editor = self.letter if kind == "letter" else self.text
        if editor.toPlainText() != original:
            self.set_status(
                "Text wurde während des Umformulierens geändert – bitte die "
                "Stelle neu markieren."
            )
            return
        cursor = editor.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(rewritten)
        editor.setTextCursor(cursor)
        self._rewrite = None
        self.set_status("Markierter Text neu formuliert.")

    def proofread_texts(self) -> list[tuple[str, str]]:
        """Texte für die Rechtschreibprüfung als Paare (Bereich, Text)."""
        items = [("mail", self.text.toPlainText())]
        if self._has_letter:
            items.append(("letter", self.letter.toPlainText()))
        # Der Stand beim Klick zählt: eigene Änderungen davor werden
        # mitkorrigiert, Tippen während der Prüfung nicht überschrieben.
        self._checked_text = {kind: text for kind, text in items}
        return [(kind, text) for kind, text in items if text.strip()]

    def apply_correction(self, kind: str, text: str) -> None:
        """Korrigierten Text übernehmen.

        Verglichen wird mit dem Text, der zur Prüfung ging: Was der Nutzer
        vor dem Klick geändert hat, wird mitkorrigiert. Tippt er während der
        Prüfung weiter, bleibt sein Text stehen - die Korrektur passt dann
        nicht mehr zu ihm.
        """
        corrected = (text or "").strip()
        if not corrected:
            self.set_status("Rechtschreibprüfung ohne Ergebnis.")
            return
        if kind == "letter":
            field = self.letter
            original = self._original_letter
        else:
            field = self.text
            original = self._original_body
        checked = str(self._checked_text.get(kind, original)).strip()
        if field.toPlainText().strip() != checked:
            self.set_status(
                "Text wurde während der Prüfung geändert – bitte nochmals prüfen."
            )
            return
        self._checked_text[kind] = corrected
        if kind == "letter":
            self._original_letter = corrected
        else:
            self._original_body = corrected
        if corrected == checked:
            self.set_status("Keine Korrekturen nötig.")
            return
        field.setPlainText(corrected)
        self.set_status("Rechtschreibung geprüft.")

    def values(self) -> tuple[str, str, str, str, str, list[str]]:
        anrede = self.anrede.text().strip()
        text = self._replace_salutation(self.text.toPlainText(), anrede)
        letter = self._replace_salutation(self.letter_text(), anrede)
        return (
            self.email.text().strip(),
            anrede,
            self.betreff.text().strip(),
            text.strip(),
            letter.strip(),
            self.attachment_values(),
        )

    def _replace_salutation(self, text: str, anrede: str) -> str:
        """Geänderte Anrede ersetzt die erste Zeile des Textes."""
        if not anrede or anrede == self._salutation or not text.strip():
            return text
        lines = text.splitlines()
        for index, line in enumerate(lines):
            if line.strip():
                lines[index] = anrede
                break
        return "\n".join(lines)

    def accept(self) -> None:
        # Ohne Lohnwert kein Entwurf, solange der Haken gesetzt ist: Der Brief
        # würde eine Lohnvorstellung ankündigen, ohne einen Betrag zu nennen.
        if salary_needs_amount(
            self.salary_check.isChecked(), self._salary_amount
        ):
            QMessageBox.warning(
                self,
                "Lohnvorstellung",
                "Der Lohnwert fehlt. Ohne Betrag kann die Lohnvorstellung "
                "nicht im Brief stehen. Entweder den Haken «Lohnvorstellung "
                "im Anschreiben erwähnen» entfernen oder ein Profil mit "
                "belegtem Median einsetzen.",
            )
            return
        email, _anrede, subject, _text, _letter, _files = self.values()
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


class SalaryDialog(QDialog):
    """Gehalt: was Sie für diese Stelle fordern können.

    Oben stehen die Beträge als Karten, darunter die Rechnung je Betrag und
    zuletzt die Angaben, die den Betrag bestimmen: Geschlecht, Geburtsdatum,
    Aufrundung, Kanton und die Quelle jeder Tabelle. Der Inhalt lässt sich
    rollen, damit das Fenster auf kleine Bildschirme passt.
    """

    def __init__(
        self,
        parent: Any,
        heading: str,
        options: list[dict[str, Any]],
        details: list[tuple[str, str]],
        note: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Gehalt")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Der Inhalt steht in einem rollbaren Bereich: Auf einem kleinen
        # Bildschirm bleibt so jede Zeile erreichbar.
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        area.setWidget(body)
        outer.addWidget(area, 1)

        layout = QVBoxLayout(body)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        title = QLabel(heading)
        title.setObjectName("CardTitle")
        title.setWordWrap(True)
        layout.addWidget(title)

        intro = QLabel(
            "Was Sie für diese Stelle fordern können – Jahreslohn inklusive "
            "13. Monatslohn."
        )
        intro.setObjectName("Hint")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        cards = QHBoxLayout()
        cards.setSpacing(12)
        for option in options:
            cards.addWidget(self._amount_card(option), 1)
        layout.addLayout(cards)

        layout.addWidget(self._calculation(options))

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(6)
        for label, value in details:
            caption = QLabel(label)
            caption.setObjectName("Hint")
            text = QLabel(value)
            text.setWordWrap(True)
            form.addRow(caption, text)
        layout.addLayout(form)

        if note:
            hint = QLabel(note)
            hint.setObjectName("Hint")
            hint.setWordWrap(True)
            layout.addWidget(hint)
        layout.addStretch(1)

        # Der Knopf steht unter dem rollbaren Bereich und bleibt sichtbar.
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        footer = QHBoxLayout()
        footer.setContentsMargins(18, 10, 18, 12)
        footer.addStretch(1)
        footer.addWidget(buttons)
        outer.addLayout(footer)

        # Das Fenster wächst mit dem Inhalt, bleibt aber auf dem Bildschirm.
        wanted = body.sizeHint().height() + buttons.sizeHint().height() + 40
        screen = self.screen()
        if screen is not None:
            limit = screen.availableGeometry().height() - 80
            if limit > 0:
                wanted = min(wanted, limit)
        self.resize(900, max(420, wanted))

    def _amount_card(self, option: dict[str, Any]) -> QFrame:
        """Eine Karte: Bezeichnung, Betrag gross, darunter die Grundlage."""
        card = QFrame()
        card.setObjectName("Card")
        box = QVBoxLayout(card)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(4)
        label = QLabel(str(option.get("label") or ""))
        label.setObjectName("CardTitle")
        label.setWordWrap(True)
        box.addWidget(label)
        amount = QLabel(str(option.get("amount") or ""))
        amount.setObjectName("CardNumber")
        box.addWidget(amount)
        caption = QLabel(str(option.get("caption") or ""))
        caption.setObjectName("Hint")
        caption.setWordWrap(True)
        box.addWidget(caption)
        return card

    def _calculation(self, options: list[dict[str, Any]]) -> QTableWidget:
        """Die Rechnung je Betrag: eine Zeile pro Schritt, eine Spalte je Fall."""
        rows = list(options[0].get("rows") or []) if options else []
        table = QTableWidget(len(rows), len(options) + 1)
        table.setHorizontalHeaderLabels(
            ["Rechnung"] + [str(option.get("label") or "") for option in options]
        )
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        table.setWordWrap(True)
        for row, (label, _value) in enumerate(rows):
            table.setItem(row, 0, QTableWidgetItem(label))
            for column, option in enumerate(options, start=1):
                values = dict(option.get("rows") or [])
                table.setItem(row, column, QTableWidgetItem(str(values.get(label, ""))))
        header = table.horizontalHeader()
        # Die linke Spalte nennt nur den Schritt; die Beträge brauchen den Platz.
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        table.setColumnWidth(0, 230)
        for column in range(1, len(options) + 1):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        table.resizeRowsToContents()
        height = header.height() + 4
        height += sum(table.rowHeight(row) for row in range(table.rowCount()))
        table.setFixedHeight(height)
        return table


class AutoApplyDialog(QDialog):
    """AutoBewerbung: links die Bedingungen, rechts die passenden Stellen.

    Die linke Seite nennt jede Bedingung der Automatik mit ihrem Stand. Die
    rechte Seite zeigt nur die Stellen, die alle Bedingungen erfuellen; jede
    hat ein Haekchen. «Entwuerfe anlegen» legt fuer die angehakten Stellen
    Bewerbung und Mail-Entwurf an - wie die Automatik, aber erst nach dieser
    Bestaetigung.
    """

    def __init__(self, parent: Any, audit: dict[str, Any]) -> None:
        super().__init__(parent)
        self.setWindowTitle("AutoBewerbung")
        self.resize(1040, 620)
        self.audit = audit
        rules = list(audit.get("rules") or [])
        candidates = list(audit.get("candidates") or [])
        skipped = list(audit.get("skipped") or [])

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        heading = QLabel("AutoBewerbung")
        heading.setObjectName("CardTitle")
        layout.addWidget(heading)
        info = QLabel(
            "Links stehen die Bedingungen, die eine Stelle für die AutoBewerbung "
            "erfüllen muss. Rechts stehen alle gespeicherten Stellen, die diese "
            "Bedingungen erfüllen – auch ältere, nicht nur neu gefundene. "
            "Häkchen setzen und «Entwürfe anlegen» drücken – die Entwürfe "
            "landen im Mailkonto und sind vor dem Senden zu prüfen."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        panes = QHBoxLayout()
        panes.setSpacing(12)

        left = QGroupBox("Bedingungen")
        left_layout = QVBoxLayout(left)
        left_layout.setSpacing(6)
        self.rules = QListWidget()
        self.rules.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.rules.setWordWrap(True)
        for rule in rules:
            ok = rule.get("ok")
            mark = "✓" if ok is True else ("✗" if ok is False else "•")
            text = f"{mark} {rule.get('text') or ''}"
            value = str(rule.get("value") or "").strip()
            if value:
                text += f"\n     {value}"
            item = QListWidgetItem(text)
            colour = tone("good" if ok is True else ("bad" if ok is False else "hint"))
            item.setForeground(QBrush(QColor(colour)))
            self.rules.addItem(item)
        left_layout.addWidget(self.rules, 1)
        panes.addWidget(left, 1)

        right = QGroupBox("Stellen")
        right_layout = QVBoxLayout(right)
        right_layout.setSpacing(6)
        self.jobs = QListWidget()
        self.jobs.setWordWrap(True)
        for entry in candidates:
            item = QListWidgetItem(self._entry_text(entry))
            item.setData(Qt.ItemDataRole.UserRole, entry.get("id") or "")
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            details = str(entry.get("email") or "")
            hint = str(entry.get("readiness") or "")
            tip = "\n".join(
                part
                for part in (
                    details,
                    f"Bewerbungsreife: {hint}" if hint else "",
                )
                if part
            )
            if tip:
                item.setToolTip(tip)
            self.jobs.addItem(item)
        if not candidates:
            empty = QListWidgetItem(
                "Keine Stelle erfüllt alle Bedingungen. Die Gründe stehen im "
                "Protokoll; unten steht, wie viele Stellen geprüft wurden."
            )
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.jobs.addItem(empty)
        right_layout.addWidget(self.jobs, 1)
        panes.addWidget(right, 2)

        layout.addLayout(panes, 1)

        count = QLabel(
            f"{len(candidates)} Stelle(n) bereit · "
            f"{len(skipped)} Stelle(n) fallen weg"
        )
        count.setObjectName("Hint")
        if skipped:
            examples = "; ".join(
                f"{entry.get('company')}: {entry.get('reason')}"
                for entry in skipped[:5]
            )
            count.setToolTip("Beispiele:\n" + examples)
        layout.addWidget(count)

        buttons = QDialogButtonBox()
        self.create_button = buttons.addButton(
            "Entwürfe anlegen", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.create_button.setObjectName("Primary")
        cancel = buttons.addButton(
            "Abbrechen", QDialogButtonBox.ButtonRole.RejectRole
        )
        cancel.setAutoDefault(False)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        mail_ok = audit.get("mail_ok")
        if mail_ok is None:
            # Ohne Angabe aus der Prüfung gilt der Stand der Regeln.
            mail_ok = any(
                rule.get("text") == "E-Mail-Konto für Entwürfe bereit"
                and rule.get("ok") is True
                for rule in rules
            )
        if not candidates or not mail_ok:
            self.create_button.setEnabled(False)
        if not mail_ok:
            count.setText(
                count.text()
                + " · ohne E-Mail-Konto entstehen keine Entwürfe"
            )

    @staticmethod
    def _entry_text(entry: dict[str, Any]) -> str:
        """Eine Zeile: Titel, Firma, Ort und Trefferquote."""
        title = str(entry.get("title") or "Ohne Titel")
        company = str(entry.get("company") or "").strip()
        city = str(entry.get("city") or "").strip()
        fit = entry.get("fit")
        parts = [title]
        if company:
            parts.append(company)
        if city:
            parts.append(city)
        text = " – ".join(parts)
        if fit is not None:
            text += f" ({int(fit)} %)"
        return text

    def checked_jobs(self) -> list[str]:
        """Die angehakten Stellen."""
        found: list[str] = []
        for index in range(self.jobs.count()):
            item = self.jobs.item(index)
            if item.checkState() != Qt.CheckState.Checked:
                continue
            job_id = str(item.data(Qt.ItemDataRole.UserRole) or "")
            if job_id:
                found.append(job_id)
        return found
