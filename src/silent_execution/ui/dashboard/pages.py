"""Pages du SOC Dashboard. Chacune relit le moteur et le journal dans ``refresh``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QProgressBar,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...core import forensics
from ...core.journal import first_broken_link
from ...core.model import Action, AuditEvent, Category, FileState, Outcome
from ...core.scenarios import CATALOG, F01, MAX_ENTRIES, MAX_FILES, build_custom
from ...infrastructure.exporter import local_time
from .components import (
    STATE_TONES,
    TONES,
    BarChart,
    Card,
    Kpi,
    Table,
    UnavailableChart,
    push,
    row,
    set_props,
    text,
)

if TYPE_CHECKING:
    from .window import DashboardWindow


def outcome_cell(event: AuditEvent) -> tuple[str, str]:
    mark, tone = TONES[event.outcome]
    return f"{mark} {event.outcome.value}".strip(), tone


def state_cell(state: str) -> tuple[str, str]:
    mark, tone = STATE_TONES[FileState(state)]
    return f"{mark} {state}", tone


def clock(event: AuditEvent, millis: bool = True) -> str:
    moment = local_time(event.timestamp)
    return moment.strftime("%H:%M:%S") + (f".{moment.microsecond // 1000:03d}" if millis else "")


def change_text(event: AuditEvent) -> str:
    return f"{event.before} → {event.after}" if event.before else ""


class Page(QScrollArea):
    title = ""
    subtitle = ""

    def __init__(self, hub: DashboardWindow) -> None:
        super().__init__()
        self.hub = hub
        self.engine = hub.engine
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("canvas")
        self.setWidget(body)
        self.column = QVBoxLayout(body)
        self.column.setContentsMargins(24, 20, 24, 24)
        self.column.setSpacing(14)
        self.column.addWidget(text(self.title, "title"))
        self.lead = text(self.subtitle, "muted", wrap=True)
        self.column.addWidget(self.lead)
        self.build()

    def build(self) -> None:
        raise NotImplementedError

    def refresh(self) -> None:
        raise NotImplementedError


class OverviewPage(Page):
    title = "Vue d'ensemble"
    subtitle = "État du registre en mémoire et activité de la session en cours."

    def build(self) -> None:
        self.situation = Card()
        self.situation_title = text(role="heading")
        self.situation_text = text(role="muted", wrap=True)
        self.situation.column.addWidget(self.situation_title)
        self.situation.column.addWidget(self.situation_text)
        self.column.addWidget(self.situation)
        kpis = QGridLayout()
        kpis.setSpacing(12)
        names = ("Fichiers fictifs", "Disponibles", "Indisponibles", "Changements d'état")
        self.kpis = [Kpi(name) for name in names]
        for i, kpi in enumerate(self.kpis):
            kpis.addWidget(kpi, 0, i)
        self.column.addLayout(kpis)
        charts = QHBoxLayout()
        charts.setSpacing(12)
        left = Card("Fichiers distincts indisponibles")
        self.line = UnavailableChart()
        left.column.addWidget(self.line, 1)
        right = Card("Tentatives et effets réels")
        self.bars = BarChart(5)
        right.column.addWidget(self.bars, 1)
        charts.addWidget(left, 3)
        charts.addWidget(right, 2)
        self.column.addLayout(charts)
        recent = Card("Derniers événements")
        self.table = Table(("N°", "Heure", "Action", "Identifiant", "Résultat", "Détail"))
        recent.column.addWidget(self.table)
        self.column.addWidget(recent)
        self.column.addStretch(1)

    def refresh(self) -> None:
        status, events = self.engine.status, self.engine.session_events
        m = forensics.compute_metrics(events)
        if status.running:
            head, tone = "Incident simulé en cours", "warning"
            body = f"{status.pending_steps} étape(s) restante(s)."
        elif status.unavailable:
            head, tone = "Incident : fichiers fictifs indisponibles", "critical"
            body = "Ouvrez la page Restauration pour rendre les fichiers disponibles."
        elif m.effective_restores:
            head, tone = "Incident résolu", "good"
            body = "Tous les fichiers fictifs sont revenus à leur état initial."
        else:
            head, tone = "Aucun incident", "good"
            body = "Lancez un scénario ici ou depuis le bouton Simulation de la calculatrice."
        self.situation_title.setText(head)
        set_props(self.situation_title, tone=tone)
        self.situation_text.setText(f"{status.session}, {status.scenario}. {body}")
        self.kpis[0].show_value(status.total, "dans le registre")
        self.kpis[1].show_value(status.available, f"sur {status.total}")
        self.kpis[2].show_value(
            status.unavailable,
            f"maximum atteint : {m.peak_unavailable}",
            "critical" if status.unavailable else "",
        )
        self.kpis[3].show_value(
            m.transitions, f"sur {m.distinct_files_changed} fichier(s) distinct(s)"
        )
        states = forensics.state_events(events)
        self.line.set_data(
            forensics.unavailable_series(events),
            ["État initial"]
            + [f"N° {e.seq} {e.action.value} {e.target}, {e.outcome.value}" for e in states],
            status.total,
        )
        self.bars.set_data(
            [
                ("Tentatives", m.block_attempts, "Toutes les demandes de blocage"),
                ("Blocages effectifs", m.effective_blocks, "disponible → bloqué"),
                ("Sans effet", m.ineffective_blocks, "Fichier déjà bloqué"),
                ("Restaurations", m.effective_restores, "bloqué → disponible"),
                ("Fichiers distincts", m.distinct_files_changed, "Ayant changé d'état"),
            ]
        )
        self.table.fill(
            [
                (e.seq, clock(e), e.action.value, e.target, outcome_cell(e), e.detail)
                for e in reversed(events[-6:])
            ]
        )
        self.table.fit_height()


class ScenarioPage(Page):
    title = "Scénarios"
    subtitle = (
        "Chargez un scénario, puis lancez-le ici ou depuis la calculatrice. "
        "Charger un scénario ouvre une nouvelle session et conserve l'historique."
    )

    def build(self) -> None:
        self.cards = {}
        grid = QGridLayout()
        grid.setSpacing(12)
        for i, scenario in enumerate(CATALOG):
            card = Card(f"{scenario.key} : {scenario.title}", scenario.summary)
            attempts = sum(s.kind == "blocage" for s in scenario.steps)
            card.column.addWidget(
                text(f"{len(scenario.files)} fichier(s), {attempts} tentative(s)", "muted")
            )
            card.column.addStretch(1)
            card.column.addLayout(row(push("Charger", lambda s=scenario: self.hub.load(s))))
            grid.addWidget(card, i // 2, i % 2)
            self.cards[scenario.key] = card
        self.column.addLayout(grid)

        custom = Card(
            "Cas inédit",
            "Composez un scénario jamais vu, par exemple avec une catégorie absente du profil.",
        )
        line = QHBoxLayout()
        line.setSpacing(16)
        self.count = self._spin(1, MAX_FILES, 3)
        self.repeats = self._spin(0, MAX_FILES, 1)
        for name, spin in (
            ("Fichiers fictifs", self.count),
            ("Tentatives répétées", self.repeats),
        ):
            line.addLayout(self._field(text(name, "muted"), spin))
        self.categories = {}
        for category, default in zip(Category, (3, 0, 8), strict=True):
            present = QCheckBox(category.value.capitalize())
            present.setToolTip("Décochez pour rendre la catégorie absente du profil")
            present.setChecked(category is not Category.COOKIES)
            spin = self._spin(0, MAX_ENTRIES, default)
            spin.setEnabled(present.isChecked())
            present.toggled.connect(spin.setEnabled)
            line.addLayout(self._field(present, spin))
            self.categories[category] = (present, spin)
        line.addStretch(1)
        custom.column.addLayout(line)
        custom.column.addLayout(row(push("Charger ce cas inédit", self._load_custom)))
        self.cards["PERSO"] = custom
        self.column.addWidget(custom)

        control = Card("Déroulement")
        self.state = text(wrap=True)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.play = push("Lancer l'incident", self.hub.play, "primary")
        self.step = push("Étape suivante", self.hub.step)
        self.speed = QSlider(Qt.Orientation.Horizontal)
        self.speed.setRange(1, 10)
        self.speed.setValue(4)
        self.speed.setFixedWidth(150)
        self.speed.setAccessibleName("Vitesse de lecture")
        self.speed.valueChanged.connect(self.hub.set_speed)
        control.column.addWidget(self.state)
        control.column.addWidget(self.progress)
        control.column.addLayout(row(self.play, self.step, text("Vitesse", "muted"), self.speed))
        self.column.addWidget(control)

        results = QHBoxLayout()
        results.setSpacing(12)
        reading = Card("Lecture simulée du profil")
        self.owner = text(role="muted")
        self.readings = Table(("Catégorie", "Statut", "Entrées traitées", "Preuve"))
        reading.column.addWidget(self.owner)
        reading.column.addWidget(self.readings)
        counters = Card("Compteurs avant et après l'incident")
        self.counters = Table(("Mesure", "Avant", "Après incident", "Maintenant"))
        counters.column.addWidget(self.counters)
        counters.column.addStretch(1)
        results.addWidget(reading)
        results.addWidget(counters)
        self.column.addLayout(results)
        self.column.addStretch(1)

    @staticmethod
    def _spin(low: int, high: int, value: int) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(low, high)
        spin.setValue(value)
        return spin

    @staticmethod
    def _field(head: QWidget, spin: QSpinBox) -> QVBoxLayout:
        box = QVBoxLayout()
        box.setSpacing(4)
        box.addWidget(head)
        box.addWidget(spin)
        return box

    def _load_custom(self) -> None:
        self.hub.load(
            build_custom(
                file_count=self.count.value(),
                repeats=self.repeats.value(),
                entries={
                    c: spin.value() if present.isChecked() else None
                    for c, (present, spin) in self.categories.items()
                },
            )
        )

    def refresh(self) -> None:
        status, events = self.engine.status, self.engine.session_events
        for key, card in self.cards.items():
            set_props(card, selected=str(key == self.engine.scenario.key).lower())
        total = len(self.engine.scenario.steps)
        done = total - status.pending_steps
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        phase = "en cours" if status.running else "prêt" if not done else "terminé"
        self.state.setText(
            f"{status.session}, {status.scenario} : {phase}, étape {done} sur {total}."
        )
        auto = self.hub.playing
        self.play.setEnabled(not auto)
        self.play.setText(
            "Reprendre"
            if status.running
            else "Relancer l'incident"
            if done
            else "Lancer l'incident"
        )
        self.step.setEnabled(not auto)
        self.owner.setText(f"Profil fictif : {self.engine.profile.owner}")
        tones = {"lue": "good", "absente": "warning"}
        self.readings.fill(
            [
                (
                    r.category.value,
                    (r.status, tones.get(r.status, "")),
                    r.entries,
                    f"événement n° {r.event}" if r.event else "",
                )
                for r in forensics.category_readings(events)
            ]
        )
        self.readings.fit_height()
        ends = [e for e in events if e.action is Action.SCENARIO_END]
        after = ends[-1].unavailable_after if ends else None
        self.counters.fill(
            [
                (
                    "Disponibles",
                    status.total,
                    "" if after is None else status.total - after,
                    status.available,
                ),
                ("Indisponibles", 0, "" if after is None else after, status.unavailable),
            ]
        )
        self.counters.fit_height()


class RestorePage(Page):
    title = "Restauration"
    subtitle = (
        "Seul le dashboard détient l'autorisation de restaurer. "
        "La calculatrice ne peut que déclencher un incident."
    )

    def build(self) -> None:
        bar = Card()
        self.summary = text(role="heading")
        self.all = push("Tout restaurer", self.hub.restore_all, "primary")
        line = QHBoxLayout()
        line.addWidget(self.summary, 1)
        line.addWidget(self.all)
        bar.column.addLayout(line)
        self.column.addWidget(bar)
        files = Card("Registre des fichiers fictifs")
        self.table = Table(
            ("Identifiant", "Nom", "Type", "Taille", "État", "Tentatives", "Action"), stretch=1
        )
        self.table.set_width(6, 110)
        files.column.addWidget(self.table)
        self.column.addWidget(files)
        proof = Card(
            "Preuve du retour à l'état initial",
            "Recalculée à partir du journal seul. Chaque ligne cite les événements concernés.",
        )
        self.proofs = Table(
            ("Fichier", "État initial", "État actuel", "Blocage", "Restauration", "Conclusion")
        )
        proof.column.addWidget(self.proofs)
        self.column.addWidget(proof)
        self.column.addStretch(1)

    def refresh(self) -> None:
        registry, events = self.engine.registry, self.engine.session_events
        blocked = registry.unavailable
        self.summary.setText(
            f"{blocked} fichier(s) indisponible(s) sur {len(registry)}"
            if blocked
            else f"Les {len(registry)} fichier(s) fictif(s) sont disponibles"
        )
        self.all.setEnabled(bool(blocked) and not self.engine.status.running)
        proofs = forensics.prove_files(events)
        attempts = {p.file_id: p.attempts for p in proofs}
        self.table.fill(
            [
                (
                    f.file_id,
                    f.name,
                    f.kind,
                    f"{f.size_kb} ko",
                    state_cell(registry.state(f.file_id)),
                    attempts.get(f.file_id, 0),
                    "",
                )
                for f in registry.files
            ]
        )
        for i, f in enumerate(registry.files):
            action = push("Restaurer", lambda k=f.file_id: self.hub.restore(k))
            action.setAccessibleName(f"Restaurer {f.file_id}")
            action.setStyleSheet("padding: 3px 10px;")
            action.setEnabled(registry.state(f.file_id) is FileState.BLOCKED)
            self.table.setCellWidget(i, 6, action)
        self.table.fit_height()
        self.proofs.fill([self._proof(p) for p in proofs])
        self.proofs.fit_height()

    @staticmethod
    def _proof(p: forensics.FileProof) -> tuple:
        blocks = ", ".join(f"n° {n}" for n in p.block_events) or "aucun"
        restore = f"n° {p.restore_event}" if p.restore_event else "aucune"
        verdict = (
            ("✓ état initial retrouvé", "good") if p.restored else ("✕ encore bloqué", "critical")
        )
        return p.file_id, p.initial, state_cell(p.final), blocks, restore, verdict


class ForensicsPage(Page):
    title = "Digital Forensics"
    subtitle = "Journal chronologique en ajout seul. Chaque ligne est chaînée par SHA-256."

    def build(self) -> None:
        filters = QHBoxLayout()
        filters.setSpacing(8)
        self.session = QComboBox()
        self.action = QComboBox()
        self.action.addItem("Toutes les actions", None)
        for action in Action:
            self.action.addItem(action.value, action)
        self.outcome = QComboBox()
        self.outcome.addItem("Tous les résultats", None)
        for outcome in Outcome:
            self.outcome.addItem(outcome.value, outcome)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Rechercher un identifiant ou un détail")
        self.search.setClearButtonEnabled(True)
        for combo in (self.session, self.action, self.outcome):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
            combo.currentIndexChanged.connect(self._show)
            filters.addWidget(combo)
        self.search.textChanged.connect(self._show)
        filters.addWidget(self.search, 1)
        self.column.addLayout(filters)
        self.integrity = text(wrap=True)
        exports = QHBoxLayout()
        exports.addWidget(self.integrity, 1)
        exports.addWidget(push("Exporter en CSV", lambda: self.hub.export("csv")))
        exports.addWidget(push("Exporter en JSON", lambda: self.hub.export("json")))
        self.column.addLayout(exports)
        self.table = Table(
            (
                "N°",
                "Heure",
                "Session",
                "Source",
                "Action",
                "Identifiant",
                "Résultat",
                "État",
                "Indisp.",
                "Détail",
            )
        )
        self.table.scroll_sideways()
        self.table.setMinimumHeight(330)
        self.table.itemSelectionChanged.connect(self._detail)
        self.column.addWidget(self.table, 1)
        detail = Card("Événement sélectionné")
        self.detail = text("Sélectionnez une ligne pour afficher ses empreintes.", "muted", True)
        self.detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        detail.column.addWidget(self.detail)
        self.column.addWidget(detail)
        self._shown: list[AuditEvent] = []

    def refresh(self) -> None:
        events = self.engine.journal.events
        sessions = list(dict.fromkeys(e.session for e in events))
        if self.session.count() != len(sessions) + 1:
            current = self.session.currentData()
            self.session.blockSignals(True)
            self.session.clear()
            self.session.addItem("Toutes les sessions", None)
            for name in sessions:
                self.session.addItem(name, name)
            self.session.setCurrentIndex(max(0, self.session.findData(current)))
            self.session.blockSignals(False)
        broken = first_broken_link(events)
        self.integrity.setText(
            f"✓ Chaîne intacte : {len(events)} événement(s) vérifié(s)"
            if broken is None
            else f"✕ Chaîne rompue à l'événement n° {broken}"
        )
        set_props(self.integrity, tone="good" if broken is None else "critical")
        self._show()

    def _show(self) -> None:
        needle = self.search.text().strip().lower()
        session, action = self.session.currentData(), self.action.currentData()
        outcome = self.outcome.currentData()
        self._shown = [
            e
            for e in self.engine.journal.events
            if (session is None or e.session == session)
            and (action is None or e.action == action)
            and (outcome is None or e.outcome == outcome)
            and (not needle or needle in f"{e.target} {e.detail} {e.source.value}".lower())
        ]
        self.table.fill(
            [
                (
                    e.seq,
                    clock(e),
                    e.session,
                    e.source.value,
                    e.action.value,
                    e.target,
                    outcome_cell(e),
                    change_text(e),
                    e.unavailable_after,
                    e.detail,
                )
                for e in self._shown
            ]
        )
        self.table.scrollToBottom()

    def _detail(self) -> None:
        index = self.table.currentRow()
        if 0 <= index < len(self._shown):
            e = self._shown[index]
            date = local_time(e.timestamp).strftime("%d/%m/%Y")
            self.detail.setText(
                f"N° {e.seq}, {date} à {clock(e)}, {e.source.value}\n"
                f"{e.action.value} {e.target} : {e.outcome.value}. {e.detail}\n"
                f"Indisponibles : {e.unavailable_before} avant, {e.unavailable_after} après\n"
                f"Empreinte précédente : {e.previous}\nEmpreinte : {e.digest}"
            )


class F01Page(Page):
    title = "Test académique F01"
    subtitle = (
        "Un seul fichier fictif, F01, disponible au départ. Deux tentatives de blocage du même "
        "identifiant, puis une restauration."
    )
    EXPECTED = (
        ("État initial", FileState.AVAILABLE, 0),
        ("Après la 1re tentative", FileState.BLOCKED, 1),
        ("Après la 2e tentative", FileState.BLOCKED, 1),
        ("Après la restauration", FileState.AVAILABLE, 0),
    )

    def build(self) -> None:
        control = Card()
        self.guide = text(role="heading", wrap=True)
        self.start = push("Nouvelle épreuve F01", lambda: self.hub.load(F01))
        self.next = push("", self._next, "primary")
        self.auto = push("Dérouler tout le test", self._run_all)
        control.column.addWidget(self.guide)
        control.column.addLayout(row(self.next, self.auto, self.start))
        self.column.addWidget(control)
        steps = QHBoxLayout()
        steps.setSpacing(12)
        self.steps = []
        for name, _state, _count in self.EXPECTED:
            kpi = Kpi(name)
            steps.addWidget(kpi)
            self.steps.append(kpi)
        self.column.addLayout(steps)
        self.answers = []
        for number, question in enumerate(
            (
                "Prédire les états de F01 et le nombre de fichiers indisponibles",
                "Comparer le nombre de tentatives au nombre de changements d'état réels",
                "Citer les événements qui prouvent le retour à l'état initial",
            ),
            1,
        ):
            card = Card(f"Question {number:02d}", question)
            answer = text(wrap=True)
            card.column.addWidget(answer)
            self.column.addWidget(card)
            self.answers.append(answer)
        self.column.addStretch(1)

    @property
    def _events(self) -> list[AuditEvent]:
        """Événements d'état de l'épreuve en cours, vide si un autre scénario est chargé."""
        if self.engine.scenario is not F01:
            return []
        return forensics.state_events(self.engine.session_events)

    def _next(self) -> None:
        if self.engine.scenario is not F01:
            self.hub.load(F01)
        elif len(self._events) < 2:
            self.hub.step()
        else:
            self.hub.restore("F01")

    def _run_all(self) -> None:
        if self.hub.load(F01):
            for _ in range(3):
                self._next()

    def refresh(self) -> None:
        loaded, events = self.engine.scenario is F01, self._events
        # Une épreuve suit exactement blocage, blocage, restauration. Au-delà, on la recommence.
        pattern = [Action.BLOCK, Action.BLOCK, Action.RESTORE]
        conform = [e.action for e in events] == pattern[: len(events)]
        stage = len(events)
        labels = ("1re tentative de blocage", "2e tentative de blocage", "Restaurer F01")
        if not loaded:
            self.guide.setText("Chargez l'épreuve pour commencer.")
            self.next.setText("Charger l'épreuve F01")
        elif not conform:
            self.guide.setText(
                "Des actions supplémentaires ont été jouées. Démarrez une nouvelle épreuve."
            )
        elif stage < 3:
            self.guide.setText(f"Étape {stage + 1} sur 3 : {labels[stage].lower()}")
            self.next.setText(labels[stage])
        else:
            self.guide.setText("Épreuve terminée : résultats conformes au cahier des charges")
        self.next.setVisible(not loaded or (conform and stage < 3))
        self.next.setEnabled(not self.hub.playing and (not loaded or (conform and stage < 3)))
        self.auto.setEnabled(not self.hub.playing)

        series = forensics.unavailable_series(self.engine.session_events) if loaded else []
        states = [FileState.AVAILABLE] + [e.after for e in events] if loaded else []
        for i, (kpi, (_name, state, count)) in enumerate(
            zip(self.steps, self.EXPECTED, strict=True)
        ):
            if i < len(states):
                right = conform and states[i] == state and series[i] == count
                kpi.show_value(series[i], f"F01 {states[i]}", "good" if right else "critical")
            else:
                kpi.show_value("…", f"attendu : {count}, {state}")
        if not events or not conform:
            for answer in self.answers:
                answer.setText("La réponse s'affiche pendant l'épreuve.")
            return
        m = forensics.compute_metrics(self.engine.session_events)
        self.answers[0].setText(
            "États observés : "
            + ", ".join(states)
            + ".\nIndisponibles : "
            + ", ".join(map(str, series))
            + ".\nPrédiction complète : 0, 1, 1, 0. Le compteur suit les fichiers distincts."
        )
        self.answers[1].setText(
            f"{m.block_attempts} tentative(s) de blocage, {m.effective_blocks} blocage effectif, "
            f"{m.ineffective_blocks} sans effet.\n{m.transitions} changement(s) d'état réel(s) "
            "au total, restauration comprise."
        )
        (proof,) = forensics.prove_files(self.engine.session_events)
        if proof.restored:
            self.answers[2].setText(
                f"L'événement n° {proof.block_events[0]} montre F01 passant de disponible à "
                f"bloqué. L'événement n° {proof.restore_event} le montre passant de bloqué à "
                "disponible, son état initial."
            )
        else:
            self.answers[2].setText("La preuve sera complète après la restauration.")


class ReportPage(Page):
    title = "Rapport et audit"
    subtitle = "Confrontez une affirmation au journal, puis exportez le rapport de la session."

    def build(self) -> None:
        audit = Card(
            "Résultat à auditer",
            "Un rapport affirme que les tentatives de blocage ont rendu ce nombre de fichiers "
            "indisponibles :",
        )
        self.claim = QSpinBox()
        self.claim.setRange(0, 99)
        self.claim.setValue(2)
        self.claim.setFixedWidth(90)
        self.claim.setAccessibleName("Nombre de fichiers affirmé par le rapport")
        self.claim.valueChanged.connect(self.refresh)
        self.verdict = text(role="heading")
        self.reasons = text(wrap=True)
        audit.column.addLayout(row(self.claim, self.verdict))
        audit.column.addWidget(self.reasons)
        self.column.addWidget(audit)
        export = Card(
            "Rapport d'incident",
            "Compteurs, lecture du profil, preuves par fichier et journal de la session.",
        )
        self.session = QComboBox()
        export.column.addLayout(
            row(
                self.session,
                push("Exporter en PDF", lambda: self.hub.export("pdf"), "primary"),
                push("Exporter en HTML", lambda: self.hub.export("html")),
            )
        )
        self.column.addWidget(export)
        self.column.addStretch(1)

    @property
    def chosen_session(self) -> str:
        return self.session.currentData() or self.engine.session

    def refresh(self) -> None:
        sessions = [e for e in self.engine.journal.events if e.action is Action.SESSION]
        if self.session.count() != len(sessions):
            self.session.clear()
            for e in sessions:
                self.session.addItem(f"{e.session} : {e.target}", e.session)
            self.session.setCurrentIndex(len(sessions) - 1)
        events = self.engine.session_events
        audit = forensics.audit_claim(events, self.claim.value())
        if not audit.attempts:
            self.verdict.setText("En attente d'un incident")
            set_props(self.verdict, tone="")
        else:
            self.verdict.setText("✓ Affirmation exacte" if audit.valid else "✕ Affirmation fausse")
            set_props(self.verdict, tone="good" if audit.valid else "critical")
        self.reasons.setText(audit.justification)


PAGES: tuple[tuple[str, type[Page]], ...] = (
    ("Vue d'ensemble", OverviewPage),
    ("Scénarios", ScenarioPage),
    ("Restauration", RestorePage),
    ("Digital Forensics", ForensicsPage),
    ("Test F01", F01Page),
    ("Rapport et audit", ReportPage),
)
