# دورك · Dorek

Plateforme nationale de rendez-vous des APC pour les trois documents biométriques
(carte d'identité, passeport, permis de conduire), en **arabe, français et anglais**.

- **Backend** : Django 6 + Django REST Framework + SimpleJWT, base **SQLite**
- **Frontend** : React 19 + Vite + Tailwind CSS 4 + i18next (arabe en RTL)
- **Rôles** : citoyen, agent de guichet, administrateur

Documents de conception : `conception/Dorek_Diagrammes_UML.pdf` et le cahier des charges.

---

## Installation

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install django djangorestframework djangorestframework-simplejwt django-cors-headers "qrcode[pil]" python-dotenv
copy .env.example .env
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
```

### 2. Frontend (dans un second terminal)

```powershell
cd frontend
npm install
npm run dev
```

Ouvrir http://localhost:5173. Les appels `/api` sont relayés vers Django (port 8000).

### 3. Tâches planifiées (rappels, absences, liste d'attente, alertes d'expiration)

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py run_jobs --loop
```

Sans `--loop`, la commande s'exécute une seule fois (pratique avec le Planificateur de tâches de Windows).

---

## Comptes de démonstration (créés par `seed_demo`)

| Rôle | E-mail | Mot de passe |
| --- | --- | --- |
| Administrateur national (toutes les wilayas) | admin@dorek.dz | Admin12345! |
| Administrateur de wilaya (Tiaret : statistiques, guichets, horaires, agents, suspensions et journal de sa wilaya ; pas de procédures, pièces ni paramètres) | admin.tiaret@dorek.dz | Admin12345! |
| Agent (Alger-Centre, guichets 1, 2, 3) | agent1@dorek.dz, agent2@…, agent3@… | Agent12345! |
| Agent (Tiaret, guichet 1) | agent.tiaret@dorek.dz | Agent12345! |
| Citoyen (Alger-Centre, 1 enfant, CNIBE renouvelable) | citoyen@dorek.dz | Citoyen12345! |
| Citoyenne (Oran) | citoyen2@dorek.dz | Citoyen12345! |

Ces mots de passe ne servent qu'en local. Changez-les avant toute mise en ligne.

`seed_demo` crée aussi 4 rendez-vous **du jour** (RDV-DEMO-0001 à 0004, Alger-Centre, guichet 1) à partir de
l'heure actuelle, pour tester le scan au guichet. Pour les recréer plus tard :

```powershell
.\.venv\Scripts\python.exe manage.py seed_demo --today-only
```

En développement, les e-mails (confirmation avec QR code, rappels…) s'affichent dans le terminal de Django.

### Wilayas et communes

`seed_demo` crée les **69 wilayas** (découpage de la loi publiée au JO n° 25 de 2026), chacune avec sa commune
chef-lieu, 3 guichets et des horaires par défaut ; Alger, Oran, Constantine et Blida ont 3 communes chacune.
Les wilayas créées en 2019 et 2026 sont reliées à leur wilaya mère. Source : `backend/locations/data.py`.

Pour charger la liste complète des communes (CSV UTF-8 ou JSON, colonnes `wilaya_code,code,name_ar,name_fr,name_en`) :

```powershell
.\.venv\Scripts\python.exe manage.py import_communes communes.csv --with-defaults --dry-run
.\.venv\Scripts\python.exe manage.py import_communes communes.csv --with-defaults
```

L'import est transactionnel : à la moindre ligne invalide, rien n'est enregistré.

---

## Pages

| Espace | Adresse |
| --- | --- |
| Public | `/`, `/guide`, `/login`, `/register` |
| Citoyen | `/citizen`, `/citizen/book` (assistant en 6 étapes), `/citizen/appointments`, `/citizen/children`, `/citizen/documents`, `/citizen/profile` |
| Agent | `/agent` (scan QR ou code, file du jour, clôture), `/agent/ready`, `/agent/citizens` (dossier d'un citoyen de sa commune : enfants rattachés après contrôle du livret de famille, documents enregistrés après contrôle de l'original) |
| Administrateur | `/admin` (statistiques), `/admin/procedures`, `/admin/rules`, `/admin/territory`, `/admin/agents`, `/admin/suspended`, `/admin/audit`, `/admin/settings` |
| Écran de salle | `/display/<id de la commune>` (trilingue, sans connexion) |
| Django admin (secours) | http://127.0.0.1:8000/django-admin/ |

---

## Tests

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py test tests
cd ..\frontend
npm run check:i18n
```

Les 30 tests backend reprennent les critères d'acceptation du cahier des charges (double réservation,
fenêtre de renouvellement, checklist d'un mineur, QR d'une autre commune, QR falsifié, code réutilisé,
absence puis suspension, jour férié…) et déroulent les parcours complets (`tests/test_flows.py`) : première
demande → contrôle des pièces par l'agent → document prêt avec son numéro → retrait, renouvellement, demande
déjà en cours, déplacement, annulation, liste d'attente, notation, tâches planifiées et droits de chaque rôle.
`check:i18n` vérifie que chaque texte existe en arabe, français et anglais.

---

## Règles réglementaires

Aucune règle n'est écrite dans le code : âges, validités, fenêtre de renouvellement, pièces exigées et
leurs conditions sont en base et modifiables dans **Administration → Procédures / Pièces exigées**.
Les valeurs marquées « À confirmer » viennent de sources secondaires et doivent être validées auprès du
ministère de l'Intérieur ou d'une APC. Les dates des fêtes religieuses et du Ramadan 2027 sont indicatives.

## Structure

```
backend/
  config/         réglages, routes
  core/           paramètres, journal d'audit, permissions, données de démo
  accounts/       utilisateurs (3 rôles), enfants, agents
  locations/      wilayas, communes, guichets, horaires, jours fériés
  procedures/     documents, procédures, règles de pièces, moteur d'éligibilité
  appointments/   créneaux, réservation, QR, guichet, liste d'attente, tâches planifiées
  notifications/  e-mails trilingues et notifications internes
  tests/
frontend/src/
  api/ auth/ components/ i18n/ pages/{public,citizen,agent,admin} utils/
```
