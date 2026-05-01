# Frontend Patrimoine

Next.js 15 + React 19 + Tailwind. Esthétique éditoriale warm dark.

## Démarrage

```bash
# Installer les deps (une fois)
npm install

# Lancer en dev. Le backend doit tourner sur http://127.0.0.1:8000
npm run dev
```

→ http://localhost:3000

## Architecture

```
app/
  layout.tsx           Layout racine + Sidebar
  page.tsx             Tableau de bord
  accounts/page.tsx    Gestion des comptes
  transactions/page.tsx Liste avec filtres et recherche
  import/page.tsx      Upload CSV/OFX drag-drop

components/
  Sidebar.tsx          Navigation latérale
  NetWorthHero.tsx     Carte principale du patrimoine
  NetWorthChart.tsx    Graphique d'évolution (Recharts)
  AllocationCard.tsx   Répartition par type d'asset
  AccountsList.tsx     Liste des comptes avec soldes
  EmptyState.tsx       État vide

lib/
  api.ts               Client API typé
  utils.ts             Helpers de formatage
```

## Design tokens

Palette définie dans `tailwind.config.ts` :
- `bg.*` : fonds (DEFAULT, raised, elevated, border)
- `ink.*` : textes (DEFAULT, muted, subtle, dim)
- `accent` : amber brûlé pour les CTA et accents
- `positive` / `negative` : vert olive / rouge brique

Fontes :
- `font-display` : Fraunces (serif italique pour les chiffres et titres)
- `font-sans` : Geist (UI)
- `font-mono` : Geist Mono (montants, codes)
