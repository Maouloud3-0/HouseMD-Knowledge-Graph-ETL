# Modèle de données

```mermaid
erDiagram
    SEASONS ||--o{ EPISODES : contains
    ACTORS ||--o{ PORTRAYALS : has
    CHARACTERS ||--o{ PORTRAYALS : is_portrayed
    CHARACTERS ||--o{ CHARACTER_SEASONS : active_during
    SEASONS ||--o{ CHARACTER_SEASONS : includes
    CHARACTERS ||--o| MEDICAL_STAFF : may_be
    CHARACTERS ||--o| PATIENTS : may_be
    CHARACTERS ||--o| PARTICIPANTS : may_be
```

## Correspondance avec le graphe

- `Episode -[:IN_SEASON]-> Season` est une relation exacte issue des CSV.
- `Actor -[:PORTRAYS]-> Character` est une relation exacte issue de la table fusionnée.
- `Character -[:ACTIVE_DURING]-> Season` est une relation **inférée** par chevauchement entre
  la période créditée de l'acteur et les années de diffusion de la saison.
- `Character -[:DIAGNOSED_WITH]-> Condition` vient de la table patient.
- `Character -[:HAS_SPECIALTY]-> Specialty` vient de la table du personnel médical.

Il n'existe pas de relation `APPEARS_IN` entre acteur et épisode : les sources disponibles ne
contiennent pas les crédits détaillés épisode par épisode.
