# -*- coding: utf-8 -*-
"""Vues API REST SIGFOR (Phase 6.1.1.1 — lecture ; 6.1.1.2 — écriture)."""

from django.conf import settings
from django.db.models import Avg, Count, Q, Value
from django.db.models.functions import Replace, Upper
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.puits.models import Forage, Puits
from apps.referentiels.models import Bloc, Contracteur, Formation, Operateur, Rig

from .permissions import EstAdmin, EstAuthentifie, EstGestionnaire
from .serializers import (
    BlocSerializer,
    ContracteurSerializer,
    ForageEcritureSerializer,
    ForageSerializer,
    FormationSerializer,
    OperateurSerializer,
    PuitsDetailSerializer,
    PuitsEcritureSerializer,
    PuitsListSerializer,
    RigSerializer,
)

AUTH_CLASSES = [SessionAuthentication, TokenAuthentication, JWTAuthentication]

_FILTRE_ACTIF = OpenApiParameter(
    "actif", bool, description="Filtrer par statut actif/inactif."
)


# ─────────────────────────── Référentiels (lecture seule) ────────────────────

@extend_schema_view(
    list=extend_schema(
        summary="Liste des blocs pétroliers",
        description="Retourne tous les blocs au format canonique CI-NNN, ordonnés par code.",
        parameters=[
            _FILTRE_ACTIF,
            OpenApiParameter("zone", str, description="Filtrer par zone : ONSHORE ou OFFSHORE."),
        ],
        tags=["Référentiels"],
    ),
    retrieve=extend_schema(
        summary="Détail d'un bloc",
        tags=["Référentiels"],
    ),
)
class BlocViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Liste et détail des blocs pétroliers.

    Filtres : `?actif=true|false`, `?zone=ONSHORE|OFFSHORE`
    """

    queryset = Bloc.objects.all().order_by("code")
    serializer_class = BlocSerializer
    authentication_classes = AUTH_CLASSES
    permission_classes = [EstAuthentifie]

    def get_queryset(self):
        qs = super().get_queryset()
        actif = self.request.query_params.get("actif")
        zone = self.request.query_params.get("zone")
        if actif is not None:
            qs = qs.filter(actif=(actif.lower() == "true"))
        if zone:
            qs = qs.filter(zone=zone.upper())
        return qs


@extend_schema_view(
    list=extend_schema(summary="Liste des opérateurs", parameters=[_FILTRE_ACTIF], tags=["Référentiels"]),
    retrieve=extend_schema(summary="Détail d'un opérateur", tags=["Référentiels"]),
)
class OperateurViewSet(viewsets.ReadOnlyModelViewSet):
    """Liste et détail des opérateurs. Filtre : `?actif=true|false`"""

    queryset = Operateur.objects.all().order_by("nom")
    serializer_class = OperateurSerializer
    authentication_classes = AUTH_CLASSES
    permission_classes = [EstAuthentifie]

    def get_queryset(self):
        qs = super().get_queryset()
        actif = self.request.query_params.get("actif")
        if actif is not None:
            qs = qs.filter(actif=(actif.lower() == "true"))
        return qs


@extend_schema_view(
    list=extend_schema(summary="Liste des contracteurs", tags=["Référentiels"]),
    retrieve=extend_schema(summary="Détail d'un contracteur", tags=["Référentiels"]),
)
class ContracteurViewSet(viewsets.ReadOnlyModelViewSet):
    """Liste et détail des contracteurs."""

    queryset = Contracteur.objects.all().order_by("nom")
    serializer_class = ContracteurSerializer
    authentication_classes = AUTH_CLASSES
    permission_classes = [EstAuthentifie]


@extend_schema_view(
    list=extend_schema(summary="Liste des rigs", tags=["Référentiels"]),
    retrieve=extend_schema(summary="Détail d'un rig", tags=["Référentiels"]),
)
class RigViewSet(viewsets.ReadOnlyModelViewSet):
    """Liste et détail des rigs."""

    queryset = Rig.objects.all().order_by("nom")
    serializer_class = RigSerializer
    authentication_classes = AUTH_CLASSES
    permission_classes = [EstAuthentifie]


@extend_schema_view(
    list=extend_schema(summary="Liste des formations géologiques", tags=["Référentiels"]),
    retrieve=extend_schema(summary="Détail d'une formation", tags=["Référentiels"]),
)
class FormationViewSet(viewsets.ReadOnlyModelViewSet):
    """Liste et détail des formations géologiques."""

    queryset = Formation.objects.all().order_by("nom")
    serializer_class = FormationSerializer
    authentication_classes = AUTH_CLASSES
    permission_classes = [EstAuthentifie]


# ─────────────────────────── Puits ───────────────────────────────────────────

_FILTRES_PUITS = [
    OpenApiParameter("nom", str, description="Recherche par nom (insensible casse/espaces)."),
    OpenApiParameter("bloc", str, description="Code bloc canonique (ex. CI-101)."),
    OpenApiParameter("statut", str, description="Statut canonique : GAZ, HUILE, SEC…"),
    OpenApiParameter("type_puits", str, description="Type : EXPLORATION, DEVELOPPEMENT…"),
    OpenApiParameter("environnement", str, description="ONSHORE ou OFFSHORE."),
    OpenApiParameter("operateur", int, description="Identifiant de l'opérateur."),
    OpenApiParameter("annee_min", int, description="Année de fin de forage ≥ cette valeur."),
    OpenApiParameter("annee_max", int, description="Année de fin de forage ≤ cette valeur."),
    OpenApiParameter("td_min", float, description="Profondeur totale (ft) ≥ cette valeur."),
    OpenApiParameter("td_max", float, description="Profondeur totale (ft) ≤ cette valeur."),
]


@extend_schema_view(
    list=extend_schema(
        summary="Liste des puits (filtrée, paginée)",
        description=(
            "Retourne la liste paginée des puits actifs (non supprimés logiquement). "
            "Combinaison libre de tous les filtres disponibles. "
            "Rôle minimum requis : LECTEUR."
        ),
        parameters=_FILTRES_PUITS,
        tags=["Puits"],
    ),
    retrieve=extend_schema(
        summary="Fiche détaillée d'un puits",
        description="Retourne tous les champs du puits ainsi que ses forages et horizons forés.",
        tags=["Puits"],
    ),
    create=extend_schema(
        summary="Créer un puits",
        description="Rôle requis : GESTIONNAIRE ou ADMIN. "
                    "Le champ `td_m` est calculé automatiquement depuis `td_ft`.",
        tags=["Puits"],
    ),
    update=extend_schema(
        summary="Mettre à jour un puits (remplacement complet)",
        description="Rôle requis : GESTIONNAIRE ou ADMIN.",
        tags=["Puits"],
    ),
    partial_update=extend_schema(
        summary="Mettre à jour un puits (partiel)",
        description="Rôle requis : GESTIONNAIRE ou ADMIN.",
        tags=["Puits"],
    ),
    destroy=extend_schema(
        summary="Supprimer logiquement un puits",
        description="Suppression logique (est_supprime=True). Rôle requis : GESTIONNAIRE ou ADMIN.",
        tags=["Puits"],
    ),
)
class PuitsViewSet(viewsets.ModelViewSet):
    """
    CRUD puits avec filtres multicritères.

    ### Filtres disponibles (GET /api/puits/)
    - `?nom=IBIS` — recherche insensible à la casse et aux espaces
    - `?bloc=CI-101` — code exact du bloc
    - `?statut=GAZ` — statut canonique
    - `?type_puits=EXPLORATION`
    - `?environnement=OFFSHORE`
    - `?operateur=<id>`
    - `?annee_min=2000&annee_max=2015` — filtre sur date_fin_forage
    - `?td_min=1000&td_max=5000` — plage de profondeur totale (ft)

    ### Permissions
    - Lecture : tous les rôles (LECTEUR, GESTIONNAIRE, ADMIN)
    - Création / modification / suppression logique : GESTIONNAIRE+
    - Restauration : ADMIN
    """

    authentication_classes = AUTH_CLASSES
    permission_classes = [EstAuthentifie]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update"):
            return [EstGestionnaire()]
        if self.action == "restaurer":
            return [EstAdmin()]
        return [EstAuthentifie()]

    def get_serializer_class(self):
        if self.action == "list":
            return PuitsListSerializer
        if self.action in ("create", "update", "partial_update"):
            return PuitsEcritureSerializer
        return PuitsDetailSerializer

    def get_queryset(self):
        qs = (
            Puits.objects.select_related("bloc", "operateur", "formation_td")
            .filter(est_supprime=False)
            .order_by("nom")
        )
        p = self.request.query_params

        nom = p.get("nom")
        if nom:
            nom_n = nom.strip().upper().replace(" ", "")
            qs = qs.annotate(
                nom_n=Upper(Replace("nom", Value(" "), Value("")))
            ).filter(nom_n__contains=nom_n)

        bloc = p.get("bloc")
        if bloc:
            qs = qs.filter(bloc__code__iexact=bloc)

        for champ in ("statut", "type_puits", "environnement"):
            val = p.get(champ)
            if val:
                qs = qs.filter(**{champ: val.upper()})

        operateur = p.get("operateur")
        if operateur:
            qs = qs.filter(operateur_id=operateur)

        annee_min = p.get("annee_min")
        annee_max = p.get("annee_max")
        if annee_min:
            qs = qs.filter(date_fin_forage__year__gte=annee_min)
        if annee_max:
            qs = qs.filter(date_fin_forage__year__lte=annee_max)

        td_min = p.get("td_min")
        td_max = p.get("td_max")
        if td_min:
            qs = qs.filter(td_ft__gte=td_min)
        if td_max:
            qs = qs.filter(td_ft__lte=td_max)

        if self.action == "retrieve":
            qs = qs.prefetch_related("forages__horizons__formation", "forages__operateur", "forages__rig", "forages__contracteur")

        return qs

    def destroy(self, request, *args, **kwargs):
        """Suppression logique uniquement (est_supprime=True)."""
        if not (request.user and request.user.role in ("GESTIONNAIRE", "ADMIN")):
            return Response({"detail": "Accès interdit."}, status=status.HTTP_403_FORBIDDEN)
        instance = self.get_object()
        instance.est_supprime = True
        instance._change_reason = f"Suppression logique par {request.user}"
        instance.save(update_fields=["est_supprime", "modifie_le"])
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        summary="Restaurer un puits supprimé",
        description="Annule la suppression logique d'un puits. Rôle requis : ADMIN.",
        tags=["Puits"],
        responses={200: {"type": "object", "properties": {"detail": {"type": "string"}}}},
    )
    @action(detail=True, methods=["post"], permission_classes=[EstAdmin])
    def restaurer(self, request, pk=None):
        """Restauration d'un puits supprimé logiquement (ADMIN uniquement)."""
        instance = Puits.objects.filter(pk=pk, est_supprime=True).first()
        if not instance:
            return Response(
                {"detail": "Puits non trouvé ou non supprimé."},
                status=status.HTTP_404_NOT_FOUND,
            )
        instance.est_supprime = False
        instance._change_reason = f"Restauration par {request.user}"
        instance.save(update_fields=["est_supprime", "modifie_le"])
        return Response({"detail": "Puits restauré."})


# ─────────────────────────── Forages ─────────────────────────────────────────

@extend_schema_view(
    list=extend_schema(
        summary="Liste des forages",
        description="Filtrés et paginés. Données financières masquées pour les Lecteurs.",
        parameters=[
            OpenApiParameter("puits", int, description="Identifiant du puits."),
            OpenApiParameter("annee", int, description="Année du forage."),
            OpenApiParameter("rig", int, description="Identifiant du rig."),
            OpenApiParameter("operateur", int, description="Identifiant de l'opérateur."),
        ],
        tags=["Forages"],
    ),
    retrieve=extend_schema(summary="Détail d'un forage", tags=["Forages"]),
    create=extend_schema(
        summary="Créer un forage",
        description="Rôle requis : GESTIONNAIRE ou ADMIN. `td_m` calculé automatiquement.",
        tags=["Forages"],
    ),
    update=extend_schema(summary="Mettre à jour un forage (complet)", tags=["Forages"]),
    partial_update=extend_schema(summary="Mettre à jour un forage (partiel)", tags=["Forages"]),
    destroy=extend_schema(summary="Supprimer un forage", tags=["Forages"]),
)
class ForageViewSet(viewsets.ModelViewSet):
    """
    CRUD forages.

    Filtres : `?puits=<id>`, `?annee=2015`, `?rig=<id>`, `?operateur=<id>`

    ### Permissions
    - Lecture : tous les rôles
    - Écriture : GESTIONNAIRE+
    """

    authentication_classes = AUTH_CLASSES

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [EstGestionnaire()]
        return [EstAuthentifie()]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return ForageEcritureSerializer
        return ForageSerializer

    def get_queryset(self):
        qs = (
            Forage.objects.select_related("puits", "operateur", "rig", "contracteur")
            .prefetch_related("horizons__formation")
            .order_by("puits__nom", "annee")
        )
        p = self.request.query_params
        puits_id = p.get("puits")
        if puits_id:
            qs = qs.filter(puits_id=puits_id)
        annee = p.get("annee")
        if annee:
            qs = qs.filter(annee=annee)
        rig_id = p.get("rig")
        if rig_id:
            qs = qs.filter(rig_id=rig_id)
        operateur_id = p.get("operateur")
        if operateur_id:
            qs = qs.filter(operateur_id=operateur_id)
        return qs


# ─────────────────────────── Statistiques ────────────────────────────────────

@extend_schema(
    summary="Statistiques agrégées sur les puits",
    description=(
        "Retourne les indicateurs clés : total de puits, répartitions par statut, type, "
        "environnement, top 10 des blocs, distribution par décennie et profondeur moyenne."
    ),
    tags=["Statistiques"],
    responses={200: dict},
)
class StatistiquesView(APIView):
    """
    Statistiques agrégées sur les puits.

    Retourne :
    - `total` : nombre de puits actifs
    - `par_statut` : répartition par statut
    - `par_type` : répartition par type
    - `par_environnement` : répartition onshore/offshore
    - `par_bloc` (top 10) : blocs ayant le plus de puits
    - `par_decennie` : distribution temporelle par décennie
    - `td_moyen_m` : profondeur totale moyenne en mètres
    """

    authentication_classes = AUTH_CLASSES
    permission_classes = [EstAuthentifie]

    def get(self, request):
        qs = Puits.objects.filter(est_supprime=False)
        total = qs.count()

        par_statut = list(
            qs.exclude(statut__isnull=True)
            .values("statut")
            .annotate(nombre=Count("id"))
            .order_by("-nombre")
        )
        par_type = list(
            qs.exclude(type_puits__isnull=True)
            .values("type_puits")
            .annotate(nombre=Count("id"))
            .order_by("-nombre")
        )
        par_env = list(
            qs.exclude(environnement__isnull=True)
            .values("environnement")
            .annotate(nombre=Count("id"))
            .order_by("-nombre")
        )
        par_bloc = list(
            qs.exclude(bloc__isnull=True)
            .values("bloc__code")
            .annotate(nombre=Count("id"))
            .order_by("-nombre")[:10]
        )
        # Décennies basées sur date_fin_forage
        par_decennie_raw = (
            qs.exclude(date_fin_forage__isnull=True)
            .values("date_fin_forage__year")
            .annotate(nombre=Count("id"))
            .order_by("date_fin_forage__year")
        )
        decennies: dict = {}
        for row in par_decennie_raw:
            annee = row["date_fin_forage__year"]
            decennie = f"{(annee // 10) * 10}s"
            decennies[decennie] = decennies.get(decennie, 0) + row["nombre"]
        par_decennie = [{"decennie": k, "nombre": v} for k, v in sorted(decennies.items())]

        td_moyen = qs.exclude(td_m__isnull=True).aggregate(moy=Avg("td_m"))["moy"]

        return Response(
            {
                "total": total,
                "par_statut": par_statut,
                "par_type": par_type,
                "par_environnement": par_env,
                "par_bloc_top10": par_bloc,
                "par_decennie": par_decennie,
                "td_moyen_m": round(float(td_moyen), 2) if td_moyen else None,
            }
        )


# ─────────────────────────── Recherche ───────────────────────────────────────

@extend_schema(
    summary="Recherche multicritère de puits",
    description=(
        "Endpoint de recherche optimisé retournant count + liste de résultats (non paginée). "
        "Paramètres identiques à GET /api/puits/."
    ),
    parameters=_FILTRES_PUITS,
    tags=["Recherche"],
    responses={200: dict},
)
class RechercheView(APIView):
    """
    Recherche multicritère rapide sur les puits (alias de GET /api/puits/ avec filtres).

    Retourne une liste paginée de puits correspondant aux critères.
    Paramètres identiques à PuitsViewSet : `nom`, `bloc`, `statut`, `type_puits`,
    `environnement`, `operateur`, `annee_min`, `annee_max`, `td_min`, `td_max`.
    """

    authentication_classes = AUTH_CLASSES
    permission_classes = [EstAuthentifie]

    def get(self, request):
        qs = (
            Puits.objects.select_related("bloc", "operateur")
            .filter(est_supprime=False)
            .order_by("nom")
        )
        p = request.query_params

        nom = p.get("nom")
        if nom:
            nom_n = nom.strip().upper().replace(" ", "")
            qs = qs.annotate(
                nom_n=Upper(Replace("nom", Value(" "), Value("")))
            ).filter(nom_n__contains=nom_n)

        bloc = p.get("bloc")
        if bloc:
            qs = qs.filter(bloc__code__iexact=bloc)

        for champ in ("statut", "type_puits", "environnement"):
            val = p.get(champ)
            if val:
                qs = qs.filter(**{champ: val.upper()})

        operateur = p.get("operateur")
        if operateur:
            qs = qs.filter(operateur_id=operateur)

        annee_min = p.get("annee_min")
        annee_max = p.get("annee_max")
        if annee_min:
            qs = qs.filter(date_fin_forage__year__gte=annee_min)
        if annee_max:
            qs = qs.filter(date_fin_forage__year__lte=annee_max)

        td_min = p.get("td_min")
        td_max = p.get("td_max")
        if td_min:
            qs = qs.filter(td_ft__gte=td_min)
        if td_max:
            qs = qs.filter(td_ft__lte=td_max)

        serializer = PuitsListSerializer(qs, many=True, context={"request": request})
        return Response({"count": qs.count(), "resultats": serializer.data})
