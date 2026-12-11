"""Exports de la réunion : note PDF, sélection (Excel, CSV), liste (Excel, CSV, PDF) ; même grille que l'écran."""
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response
from sqlalchemy.orm import Session

from ..db import session
from ..exports import csv_fr, excel, pdf
from ..exports.contexte import preparer
from ..modeles import Compte
from ..schemas import MoisReunion
from ..securite import compte_courant

routeur = APIRouter()

MIME_PDF = "application/pdf"
MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MIME_CSV = "text/csv; charset=utf-8"


def _reponse(contenu: bytes, mime: str, type_: str, mois: str, extension: str) -> Response:
    # Nom de fichier construit uniquement à partir de valeurs validées (type fixe, mois au format AAAA-MM).
    nom = f"SahelPredict_{type_}_{mois}.{extension}"
    return Response(contenu, media_type=mime, headers={
        "Content-Disposition": f'attachment; filename="{nom}"',
        "Cache-Control": "no-store",  # documents personnels : jamais mis en cache
    })


@routeur.get("/exports/{mois_reunion}/note.pdf")
def note_pdf(mois_reunion: Annotated[MoisReunion, Path()], compte: Compte = Depends(compte_courant),
             bd: Session = Depends(session)) -> Response:
    return _reponse(pdf.note_reunion(bd, compte, mois_reunion), MIME_PDF, "note", mois_reunion, "pdf")


@routeur.get("/exports/{mois_reunion}/selection.xlsx")
def selection_xlsx(mois_reunion: Annotated[MoisReunion, Path()], compte: Compte = Depends(compte_courant),
                   bd: Session = Depends(session)) -> Response:
    return _reponse(excel.selection(preparer(bd, compte, mois_reunion)), MIME_XLSX, "selection",
                    mois_reunion, "xlsx")


@routeur.get("/exports/{mois_reunion}/liste.xlsx")
def liste_xlsx(mois_reunion: Annotated[MoisReunion, Path()], compte: Compte = Depends(compte_courant),
               bd: Session = Depends(session)) -> Response:
    return _reponse(excel.liste(preparer(bd, compte, mois_reunion)), MIME_XLSX, "liste", mois_reunion, "xlsx")


@routeur.get("/exports/{mois_reunion}/selection.csv")
def selection_csv(mois_reunion: Annotated[MoisReunion, Path()], compte: Compte = Depends(compte_courant),
                  bd: Session = Depends(session)) -> Response:
    return _reponse(csv_fr.selection(preparer(bd, compte, mois_reunion)), MIME_CSV, "selection", mois_reunion,
                    "csv")


@routeur.get("/exports/{mois_reunion}/liste.csv")
def liste_csv(mois_reunion: Annotated[MoisReunion, Path()], compte: Compte = Depends(compte_courant),
              bd: Session = Depends(session)) -> Response:
    return _reponse(csv_fr.liste(preparer(bd, compte, mois_reunion)), MIME_CSV, "liste", mois_reunion, "csv")


@routeur.get("/exports/{mois_reunion}/liste.pdf")
def liste_pdf(mois_reunion: Annotated[MoisReunion, Path()], compte: Compte = Depends(compte_courant),
              bd: Session = Depends(session)) -> Response:
    return _reponse(pdf.liste(preparer(bd, compte, mois_reunion)), MIME_PDF, "liste", mois_reunion, "pdf")
