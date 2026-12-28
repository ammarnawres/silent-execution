"""Scénarios académiques. Tout le contenu est inventé (domaines réservés ``.example``)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .model import BrowserProfile, Category, FictionalFile, SimulationError


class StepKind(StrEnum):
    READ = "lecture"
    BLOCK = "blocage"


@dataclass(frozen=True, slots=True)
class Step:
    """Étape d'incident. La restauration n'est volontairement pas une étape possible."""

    kind: StepKind
    target: str


@dataclass(frozen=True, slots=True)
class Scenario:
    key: str
    title: str
    summary: str
    files: tuple[FictionalFile, ...]
    profile: BrowserProfile
    steps: tuple[Step, ...]

    def __post_init__(self) -> None:
        known = {f.file_id for f in self.files}
        for step in self.steps:
            if step.kind is StepKind.BLOCK and step.target not in known:
                raise SimulationError(f"{self.key} : fichier inconnu {step.target}")


def _files(*rows: tuple[str, str, int]) -> tuple[FictionalFile, ...]:
    return tuple(
        FictionalFile(f"F{i:02d}", name, kind, size)
        for i, (name, kind, size) in enumerate(rows, start=1)
    )


def _reads() -> tuple[Step, ...]:
    return tuple(Step(StepKind.READ, category.value) for category in Category)


def _blocks(*ids: str) -> tuple[Step, ...]:
    return tuple(Step(StepKind.BLOCK, file_id) for file_id in ids)


F01 = Scenario(
    key="F01",
    title="Test académique F01",
    summary="Un seul fichier, deux tentatives de blocage du même identifiant, puis une "
    "restauration depuis le dashboard.",
    files=_files(("rapport_fictif.docx", "Document", 128)),
    profile=BrowserProfile("Aucun profil utilisé", {}),
    steps=_blocks("F01", "F01"),
)

SCHOOL = Scenario(
    key="S1",
    title="Secrétariat pédagogique",
    summary="Lecture d'un profil complet, puis blocage de tous les fichiers du poste fictif.",
    files=_files(
        ("notes_semestre.xlsx", "Tableur", 342),
        ("planning_examens.pdf", "PDF", 96),
        ("liste_inscrits.csv", "Données", 58),
        ("convocations.docx", "Document", 210),
        ("photo_promotion.jpg", "Image", 2480),
        ("budget_sorties.xlsx", "Tableur", 175),
    ),
    profile=BrowserProfile(
        "camille.exemple",
        {
            Category.CREDENTIALS: (
                "portail.campus.example",
                "messagerie.campus.example",
                "bibliotheque.campus.example",
            ),
            Category.COOKIES: tuple(f"session_fictive_{i:02d}" for i in range(1, 9)),
            Category.HISTORY: tuple(f"campus.example/page/{i}" for i in range(1, 13)),
        },
    ),
    steps=_reads() + _blocks("F01", "F02", "F03", "F04", "F05", "F06"),
)

CLINIC = Scenario(
    key="S2",
    title="Cabinet médical ciblé",
    summary="Blocage limité à quatre fichiers sur huit, avec deux tentatives répétées qui "
    "restent sans effet.",
    files=_files(
        ("agenda_consultations.ics", "Agenda", 44),
        ("dossiers_inventes.db", "Base", 5120),
        ("facturation.xlsx", "Tableur", 264),
        ("ordonnance_modele.docx", "Document", 72),
        ("radio_demo_1.png", "Image", 1890),
        ("radio_demo_2.png", "Image", 1764),
        ("contrat_entretien.pdf", "PDF", 330),
        ("notice_accueil.txt", "Texte", 6),
    ),
    profile=BrowserProfile(
        "accueil.exemple",
        {
            Category.CREDENTIALS: ("agenda.clinique.example", "stock.clinique.example"),
            Category.COOKIES: tuple(f"jeton_invente_{i}" for i in range(1, 6)),
            Category.HISTORY: tuple(f"clinique.example/recherche/{i}" for i in range(1, 10)),
        },
    ),
    steps=_reads() + _blocks("F02", "F03", "F02", "F05", "F06", "F03"),
)

UNSEEN = Scenario(
    key="S3",
    title="Cas inédit avec catégorie absente",
    summary="Le profil fictif ne possède pas de catégorie « cookies ». La lecture le signale "
    "et le reste de l'incident se poursuit.",
    files=_files(
        ("maquette_stand.svg", "Image", 88),
        ("devis_salon.pdf", "PDF", 147),
        ("contacts_fictifs.vcf", "Contacts", 12),
    ),
    profile=BrowserProfile(
        "atelier.exemple",
        {
            Category.CREDENTIALS: tuple(f"service{i}.atelier.example" for i in range(1, 5)),
            Category.HISTORY: tuple(f"atelier.example/visite/{i}" for i in range(1, 8)),
        },
    ),
    steps=_reads() + _blocks("F01", "F02", "F03"),
)

CATALOG: tuple[Scenario, ...] = (SCHOOL, CLINIC, UNSEEN, F01)

MAX_FILES = 24
MAX_ENTRIES = 500


def build_custom(
    *,
    file_count: int,
    entries: dict[Category, int | None],
    repeats: int = 0,
) -> Scenario:
    """Construit un cas inédit. ``None`` signifie que la catégorie est absente du profil.

    ``repeats`` ajoute des tentatives sur des fichiers déjà bloqués, à tour de rôle.
    """
    if not 1 <= file_count <= MAX_FILES:
        raise SimulationError(f"Le nombre de fichiers doit être compris entre 1 et {MAX_FILES}.")
    if not 0 <= repeats <= MAX_FILES:
        raise SimulationError(f"Les répétitions doivent être comprises entre 0 et {MAX_FILES}.")
    present: dict[Category, tuple[str, ...]] = {}
    for category in Category:
        amount = entries.get(category)
        if amount is None:
            continue
        if not 0 <= amount <= MAX_ENTRIES:
            raise SimulationError(f"Une catégorie contient entre 0 et {MAX_ENTRIES} entrées.")
        present[category] = tuple(f"{category.value}.example/{i}" for i in range(1, amount + 1))
    files = _files(
        *((f"document_invente_{i:02d}.txt", "Texte", 10 + i) for i in range(1, file_count + 1))
    )
    ids = [f.file_id for f in files]
    again = [ids[i % len(ids)] for i in range(repeats)]
    absent = [c.value for c in Category if c not in present]
    return Scenario(
        key="PERSO",
        title="Cas inédit personnalisé",
        summary=f"{file_count} fichier(s), {repeats} tentative(s) répétée(s), "
        f"catégorie(s) absente(s) : {', '.join(absent) or 'aucune'}.",
        files=files,
        profile=BrowserProfile("cas.inedit", present),
        steps=_reads() + _blocks(*ids, *again),
    )
