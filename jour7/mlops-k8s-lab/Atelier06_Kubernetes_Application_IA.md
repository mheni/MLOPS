# Atelier 06 – Automatiser l'application d'IA avec Kubernetes

> **Cours :** MLOps Fundamentals · **Niveau :** Intermédiaire · **Durée estimée :** 3 h 30 – 4 h
> **Prérequis :** Atelier 05 terminé (application Iris à 4 conteneurs avec Docker Compose), au moins 4 Go de mémoire disponibles pour le cluster, Python 3 sur votre PC (uniquement pour les scripts de test, bibliothèque standard)
> **Fil rouge :** la même application (front-end → backend Flask → service modèle + PostgreSQL), désormais déployée, surveillée, réparée, mise à jour et mise à l'échelle **automatiquement** par Kubernetes
> **Plateformes :** 🪟 **Windows** : Docker Desktop (Kubernetes activé) + VS Code + PowerShell · 🐧 **Ubuntu** 22.04 / 24.04 : Docker Engine + minikube + VS Code + bash
> **Droits d'auteur :** © 2026 Dr. Ing. Maher HENI. Tous droits réservés. Toute modification ou diffusion de cet atelier est soumise à l'autorisation écrite de l'auteur.

---

## Table des matières

- [Présentation de l'atelier](#présentation-de-latelier)
- [Tâche 1. Activer Kubernetes et découvrir les pods](#tâche-1-activer-kubernetes-et-découvrir-les-pods)
- [Tâche 2. Préparer le projet et construire les images](#tâche-2-préparer-le-projet-et-construire-les-images)
- [Tâche 3. Créer le namespace, le Secret et les ConfigMaps](#tâche-3-créer-le-namespace-le-secret-et-les-configmaps)
- [Tâche 4. Déployer la base de données (StatefulSet et volume persistant)](#tâche-4-déployer-la-base-de-données-statefulset-et-volume-persistant)
- [Tâche 5. Déployer le service modèle et le backend (Deployments, Services, sondes)](#tâche-5-déployer-le-service-modèle-et-le-backend-deployments-services-sondes)
- [Tâche 6. Exposer le front-end et tester l'application](#tâche-6-exposer-le-front-end-et-tester-lapplication)
- [Tâche 7. Auto-guérison, persistance et mise à l'échelle](#tâche-7-auto-guérison-persistance-et-mise-à-léchelle)
- [Tâche 8. Mises à jour progressives, retour arrière et autoscaling](#tâche-8-mises-à-jour-progressives-retour-arrière-et-autoscaling)
- [Bilan de l'atelier](#bilan-de-latelier)
- [Corrigé du QCM](#corrigé-du-qcm)
- [Fin de l'atelier](#fin-de-latelier)

---

## Présentation de l'atelier

### Contexte et scénario

À l'Atelier 05, Docker Compose a démarré les quatre conteneurs de l'application avec une seule commande. Compose reste cependant limité à **une seule machine** et à des automatismes simples : il redémarre un conteneur qui plante (`restart: unless-stopped`), mais il ne sait pas répartir la charge sur plusieurs copies d'un service, remplacer une version par une autre **sans coupure**, revenir en arrière en une commande, ni ajouter des copies quand la charge augmente.

**Kubernetes** (abrégé **K8s**) est un **orchestrateur** : vous lui décrivez l'**état voulu** (« 2 copies du service modèle en version 1.0, toujours prêtes ») et il travaille en permanence pour que l'état réel corresponde à cet état voulu. Si un conteneur plante, il le relance ; si un pod disparaît, il en recrée un ; si vous demandez la version 2.0, il remplace les pods un par un en gardant le service disponible. C'est cette **boucle de réconciliation** qui apporte la couche d'automatisation.

Dans cet atelier, vous déployez **la même application** que dans l'Atelier 05 sur un cluster Kubernetes local, et vous observez chacune de ces automatisations.

### Windows ou Ubuntu : deux façons d'obtenir le cluster

L'atelier se réalise au choix sous **Windows** ou sous **Ubuntu**. Les manifestes Kubernetes, le code et les résultats sont **les mêmes** ; seuls l'outil qui fournit le cluster et quelques commandes du terminal changent.

| | 🪟 Windows | 🐧 Ubuntu |
|---|---|---|
| Cluster Kubernetes | Kubernetes intégré à **Docker Desktop** (méthode kubeadm, 1 nœud `docker-desktop`) | **minikube** (pilote `docker`, 1 nœud `minikube`) |
| Terminal et scripts | PowerShell, scripts `scripts/*.ps1` | bash, scripts `scripts/*.sh` |
| Images construites localement | Visibles directement par le cluster (même moteur Docker) | minikube a **son propre** moteur Docker : on construit les images **dedans** (`eval $(minikube docker-env)`) |
| Adresse de l'application | `http://localhost:30080` | `http://<IP de minikube>:30080` (`minikube ip`) |
| Python | `python` | `python3` |
| metrics-server (Tâche 8) | Installation + correctif TLS | Un module à activer : `minikube addons enable metrics-server` |

Dans chaque tâche, les commandes sont données **deux fois** : **🪟 Sur Windows (PowerShell)** et **🐧 Sur Ubuntu (bash)**. Quand elles sont strictement identiques, un seul bloc est marqué **🪟 🐧 Windows et Ubuntu**.

> ℹ️ Si vous utilisez **Docker Desktop pour Linux** sur Ubuntu (Kubernetes activé), suivez les explications Windows pour le cluster et l'adresse `localhost:30080`, avec les commandes bash de la partie Ubuntu.

### Architecture

```mermaid
flowchart LR
    U["Navigateur<br/>localhost:30080 (Windows)<br/>IP-minikube:30080 (Ubuntu)"] --> SF
    subgraph K8S["Cluster Kubernetes (Docker Desktop ou minikube) - namespace iris"]
        SF(["Service frontend<br/>NodePort 30080"]) --> F1["pod frontend"] & F2["pod frontend"]
        F1 & F2 --> SB(["Service backend<br/>ClusterIP :5000"])
        SB --> B1["pod backend"] & B2["pod backend"]
        B1 & B2 --> SM(["Service model-service<br/>ClusterIP :8000"])
        SM --> M1["pod model-service"] & M2["pod model-service"]
        B1 & B2 --> SD(["Service db<br/>headless :5432"])
        SD --> D0[("pod db-0<br/>+ PVC pgdata-db-0")]
    end
```

| Conteneur (Atelier 05) | Objet Kubernetes | Copies (pods) | Service | Accessible depuis votre PC |
|---|---|---|---|---|
| **C1** `frontend` | Deployment `frontend` | 2 | `frontend` (**NodePort** 30080) | **oui** : `http://localhost:30080` (🪟) ou `http://<IP minikube>:30080` (🐧) |
| **C2** `backend` | Deployment `backend` | 2 | `backend` (ClusterIP 5000) | non (sauf `kubectl port-forward`) |
| **C3** `model-service` | Deployment `model-service` | 2 (jusqu'à 5 avec l'autoscaling) | `model-service` (ClusterIP 8000) | non |
| **C4** `db` | **StatefulSet** `db` + volume persistant | 1 | `db` (headless 5432) | non |

### De Docker Compose à Kubernetes

| Docker Compose (Atelier 05) | Kubernetes (Atelier 06) | Différence principale |
|---|---|---|
| `compose.yaml` | Plusieurs manifestes YAML + `kustomization.yaml` | Un fichier par composant, assemblés par Kustomize |
| Projet `name: iris-app` | **Namespace** `iris` | Isolation logique dans le cluster |
| Service Compose | **Deployment** (pods) + **Service** (adresse stable) | L'exécution et l'adresse réseau sont deux objets séparés |
| Conteneur | **Pod** (un ou plusieurs conteneurs) | Le pod est la plus petite unité que Kubernetes lance |
| `ports: "8080:80"` | Service de type **NodePort** (30080) | Les autres services restent internes (ClusterIP) |
| `.env` + `environment:` | **Secret** + **ConfigMap** | Configuration stockée dans le cluster, injectée dans les pods |
| Volume nommé `pgdata` | **PersistentVolumeClaim** (PVC) | Le stockage a son propre cycle de vie |
| `healthcheck` | **Sondes** : `startupProbe`, `readinessProbe`, `livenessProbe` | Trois questions distinctes au lieu d'une |
| `depends_on: service_healthy` | **initContainer** + sondes + redémarrages | Kubernetes ne gère pas d'ordre : chaque pod attend ce dont il a besoin |
| `restart: unless-stopped` | Boucle de réconciliation (toujours active) | Un pod supprimé est **recréé**, pas seulement redémarré |
| `docker compose up -d --build backend` | Nouvelle image + **rolling update** | Remplacement progressif, sans coupure, avec retour arrière |
| `docker compose up --scale` | `kubectl scale` et **HorizontalPodAutoscaler** | Mise à l'échelle manuelle ou **automatique** selon le CPU |
| `docker compose down` / `down -v` | `kubectl delete -k k8s` / `kubectl delete namespace iris` | Même logique : conserver ou détruire les données |

### Vocabulaire Kubernetes

| Terme | Définition simple |
|---|---|
| **Cluster** / **nœud** | Le cluster est l'ensemble des machines gérées par Kubernetes ; chaque machine est un nœud. Docker Desktop (🪟) et minikube (🐧) fournissent un cluster d'**un seul nœud** (`docker-desktop` ou `minikube`) |
| **`kubectl`** | L'outil en ligne de commande qui envoie vos demandes à l'API du cluster |
| **Pod** | Un ou plusieurs conteneurs qui partagent la même adresse IP. Un pod est **jetable** : il peut être supprimé et remplacé à tout moment |
| **Deployment** | Décrit combien de pods identiques doivent tourner et avec quelle image ; gère les mises à jour progressives et les retours arrière (via des **ReplicaSets**) |
| **StatefulSet** | Comme un Deployment, mais pour les applications **avec état** (base de données) : nom stable (`db-0`) et volume propre à chaque pod |
| **Service** | Adresse réseau **stable** (nom DNS + IP virtuelle) devant un groupe de pods, avec répartition de charge. Types utilisés : `ClusterIP` (interne), `NodePort` (publié sur le nœud), *headless* (sans IP virtuelle) |
| **Namespace** | Espace de noms qui regroupe et isole les objets d'une application |
| **ConfigMap** / **Secret** | Configuration injectée dans les pods (variables ou fichiers). Le Secret est destiné aux données sensibles : il est **encodé en base64, pas chiffré** par défaut |
| **PVC** | *PersistentVolumeClaim* : demande de stockage persistant, qui survit aux pods |
| **Sondes (probes)** | Tests périodiques : *startup* (« ai-je fini de démarrer ? »), *readiness* (« puis-je recevoir du trafic ? »), *liveness* (« suis-je encore vivant ? ») |
| **initContainer** | Conteneur qui s'exécute **avant** le conteneur principal du pod et doit se terminer avec succès |
| **Job** | Lance un pod qui exécute une tâche **jusqu'au bout** puis s'arrête (tests, migration, entraînement) |
| **HPA** | *HorizontalPodAutoscaler* : ajuste automatiquement le nombre de pods selon une métrique (ici le CPU) |
| **Kustomize** | Outil intégré à `kubectl` (`kubectl apply -k`) qui assemble les manifestes, génère Secrets et ConfigMaps et centralise les versions d'images |
| **Manifeste** | Fichier YAML qui décrit un objet Kubernetes (`apiVersion`, `kind`, `metadata`, `spec`) |

### Déroulement d'une prédiction

```mermaid
sequenceDiagram
    participant N as Navigateur
    participant F as pod frontend
    participant B as pod backend
    participant M as pod model-service
    participant D as pod db-0
    N->>F: POST :30080/api/predict (Service frontend choisit un pod)
    F->>B: proxy vers http://backend:5000 (Service backend choisit un pod)
    B->>B: valider les 4 mesures
    B->>M: POST http://model-service:8000/predict (Service choisit un pod)
    M-->>B: espèce + probabilités
    B->>D: INSERT dans predictions (via le Service db)
    D-->>B: ok
    B-->>F: 201 + résultat
    F-->>N: résultat et historique mis à jour
```

À chaque saut, c'est un **Service** qui choisit le pod destinataire : les pods peuvent être remplacés, déplacés ou multipliés sans que les autres composants le sachent.

### Objectifs pédagogiques

1. Activer un cluster Kubernetes local et utiliser `kubectl` (lister, décrire, journaux, exécuter une commande dans un pod).
2. Comprendre le pod, et pourquoi on le crée presque toujours via un **Deployment** ou un **StatefulSet**.
3. Décrire l'application en manifestes : Deployments, StatefulSet, Services, ConfigMaps, Secret, PVC, assemblés par Kustomize.
4. Configurer les **sondes**, un **initContainer** et des **ressources** (requests/limits).
5. Observer l'**automatisation** : auto-guérison, persistance, répartition de charge, mise à l'échelle.
6. Mettre à jour un modèle **sans coupure** (rolling update), détecter une mauvaise version et **revenir en arrière**.
7. Lancer des tests automatiques dans le cluster (**Job**) et mettre en place l'**autoscaling** (HPA).

### Base technique

| Composant | Version / remarque |
|---|---|
| Kubernetes | 🪟 Celui de Docker Desktop (1.30 ou plus récent), méthode **kubeadm**, 1 nœud · 🐧 **minikube** récent, pilote `docker`, 1 nœud |
| `kubectl` | 🪟 Installé avec Docker Desktop · 🐧 Installé à la Tâche 1. Kustomize v5 intégré (`kubectl apply -k`) |
| Docker | 🪟 Docker Desktop · 🐧 Docker Engine (paquet officiel Docker pour Ubuntu) |
| Images de l'application | Construites localement : `iris-frontend:1.0`, `iris-backend:1.0`, `iris-model:1.0` et `iris-model:2.0` (🐧 dans le moteur Docker de minikube) |
| Base de données | `postgres:16-alpine` (téléchargée depuis Docker Hub) |
| Code applicatif | Celui de l'Atelier 05, avec trois petites évolutions (Tâche 2) |
| metrics-server | 🪟 Composant officiel `kubernetes-sigs/metrics-server`, installé à la Tâche 8 · 🐧 module (addon) de minikube |

> ⚠️ Comme à l'Atelier 05, les mots de passe sont des valeurs d'exemple pour un **environnement local d'apprentissage**. En production, les Secrets doivent être chiffrés (chiffrement au repos, gestionnaire de secrets externe) et leur accès restreint.

### Livrables

- Un dossier `mlops-k8s-lab` avec `app/`, `k8s/`, `scripts/` et `tests/`.
- Une application déployée dans le namespace `iris`, tous les pods `Running` et `READY`, utilisable sur `http://localhost:30080` (🪟) ou `http://<IP minikube>:30080` (🐧).
- `smoke_test.py` qui passe depuis votre PC **et** dans le cluster (Job).
- Les scénarios d'automatisation réalisés : auto-guérison, persistance, mise à l'échelle, mise à jour 1.0 → 2.0, retour arrière, autoscaling.
- Réponses au QCM, aux questions de réflexion et exercice final.

### Arborescence finale

```text
mlops-k8s-lab/
├── .gitignore
├── app/                              # code de l'Atelier 05 (3 évolutions, Tâche 2)
│   ├── frontend/    Dockerfile  index.html
│   ├── backend/     Dockerfile  .dockerignore  requirements.txt  app.py  models.py  validation.py  tests/
│   └── model-service/  Dockerfile (multi-étapes)  .dockerignore  requirements.txt  train.py  app/
├── k8s/
│   ├── 00-namespace.yaml
│   ├── 10-db.yaml                    # Service headless + StatefulSet + PVC
│   ├── 20-model-service.yaml         # Deployment + Service
│   ├── 30-backend.yaml               # Deployment (+ initContainer) + Service
│   ├── 40-frontend.yaml              # Deployment + Service NodePort
│   ├── kustomization.yaml            # assemble tout, génère Secret et ConfigMaps
│   ├── secret.env.example            # modèle commité
│   ├── secret.env                    # vos secrets locaux (non commité)
│   ├── config/nginx.conf             # configuration nginx (ConfigMap)
│   └── extras/
│       ├── smoke-test-job.yaml       # Job de test dans le cluster
│       ├── hpa-model-service.yaml    # autoscaling
│       └── metrics-server-insecure-tls.json
├── scripts/                          # automatisation : .ps1 (Windows) et .sh (Linux/macOS)
│   ├── build-images.ps1 / .sh
│   ├── deploy.ps1 / .sh
│   ├── status.ps1 / .sh
│   ├── smoke-test-in-cluster.ps1 / .sh
│   └── teardown.ps1 / .sh
└── tests/
    ├── smoke_test.py
    └── load_test.py
```

> ℹ️ **ZIP compagnon :** tous les fichiers sont fournis dans leur **version finale**, sauf `k8s/secret.env` (que vous créez à partir de `secret.env.example`). Aucun `model.pkl` n'est nécessaire : le modèle est entraîné pendant la construction de l'image.

---

## Tâche 1. Activer Kubernetes et découvrir les pods

### Objectif

Obtenir un cluster Kubernetes local (Docker Desktop sous Windows, minikube sous Ubuntu), vérifier `kubectl`, puis créer, observer et supprimer un premier pod à la main.

### Explication du concept

**minikube** (Ubuntu) crée un cluster Kubernetes complet **dans un conteneur Docker** de votre machine ; Docker Desktop (Windows) le crée dans sa machine virtuelle. Dans les deux cas, vous obtenez un cluster d'un nœud, et `kubectl` est configuré automatiquement (un **contexte** est ajouté dans `~/.kube/config`).

Un cluster Kubernetes a deux parties : le **plan de contrôle** (l'API, qui stocke l'état voulu, et les contrôleurs, qui agissent pour l'atteindre) et les **nœuds**, qui exécutent les conteneurs. `kubectl` ne lance rien lui-même : il envoie une description à l'API, et ce sont les contrôleurs qui créent les pods.

Le **pod** est l'unité de base : un ou plusieurs conteneurs qui partagent une adresse IP. Un pod créé seul (« pod nu ») n'est surveillé par personne : s'il est supprimé, il disparaît. C'est pourquoi, à partir de la Tâche 4, on ne crée plus jamais de pod directement mais des **Deployments** et **StatefulSets**, qui recréent leurs pods.

### Instructions pas à pas

1. Obtenir le cluster :
   - **🪟 Sur Windows :** dans Docker Desktop, **Settings → Kubernetes → Enable Kubernetes**. Si une méthode de provisionnement est proposée, choisissez **kubeadm** (un seul nœud). Cliquez sur **Apply & restart** et attendez l'icône verte « Kubernetes running » (quelques minutes la première fois). Vérifiez aussi **Settings → Resources** : au moins 4 Go de mémoire.
   - **🐧 Sur Ubuntu :** installer Docker Engine s'il est absent (procédure officielle : <https://docs.docker.com/engine/install/ubuntu/>), autoriser votre utilisateur à utiliser Docker, installer `kubectl` et `minikube`, puis démarrer le cluster (voir les commandes).
2. Vérifier `kubectl`, le contexte et le nœud.
3. Créer un pod `hello` à la main, l'observer, lire ses journaux, exécuter une commande dedans.
4. Supprimer le pod et constater qu'il n'est **pas** recréé.

### Commandes

**🐧 Sur Ubuntu (bash) — installation et démarrage du cluster** (à faire une seule fois ; Windows n'a rien à installer de plus que Docker Desktop) :

```bash
# Docker Engine doit répondre (sinon : procédure officielle Docker pour Ubuntu)
docker version

# Utiliser Docker sans sudo (puis fermer/rouvrir la session, ou newgrp)
sudo usermod -aG docker "$USER"
newgrp docker

# kubectl
curl -LO "https://dl.k8s.io/release/$(curl -Ls https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl
rm kubectl

# minikube
curl -LO https://github.com/kubernetes/minikube/releases/latest/download/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube
rm minikube-linux-amd64

# Démarrer le cluster (2 CPU, 4 Go de mémoire)
minikube start --driver=docker --cpus=2 --memory=4096
minikube status
```

(Sur un PC ARM, remplacez `amd64` par `arm64`.)

**🪟 Sur Windows (PowerShell) :**

```powershell
kubectl version
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A

# Un premier pod "nu"
kubectl run hello --image=nginx:1.27-alpine --port=80
kubectl get pods -o wide
kubectl describe pod hello
kubectl logs hello
kubectl exec hello -- nginx -v
kubectl exec hello -- wget -qO- http://127.0.0.1 | Select-String "Welcome"

# Le supprimer : personne ne le recrée
kubectl delete pod hello
kubectl get pods
```

**🐧 Sur Ubuntu (bash) :**

```bash
kubectl version
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A

# Un premier pod "nu"
kubectl run hello --image=nginx:1.27-alpine --port=80
kubectl get pods -o wide
kubectl describe pod hello
kubectl logs hello
kubectl exec hello -- nginx -v
kubectl exec hello -- wget -qO- http://127.0.0.1 | grep Welcome

# Le supprimer : personne ne le recrée
kubectl delete pod hello
kubectl get pods
```

### Résultats attendus

- `kubectl version` affiche une version client et une version serveur (`Server Version: v1.3x.x`).
- 🐧 `minikube start` se termine par `Done! kubectl is now configured to use "minikube" cluster` ; `minikube status` affiche `host: Running`, `kubelet: Running`, `apiserver: Running`.
- Le contexte courant est `docker-desktop` (🪟) ou `minikube` (🐧) ; `kubectl get nodes` affiche un nœud du même nom en `Ready`.
- `kubectl get pods -A` liste les pods système (`coredns`, `etcd`, `kube-apiserver`…) dans le namespace `kube-system` (🐧 plus `storage-provisioner`).
- Le pod `hello` passe de `ContainerCreating` à `Running`, `READY 1/1`, avec une adresse IP privée (🪟 `10.1.x.x`, 🐧 `10.244.x.x`).
- La section `Events` de `describe` montre les étapes : `Scheduled`, `Pulling`, `Pulled`, `Created`, `Started`.
- Après `kubectl delete pod hello`, `kubectl get pods` affiche `No resources found in default namespace.`

### Pourquoi est-ce important ?

`get`, `describe`, `logs` et `exec` sont les quatre commandes que vous utiliserez en permanence. La section `Events` de `describe` est le **premier endroit à lire** quand un pod ne démarre pas. Et voir un pod nu disparaître sans être remplacé fait comprendre l'intérêt des contrôleurs.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `Unable to connect to the server` / `connection refused` | Cluster pas démarré | 🪟 Attendez « Kubernetes running » dans Docker Desktop · 🐧 `minikube start` (le cluster s'arrête quand le PC redémarre) |
| `kubectl` introuvable | 🪟 PATH non mis à jour · 🐧 installation non faite | 🪟 Redémarrez le terminal (ou VS Code) · 🐧 refaites l'installation de `kubectl`, ou utilisez `minikube kubectl --` à la place de `kubectl` |
| Contexte inattendu | Autre cluster configuré | 🪟 `kubectl config use-context docker-desktop` · 🐧 `kubectl config use-context minikube` |
| 🪟 « Kubernetes is starting » qui ne finit jamais | Ressources insuffisantes | Docker Desktop → Settings → Resources : au moins 4 Go de RAM ; sinon **Reset Kubernetes Cluster** |
| 🐧 `permission denied while trying to connect to the Docker daemon socket` | Utilisateur absent du groupe `docker` | `sudo usermod -aG docker $USER`, puis fermez et rouvrez la session |
| 🐧 `minikube start` : `Exiting due to RSRC_INSUFFICIENT_SYS_MEMORY` ou `MK_USAGE` | Pas assez de mémoire / CPU | Fermez des applications ; au minimum `--memory=3072` ; `minikube delete` puis `minikube start …` |
| 🐧 `minikube start` : `The "docker" driver should not be used with root privileges` | Lancé avec `sudo` | Lancez `minikube` **sans** `sudo` |
| Pod `hello` en `ImagePullBackOff` | Pas d'accès à Docker Hub | Vérifiez la connexion Internet / le proxy |

---

## Tâche 2. Préparer le projet et construire les images

### Objectif

Créer le dossier du projet à partir du code de l'Atelier 05, appliquer trois petites évolutions, et construire les quatre images utilisées par le cluster.

### Explication du concept

Kubernetes n'exécute pas de code source : il exécute des **images**. Le cluster doit trouver ces images **dans son propre moteur de conteneurs**, avec un **tag précis** (`1.0`, jamais `latest`) et `imagePullPolicy: IfNotPresent` :

- **🪟 Windows (Docker Desktop, kubeadm) :** le cluster utilise le **même moteur Docker** que votre PC ; une image construite avec `docker build` est directement disponible pour les pods.
- **🐧 Ubuntu (minikube) :** minikube a **son propre** moteur Docker, séparé de celui de votre PC. La commande `eval $(minikube docker-env)` fait pointer le client `docker` **de ce terminal** vers le moteur de minikube : les images sont alors construites directement dans le cluster. Elle est à refaire dans chaque nouveau terminal (le script `build-images.sh` la lance lui-même s'il détecte minikube).

Le code reprend celui de l'Atelier 05, avec trois évolutions :

| Évolution | Fichier | Pourquoi |
|---|---|---|
| Entraînement **dans** l'image (Dockerfile multi-étapes) et `train.py` paramétrable (`--model`, `--version`) | `app/model-service/Dockerfile`, `train.py` | Plus de `model.pkl` à copier depuis votre PC : le modèle est toujours entraîné avec les versions exactes de l'image. On produit facilement deux versions du modèle (1.0 et 2.0) pour la Tâche 8 |
| `/health` du modèle et `/api/live` du backend renvoient le **nom du pod** (et la version du modèle) | `app/model-service/app/main.py`, `app/backend/app.py` | Voir quel pod a répondu (répartition de charge) et quelle version tourne (mise à jour) |
| L'image du front-end ne contient plus `nginx.conf` | `app/frontend/Dockerfile` | La configuration nginx est fournie par le cluster (**ConfigMap**, Tâche 6) : on la modifie sans reconstruire l'image |

Le service modèle utilise un **build multi-étapes** : l'étape `base` installe les dépendances, l'étape `train` entraîne le modèle, l'étape finale `runtime` ne garde que l'API et le dossier `model/` produit par l'étape `train`. Les arguments `MODEL_KIND` et `MODEL_VERSION` choisissent le modèle à entraîner.

### Instructions pas à pas

1. Créer le dossier `mlops-k8s-lab` et ses sous-dossiers, puis y copier les trois services de l'Atelier 05 (sans `venv`, sans `model/`).
2. Remplacer `app/model-service/train.py` et `app/model-service/Dockerfile`, compléter `.dockerignore`.
3. Modifier `/health` (service modèle) et `/api/live` (backend).
4. Simplifier `app/frontend/Dockerfile` et supprimer `app/frontend/nginx.conf`.
5. Construire les quatre images (script `build-images.ps1`).

### Commandes

**🪟 Sur Windows (PowerShell) :**

```powershell
cd ..
mkdir mlops-k8s-lab
cd mlops-k8s-lab
code .
mkdir app, k8s, k8s\config, k8s\extras, scripts, tests

robocopy ..\mlops-compose-lab\frontend app\frontend /E
robocopy ..\mlops-compose-lab\backend app\backend /E /XD venv .venv __pycache__ .pytest_cache
robocopy ..\mlops-compose-lab\model-service app\model-service /E /XD venv .venv __pycache__ model
Copy-Item ..\mlops-compose-lab\tests\smoke_test.py tests\
Remove-Item app\frontend\nginx.conf
```

(`robocopy` renvoie un code de sortie entre 0 et 7 en cas de succès : ce n'est pas une erreur.)

**🐧 Sur Ubuntu (bash) :**

```bash
cd ..
mkdir -p mlops-k8s-lab/{app,k8s/config,k8s/extras,scripts,tests}
cd mlops-k8s-lab
code .

rsync -a ../mlops-compose-lab/frontend/ app/frontend/
rsync -a --exclude venv --exclude .venv --exclude __pycache__ --exclude .pytest_cache ../mlops-compose-lab/backend/ app/backend/
rsync -a --exclude venv --exclude .venv --exclude __pycache__ --exclude model ../mlops-compose-lab/model-service/ app/model-service/
cp ../mlops-compose-lab/tests/smoke_test.py tests/
rm app/frontend/nginx.conf
```

(Si `rsync` est absent : `sudo apt install rsync`.)

`app/model-service/train.py` (remplace l'ancien) :

```python
"""Train a classifier on the Iris dataset and save it as model/model.pkl.

Usage:
    python train.py                              # RandomForest, version 1.0
    python train.py --model logreg --version 2.0 # LogisticRegression, version 2.0

In Atelier 06 this script is run INSIDE the Docker build (multi-stage Dockerfile),
so the model is always trained with the exact library versions of the image.
"""
import argparse
import json
import platform
from pathlib import Path

import joblib
import sklearn
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split

MODEL_DIR = Path("model")
MODELS = {
    "rf": lambda: RandomForestClassifier(n_estimators=100, random_state=42),
    "logreg": lambda: LogisticRegression(max_iter=1000, random_state=42),
}


def main():
    parser = argparse.ArgumentParser(description="Train the Iris classifier")
    parser.add_argument("--model", choices=sorted(MODELS), default="rf")
    parser.add_argument("--version", default="1.0")
    args = parser.parse_args()

    iris = load_iris()
    X_train, X_test, y_train, y_test = train_test_split(
        iris.data, iris.target, test_size=0.2, random_state=42, stratify=iris.target
    )

    model = MODELS[args.model]()
    model.fit(X_train, y_train)

    accuracy = accuracy_score(y_test, model.predict(X_test))
    print(f"Model: {type(model).__name__} | version {args.version}")
    print(f"Train size: {len(X_train)} | Test size: {len(X_test)}")
    print(f"Test accuracy: {accuracy:.3f}")

    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_DIR / "model.pkl")

    metadata = {
        "model_type": type(model).__name__,
        "model_version": args.version,
        "dataset": "iris",
        "classes": [str(c) for c in iris.target_names],
        "features": ["sepal_length", "sepal_width", "petal_length", "petal_width"],
        "test_accuracy": round(float(accuracy), 4),
        "sklearn_version": sklearn.__version__,
        "python_version": platform.python_version(),
    }
    (MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"Saved: {MODEL_DIR / 'model.pkl'} and {MODEL_DIR / 'metadata.json'}")


if __name__ == "__main__":
    main()
```

`app/model-service/Dockerfile` (remplace l'ancien) :

```dockerfile
# Multi-stage build: the model is trained DURING the build, with the exact
# library versions of the image (no model.pkl to copy from your PC).
#
#   docker build -t iris-model:1.0 .
#   docker build --build-arg MODEL_KIND=logreg --build-arg MODEL_VERSION=2.0 -t iris-model:2.0 .

# ---- Stage 1: common base (Python + dependencies) ----
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# ---- Stage 2: training ----
FROM base AS train

ARG MODEL_KIND=rf
ARG MODEL_VERSION=1.0

COPY train.py .
RUN python train.py --model "${MODEL_KIND}" --version "${MODEL_VERSION}"

# ---- Stage 3: runtime image (API + trained model only) ----
FROM base AS runtime

COPY app ./app
COPY --from=train /app/model ./model

RUN useradd --create-home --uid 10001 appuser
USER 10001

EXPOSE 8000

# Used by Docker / Compose only. Kubernetes ignores HEALTHCHECK and uses probes.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

`app/model-service/.dockerignore` :

```text
.git
.gitignore
venv/
.venv/
__pycache__/
*.pyc
.pytest_cache/
*.md
# The model is trained inside the build: never copy a local model/ folder
model/
```

Dans `app/model-service/app/main.py`, ajoutez `import socket` en haut du fichier, puis remplacez la route `/health` par :

```python
@app.get("/health")
def health():
    return {"status": "ok", "model": metadata["model_type"],
            "model_version": metadata.get("model_version", "1.0"),
            "test_accuracy": metadata["test_accuracy"],
            "sklearn_version": metadata["sklearn_version"],
            "pod": socket.gethostname()}
```

Dans `app/backend/app.py`, ajoutez `import socket` en haut du fichier, puis remplacez la route `/api/live` par :

```python
    @app.get("/api/live")
    def live():
        """Liveness: the process answers. Used by the Kubernetes probes.
        `pod` shows which replica answered (load balancing demo)."""
        return jsonify(status="alive", pod=socket.gethostname())
```

`app/frontend/Dockerfile` (remplace l'ancien) :

```dockerfile
FROM nginx:1.27-alpine

# Only the static page is baked into the image.
# The nginx configuration (reverse proxy /api -> backend) is injected by
# Kubernetes from a ConfigMap (k8s/config/nginx.conf), so it can change
# without rebuilding the image.
COPY index.html /usr/share/nginx/html/index.html

EXPOSE 80
```

Les autres fichiers de `app/` (backend complet, `index.html`, `requirements.txt`) sont **inchangés** par rapport à l'Atelier 05.

`.gitignore` à la racine :

```text
# Secrets of the cluster (copy k8s/secret.env.example)
k8s/secret.env
.env
venv/
.venv/
__pycache__/
*.pyc
.pytest_cache/
# The model is trained inside the Docker build
app/model-service/model/
```

Script de construction des images :

**🪟 Sur Windows** — `scripts/build-images.ps1` :

```powershell
<#
.SYNOPSIS
  Build the 4 Docker images of the lab.
.EXAMPLE
  .\scripts\build-images.ps1
#>
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)   # run from the mlops-k8s-lab folder
try {
    function Invoke-Step([string]$Title, [scriptblock]$Command) {
        Write-Host "==> $Title" -ForegroundColor Cyan
        & $Command
        if ($LASTEXITCODE -ne 0) { throw "Step failed: $Title (exit code $LASTEXITCODE)" }
    }

    Invoke-Step "iris-frontend:1.0" { docker build -t iris-frontend:1.0 app/frontend }
    Invoke-Step "iris-backend:1.0" { docker build -t iris-backend:1.0 app/backend }
    Invoke-Step "iris-model:1.0 (RandomForest)" { docker build -t iris-model:1.0 app/model-service }
    Invoke-Step "iris-model:2.0 (LogisticRegression)" {
        docker build --build-arg MODEL_KIND=logreg --build-arg MODEL_VERSION=2.0 -t iris-model:2.0 app/model-service
    }

    docker images --filter "reference=iris-*"
    Write-Host "Images ready. With kind: kind load docker-image <image>. With minikube: minikube image load <image>." -ForegroundColor Green
}
finally { Pop-Location }
```

**🐧 Sur Ubuntu** — `scripts/build-images.sh` :

```bash
#!/usr/bin/env bash
# Build the 4 Docker images of the lab.   Usage: ./scripts/build-images.sh
set -euo pipefail
cd "$(dirname "$0")/.."            # run from the mlops-k8s-lab folder

# With minikube, the cluster has its OWN Docker engine: build the images inside it
# (same effect as running: eval $(minikube docker-env) before the script)
if [ "$(kubectl config current-context 2>/dev/null)" = "minikube" ] && [ -z "${MINIKUBE_ACTIVE_DOCKERD:-}" ]; then
  echo "==> minikube detected: building inside the minikube Docker engine"
  eval "$(minikube docker-env)"
fi

echo "==> iris-frontend:1.0";  docker build -t iris-frontend:1.0 app/frontend
echo "==> iris-backend:1.0";   docker build -t iris-backend:1.0 app/backend
echo "==> iris-model:1.0 (RandomForest)"
docker build -t iris-model:1.0 app/model-service
echo "==> iris-model:2.0 (LogisticRegression)"
docker build --build-arg MODEL_KIND=logreg --build-arg MODEL_VERSION=2.0 -t iris-model:2.0 app/model-service

docker images --filter "reference=iris-*"
echo "Images ready. With kind instead of minikube: kind load docker-image <image>."
```

Construire les images :

**🪟 Sur Windows (PowerShell) :**

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\build-images.ps1
docker images --filter "reference=iris-*"
docker run --rm iris-model:2.0 cat model/metadata.json
```

(`Set-ExecutionPolicy -Scope Process …` autorise les scripts `.ps1` **pour ce terminal seulement** ; à refaire dans chaque nouveau terminal PowerShell.)

**🐧 Sur Ubuntu (bash) :**

```bash
chmod +x scripts/*.sh
eval $(minikube docker-env)        # le client docker de CE terminal parle au moteur de minikube
./scripts/build-images.sh
docker images --filter "reference=iris-*"
docker run --rm iris-model:2.0 cat model/metadata.json
```

(Pour revenir au moteur Docker de votre PC dans ce terminal : `eval $(minikube docker-env -u)`.)

### Résultats attendus

- Pendant le build du modèle, l'étape `train` affiche `Model: RandomForestClassifier | version 1.0` et `Test accuracy: 0.900`, puis, pour la version 2.0, `Model: LogisticRegression | version 2.0` et `Test accuracy: 0.967`.
- Le deuxième build du modèle est rapide : l'étape `base` (installation de scikit-learn) vient du **cache**.
- `docker images` liste `iris-frontend:1.0`, `iris-backend:1.0`, `iris-model:1.0` et `iris-model:2.0` (🐧 dans le moteur de minikube : la liste contient aussi les images internes de Kubernetes, `registry.k8s.io/…`).
- 🐧 Le script affiche `==> minikube detected: building inside the minikube Docker engine` si vous avez oublié `eval $(minikube docker-env)`.
- `metadata.json` de l'image 2.0 contient `"model_type": "LogisticRegression"` et `"model_version": "2.0"`.

### Pourquoi est-ce important ?

Entraîner le modèle **dans** le build rend l'image reproductible : plus de `model.pkl` oublié, ni d'écart de versions entre votre PC et l'image (problème signalé à l'Atelier 05). Et des **tags explicites** (`1.0`, `2.0`) sont indispensables pour savoir exactement ce qui tourne et pour revenir en arrière.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| 🪟 `running scripts is disabled on this system` | Politique d'exécution PowerShell | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` |
| 🐧 `Permission denied` en lançant `./scripts/…sh` | Script non exécutable | `chmod +x scripts/*.sh` |
| 🐧 `bash: ./scripts/build-images.sh: /usr/bin/env: 'bash\r'` | Fins de ligne Windows (fichier édité sous Windows) | `sed -i 's/\r$//' scripts/*.sh` |
| 🐧 Les images n'apparaissent pas dans `docker images` | Terminal pointant vers le moteur Docker du PC | `eval $(minikube docker-env)`, puis relancez `docker images` |
| `robocopy` / `rsync` : dossier source introuvable | Atelier 05 ailleurs | Adaptez le chemin `../mlops-compose-lab`, ou utilisez le ZIP compagnon |
| Build du modèle : `train.py: error: argument --model: invalid choice` | Mauvaise valeur de `MODEL_KIND` | Valeurs possibles : `rf` ou `logreg` |
| `OptimizeWarning: Unknown solver options` pendant le build 2.0 | Avertissement de SciPy, sans conséquence | Ignorez-le : le modèle est bien entraîné |
| `COPY --from=train /app/model ./model: not found` | Étape `train` modifiée ou `WORKDIR` différent | Recopiez le Dockerfile en entier |

---

## Tâche 3. Créer le namespace, le Secret et les ConfigMaps

### Objectif

Créer l'espace de noms `iris`, générer le Secret de la base de données et les ConfigMaps avec Kustomize, et comprendre ce que contient réellement un Secret.

### Explication du concept

- Le **namespace** `iris` regroupe tous les objets de l'application, comme le projet `iris-app` de Compose. Toutes les commandes utiliseront `-n iris`.
- Le **Secret** `postgres-secret` remplace le fichier `.env` : il est **stocké dans le cluster** et injecté dans les pods. Il est généré à partir de `k8s/secret.env` (non commité), exactement comme `.env` à partir de `.env.example`.
- Les **ConfigMaps** contiennent la configuration non sensible : `backend-config` (l'URL du service modèle) et `frontend-nginx` (le fichier `nginx.conf`).
- **Kustomize** (`kubectl apply -k`) lit `kustomization.yaml` : il assemble les manifestes listés dans `resources`, **génère** les Secrets et ConfigMaps, impose le namespace et les versions d'images. Il ajoute aussi un **suffixe de hachage** au nom des objets générés (`postgres-secret-7m2bk9…`) : si leur contenu change, le nom change, et les pods qui les utilisent sont **redémarrés automatiquement** avec la nouvelle configuration.
- `kubectl apply` est **déclaratif et idempotent** : on peut le relancer autant de fois qu'on veut ; il ne modifie que ce qui a changé.

Le namespace est créé **à part** (il n'est pas dans `resources`) : ainsi `kubectl delete -k k8s` supprime l'application mais pas le namespace ni le volume de la base (Tâche 8).

### Instructions pas à pas

1. Créer `k8s/00-namespace.yaml` et l'appliquer.
2. Créer `k8s/secret.env.example`, puis le copier en `k8s/secret.env`.
3. Créer `k8s/config/nginx.conf` (utilisé à la Tâche 6).
4. Créer `k8s/kustomization.yaml` **version de départ** : les manifestes de `resources` sont en commentaire ; vous les activerez au fil des tâches.
5. Appliquer avec Kustomize, puis inspecter le Secret.

### Commandes

`k8s/00-namespace.yaml` :

```yaml
# A namespace isolates all the objects of the application (like a Compose project).
apiVersion: v1
kind: Namespace
metadata:
  name: iris
```

`k8s/secret.env.example` (commité) :

```text
POSTGRES_USER=iris
POSTGRES_PASSWORD=change_me_please
POSTGRES_DB=irisdb
```

`k8s/config/nginx.conf` :

```nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    # Used by the Kubernetes probes of the frontend pods
    location = /healthz {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    # Static front-end
    location / {
        try_files $uri $uri/ =404;
    }

    # Reverse proxy: /api/* is forwarded to the "backend" Kubernetes Service.
    # A Service has a STABLE virtual IP (ClusterIP): it does not change when the
    # backend pods are recreated, so resolving the name once at startup is fine.
    location /api/ {
        proxy_pass http://backend:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
    }
}
```

`k8s/kustomization.yaml` (**version de départ**, complétée aux Tâches 4, 5 et 6) :

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: iris

labels:
  - pairs:
      app.kubernetes.io/part-of: iris-app
    includeSelectors: false

resources: []
  # - 10-db.yaml              (Tâche 4)
  # - 20-model-service.yaml   (Tâche 5)
  # - 30-backend.yaml         (Tâche 5)
  # - 40-frontend.yaml        (Tâche 6)

secretGenerator:
  - name: postgres-secret
    envs:
      - secret.env

configMapGenerator:
  - name: backend-config
    literals:
      - MODEL_SERVICE_URL=http://model-service:8000
  - name: frontend-nginx
    files:
      - default.conf=config/nginx.conf

images:
  - name: iris-frontend
    newTag: "1.0"
  - name: iris-backend
    newTag: "1.0"
  - name: iris-model
    newTag: "1.0"
```

**🪟 Sur Windows (PowerShell) :**

```powershell
kubectl apply -f k8s/00-namespace.yaml
kubectl get namespaces

Copy-Item k8s\secret.env.example k8s\secret.env
kubectl kustomize k8s          # affiche ce qui VA être appliqué, sans rien changer
kubectl apply -k k8s
kubectl -n iris get secrets,configmaps

# Un Secret est encodé en base64, PAS chiffré :
$name = kubectl -n iris get secrets -o name | Where-Object { $_ -like "*postgres-secret*" }
kubectl -n iris get $name -o jsonpath="{.data.POSTGRES_USER}"
$b64 = kubectl -n iris get $name -o jsonpath="{.data.POSTGRES_USER}"
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b64))
```

**🐧 Sur Ubuntu (bash) :**

```bash
kubectl apply -f k8s/00-namespace.yaml
kubectl get namespaces

cp k8s/secret.env.example k8s/secret.env
kubectl kustomize k8s          # affiche ce qui VA être appliqué, sans rien changer
kubectl apply -k k8s
kubectl -n iris get secrets,configmaps

# Un Secret est encodé en base64, PAS chiffré :
name=$(kubectl -n iris get secrets -o name | grep postgres-secret)
kubectl -n iris get "$name" -o jsonpath='{.data.POSTGRES_USER}'; echo
kubectl -n iris get "$name" -o jsonpath='{.data.POSTGRES_USER}' | base64 -d; echo
```

Ouvrez ensuite `k8s/secret.env` dans VS Code pour changer le mot de passe (🪟 `code k8s\secret.env`, 🐧 `code k8s/secret.env`).

> ⚠️ Changez le mot de passe dans `k8s/secret.env` avant de continuer, en n'utilisant que des **lettres, chiffres et `_`** : il est inséré tel quel dans l'URL de connexion du backend, où `@`, `:` ou `/` casseraient l'adresse.

### Résultats attendus

- `namespace/iris created`, puis `iris   Active` dans la liste des namespaces.
- `kubectl kustomize k8s` affiche trois objets : un `Secret` et deux `ConfigMap`, tous avec `namespace: iris` et un nom suffixé (`postgres-secret-xxxxxxxxxx`).
- `kubectl apply -k k8s` : `configmap/backend-config-… created`, `configmap/frontend-nginx-… created`, `secret/postgres-secret-… created`.
- La valeur brute est illisible (`aXJpcw==`), mais se décode immédiatement en `iris` : quiconque peut lire le Secret peut lire le mot de passe.
- Relancer `kubectl apply -k k8s` affiche `unchanged` pour chaque objet.

### Pourquoi est-ce important ?

Séparer la configuration (ConfigMap, Secret) de l'image permet de déployer **la même image** dans plusieurs environnements (test, production) avec des réglages différents. Comprendre que base64 n'est pas du chiffrement évite une erreur de sécurité classique.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `evalsymlink failure on '…/secret.env'` ou `no such file or directory` | `k8s/secret.env` absent | 🪟 `Copy-Item k8s\secret.env.example k8s\secret.env` · 🐧 `cp k8s/secret.env.example k8s/secret.env` |
| `namespaces "iris" not found` | Namespace non créé | `kubectl apply -f k8s/00-namespace.yaml` |
| `error: … kustomization.yaml … mapping values are not allowed` | Indentation YAML | Espaces uniquement ; respectez le décalage de `- pairs:` |
| `unknown field "labels"` | `kubectl` trop ancien (Kustomize < 5) | 🪟 Mettez à jour Docker Desktop · 🐧 réinstallez `kubectl` (Tâche 1) |
| `.env.txt` / `secret.env.txt` | Extension ajoutée par l'éditeur | Nom exact : `secret.env` |

---

## Tâche 4. Déployer la base de données (StatefulSet et volume persistant)

### Objectif

Déployer PostgreSQL avec un **StatefulSet**, un **volume persistant** et un **Service headless**, puis l'inspecter.

### Explication du concept

Une base de données a un **état** (ses fichiers). Le **StatefulSet** garantit au pod un **nom stable** (`db-0`, et non un nom aléatoire) et lui associe **son propre volume** grâce à `volumeClaimTemplates` : Kubernetes crée la PVC `pgdata-db-0`, qui **survit** à la suppression du pod, comme le volume `pgdata` de Compose.

Le Service `db` est **headless** (`clusterIP: None`) : il n'a pas d'IP virtuelle, son nom DNS renvoie directement l'adresse du pod **prêt**. Le backend continuera d'utiliser l'hôte `db`, comme dans l'Atelier 05.

Les variables `POSTGRES_USER`, `POSTGRES_PASSWORD` et `POSTGRES_DB` viennent du Secret (`envFrom.secretRef`). Deux **sondes** utilisent `pg_isready` :

- `readinessProbe` : tant qu'elle échoue, le pod ne reçoit **aucun trafic** (il n'est pas dans le Service) ;
- `livenessProbe` : si elle échoue plusieurs fois de suite, Kubernetes **redémarre** le conteneur.

Enfin, `resources` déclare ce que le pod **réserve** (`requests`, utilisé pour le placer sur un nœud) et ce qu'il ne peut **pas dépasser** (`limits` : au-delà de la limite mémoire, le conteneur est tué, `OOMKilled`).

### Instructions pas à pas

1. Créer `k8s/10-db.yaml`.
2. Dans `kustomization.yaml`, remplacer `resources: []` par `resources:` et décommenter `- 10-db.yaml`.
3. Appliquer, suivre le démarrage du pod, vérifier la PVC.
4. Lire les journaux et interroger PostgreSQL depuis le pod.

### Commandes

`k8s/10-db.yaml` :

```yaml
# C4 - PostgreSQL: a StatefulSet (stable identity + its own persistent volume)
# exposed by a "headless" Service (clusterIP: None) named "db".
apiVersion: v1
kind: Service
metadata:
  name: db
  labels:
    app: db
spec:
  clusterIP: None
  selector:
    app: db
  ports:
    - name: postgres
      port: 5432
      targetPort: postgres
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: db
  labels:
    app: db
spec:
  serviceName: db
  replicas: 1
  selector:
    matchLabels:
      app: db
  template:
    metadata:
      labels:
        app: db
    spec:
      containers:
        - name: postgres
          image: postgres:16-alpine
          ports:
            - name: postgres
              containerPort: 5432
          envFrom:
            - secretRef:
                name: postgres-secret        # POSTGRES_USER / _PASSWORD / _DB
          env:
            - name: PGDATA                   # sub-folder: avoids the "lost+found" problem on some volumes
              value: /var/lib/postgresql/data/pgdata
          volumeMounts:
            - name: pgdata
              mountPath: /var/lib/postgresql/data
          readinessProbe:                    # "can I receive traffic?"
            exec:
              command: ["sh", "-c", "pg_isready -U \"$POSTGRES_USER\" -d \"$POSTGRES_DB\""]
            initialDelaySeconds: 5
            periodSeconds: 5
          livenessProbe:                     # "am I still alive?" (restart if not)
            exec:
              command: ["sh", "-c", "pg_isready -U \"$POSTGRES_USER\" -d \"$POSTGRES_DB\""]
            initialDelaySeconds: 30
            periodSeconds: 10
            failureThreshold: 6
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
  # One PersistentVolumeClaim per pod (pgdata-db-0): survives pod deletion,
  # like the "pgdata" volume of Docker Compose.
  volumeClaimTemplates:
    - metadata:
        name: pgdata
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 1Gi
```

Dans `k8s/kustomization.yaml` :

```yaml
resources:
  - 10-db.yaml
  # - 20-model-service.yaml   (Tâche 5)
  # - 30-backend.yaml         (Tâche 5)
  # - 40-frontend.yaml        (Tâche 6)
```

**🪟 🐧 Windows et Ubuntu** (commandes identiques en PowerShell et en bash) :

```powershell
kubectl apply -k k8s
kubectl -n iris get pods -w            # Ctrl+C quand db-0 est 1/1 Running
kubectl -n iris get statefulset,pods,svc,pvc
kubectl get pv
kubectl get storageclass
kubectl -n iris describe pod db-0
kubectl -n iris logs db-0 --tail 5
kubectl -n iris exec db-0 -- psql -U iris -d irisdb -c "SELECT version();"
```

(Si vous avez changé `POSTGRES_USER` ou `POSTGRES_DB` dans `secret.env`, adaptez `-U` et `-d`.)

### Résultats attendus

- `statefulset.apps/db created`, `service/db created`.
- Le pod `db-0` passe par `Pending` (création du volume), `ContainerCreating`, puis `Running` avec `READY 0/1` pendant quelques secondes, puis `1/1` quand la sonde `pg_isready` réussit.
- `pvc/pgdata-db-0` est `Bound`, capacité `1Gi`, classe `hostpath` (🪟 Docker Desktop) ou `standard` (🐧 minikube) ; un PV correspondant apparaît dans `kubectl get pv`. `kubectl get storageclass` marque cette classe `(default)`.
- `svc/db` a `CLUSTER-IP` à `None` (headless).
- Les journaux finissent par `database system is ready to accept connections` ; `psql` affiche `PostgreSQL 16.x`.

### Pourquoi est-ce important ?

La donnée est la partie la plus précieuse d'une application. Séparer le **pod** (jetable) du **volume** (durable) est ce qui permet à Kubernetes de remplacer librement les pods sans rien perdre : vous le vérifierez à la Tâche 7.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `db-0` reste `Pending` | PVC non provisionnée | `kubectl -n iris describe pvc pgdata-db-0` ; vérifiez `kubectl get storageclass` (une classe `(default)` doit exister). 🐧 Si elle manque : `minikube addons enable storage-provisioner` et `minikube addons enable default-storageclass` |
| `CreateContainerConfigError` | Secret introuvable ou clé manquante | `kubectl -n iris describe pod db-0` ; vérifiez `secret.env` puis `kubectl apply -k k8s` |
| `initdb: directory … exists but is not empty` | Volume sans sous-dossier | Vérifiez la variable `PGDATA` (sous-dossier `pgdata`) |
| `psql: role "iris" does not exist` | Identifiants changés après la création du volume | Les variables `POSTGRES_*` ne servent qu'à la première initialisation : `kubectl delete namespace iris`, puis reprenez la Tâche 3 |
| `ImagePullBackOff` sur `postgres:16-alpine` | Pas d'accès à Docker Hub | Vérifiez la connexion ; `docker pull postgres:16-alpine` (🐧 après `eval $(minikube docker-env)`) |

---

## Tâche 5. Déployer le service modèle et le backend (Deployments, Services, sondes)

### Objectif

Déployer le service modèle et le backend avec des **Deployments** à deux copies, des **Services** internes, des **sondes**, un **initContainer** et des limites de ressources.

### Explication du concept

- **Deployment** : décrit le nombre de copies (`replicas: 2`) et le modèle de pod (`template`). Il crée un **ReplicaSet**, qui crée et surveille les pods. Le lien se fait par les **labels** : le `selector` du Deployment (`app: model-service`) doit correspondre aux labels du `template`.
- **Service ClusterIP** : adresse interne stable (`model-service:8000`, `backend:5000`) qui répartit les requêtes entre les pods **prêts** du même label. Les pods changent, l'adresse reste.
- **Les trois sondes** :

| Sonde | Question | Si elle échoue |
|---|---|---|
| `startupProbe` | Le conteneur a-t-il fini de démarrer ? (chargement de `model.pkl`, création des tables) | Les deux autres sondes attendent ; après `failureThreshold` échecs, redémarrage |
| `readinessProbe` | Puis-je recevoir du trafic ? | Le pod est **retiré du Service** (pas redémarré) |
| `livenessProbe` | Suis-je encore vivant ? | Le conteneur est **redémarré** |

- **Pourquoi `/api/live` et pas `/api/health` pour le backend ?** `/api/health` vérifie aussi la base et le modèle. Si on l'utilisait en *readiness*, une panne du modèle rendrait **tous** les backends « non prêts » : nginx n'aurait plus aucun backend, et même l'historique deviendrait inaccessible. Le backend sait répondre `503` proprement : il doit rester dans le Service. C'est la distinction liveness/readiness de l'Atelier 05, appliquée à Kubernetes.
- **initContainer** `wait-for-dependencies` : Kubernetes n'a pas d'équivalent de `depends_on`. Le pod backend attend donc lui-même que `db:5432` réponde et que `model-service /health` soit OK, **avant** de lancer gunicorn. Il utilise l'image du backend (qui contient Python) : pas d'image supplémentaire à télécharger.
- **Variables construites** : `DATABASE_URL` utilise la syntaxe `$(POSTGRES_USER)`, que Kubernetes remplace par les variables définies **au-dessus** dans la liste `env` (issues du Secret).
- **Sécurité** : `runAsNonRoot` et `runAsUser: 10001` (l'utilisateur créé dans les Dockerfile) empêchent tout démarrage en root ; `allowPrivilegeEscalation: false` bloque l'élévation de privilèges.
- **`preStop: sleep 5`** : quand un pod doit s'arrêter, il est retiré du Service **pendant** que Kubernetes lui envoie le signal d'arrêt. Ces 5 secondes laissent le temps aux autres composants de cesser de lui envoyer des requêtes : c'est ce qui permet des mises à jour **sans aucune erreur** (Tâche 8).
- **Stratégie `RollingUpdate`** avec `maxSurge: 1` et `maxUnavailable: 0` : pendant une mise à jour, au plus un pod de plus, et jamais moins de pods prêts que demandé.

### Instructions pas à pas

1. Créer `k8s/20-model-service.yaml` et `k8s/30-backend.yaml`.
2. Décommenter les deux lignes correspondantes dans `kustomization.yaml`.
3. Appliquer et observer : les pods backend passent par `Init:0/1`.
4. Lire les journaux de l'initContainer, vérifier les Services et leurs **endpoints**.
5. Tester le backend avec `kubectl port-forward`.

### Commandes

`k8s/20-model-service.yaml` :

```yaml
# C3 - Model service (FastAPI + model.pkl): stateless, so a Deployment with 2 replicas.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: model-service
  labels:
    app: model-service
spec:
  replicas: 2
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1            # at most 1 extra pod during an update
      maxUnavailable: 0      # never fewer ready pods than "replicas"
  selector:
    matchLabels:
      app: model-service
  template:
    metadata:
      labels:
        app: model-service
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
      containers:
        - name: model-service
          image: iris-model:1.0
          imagePullPolicy: IfNotPresent    # use the image built locally
          ports:
            - name: http
              containerPort: 8000
          startupProbe:                    # gives time to load model.pkl
            httpGet:
              path: /health
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 192Mi
            limits:
              cpu: 500m
              memory: 384Mi
          lifecycle:
            preStop:                           # let the Service stop sending traffic BEFORE the pod stops
              exec:
                command: ["sleep", "5"]
          securityContext:
            allowPrivilegeEscalation: false
---
apiVersion: v1
kind: Service
metadata:
  name: model-service
  labels:
    app: model-service
spec:
  type: ClusterIP            # internal only (no port on your PC)
  selector:
    app: model-service
  ports:
    - name: http
      port: 8000
      targetPort: http
```

`k8s/30-backend.yaml` :

```yaml
# C2 - Backend Flask + SQLAlchemy: Deployment with 2 replicas.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend
  labels:
    app: backend
spec:
  replicas: 2
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: backend
  template:
    metadata:
      labels:
        app: backend
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
      # Init container: runs BEFORE the main container and must succeed.
      # It replaces "depends_on: condition: service_healthy" of Docker Compose.
      initContainers:
        - name: wait-for-dependencies
          image: iris-backend:1.0
          imagePullPolicy: IfNotPresent
          command:
            - python
            - -c
            - |
              import socket, time, urllib.request
              def db():
                  socket.create_connection(("db", 5432), timeout=2).close()
              def model():
                  urllib.request.urlopen("http://model-service:8000/health", timeout=2).close()
              for name, check in (("db:5432", db), ("model-service /health", model)):
                  while True:
                      try:
                          check()
                          print("OK", name, flush=True)
                          break
                      except Exception as exc:
                          print("waiting for", name, "-", type(exc).__name__, flush=True)
                          time.sleep(2)
          securityContext:
            allowPrivilegeEscalation: false
      containers:
        - name: backend
          image: iris-backend:1.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 5000
          envFrom:
            - configMapRef:
                name: backend-config         # MODEL_SERVICE_URL
          env:
            - name: POSTGRES_USER
              valueFrom:
                secretKeyRef:
                  name: postgres-secret
                  key: POSTGRES_USER
            - name: POSTGRES_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: postgres-secret
                  key: POSTGRES_PASSWORD
            - name: POSTGRES_DB
              valueFrom:
                secretKeyRef:
                  name: postgres-secret
                  key: POSTGRES_DB
            # $(VAR) is replaced by Kubernetes with the variables defined ABOVE
            - name: DATABASE_URL
              value: postgresql+psycopg2://$(POSTGRES_USER):$(POSTGRES_PASSWORD)@db:5432/$(POSTGRES_DB)
          startupProbe:                      # init_db() may retry for up to 30 s
            httpGet:
              path: /api/live
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /api/live
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /api/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 192Mi
            limits:
              cpu: 500m
              memory: 384Mi
          lifecycle:
            preStop:                           # let the Service stop sending traffic BEFORE the pod stops
              exec:
                command: ["sleep", "5"]
          securityContext:
            allowPrivilegeEscalation: false
---
apiVersion: v1
kind: Service
metadata:
  name: backend
  labels:
    app: backend
spec:
  type: ClusterIP
  selector:
    app: backend
  ports:
    - name: http
      port: 5000
      targetPort: http
```

Dans `k8s/kustomization.yaml` :

```yaml
resources:
  - 10-db.yaml
  - 20-model-service.yaml
  - 30-backend.yaml
  # - 40-frontend.yaml        (Tâche 6)
```

**🪟 Sur Windows (PowerShell) :**

```powershell
kubectl apply -k k8s
kubectl -n iris get pods -w                       # Ctrl+C quand tout est 1/1 Running
kubectl -n iris get deployments,replicasets
kubectl -n iris get pods -l app=backend -o wide

$pod = kubectl -n iris get pods -l app=backend -o jsonpath="{.items[0].metadata.name}"
kubectl -n iris logs $pod -c wait-for-dependencies
kubectl -n iris logs $pod -c backend --tail 5
kubectl -n iris get endpoints

# Accès temporaire au backend depuis le PC (laisser tourner dans ce terminal)
kubectl -n iris port-forward svc/backend 5001:5000
```

**🪟 Sur Windows** — dans un **second terminal PowerShell** :

```powershell
Invoke-RestMethod http://localhost:5001/api/live
Invoke-RestMethod http://localhost:5001/api/health
$body = '{"sepal_length":6.9,"sepal_width":3.1,"petal_length":5.4,"petal_width":2.1}'
Invoke-RestMethod -Method Post -Uri http://localhost:5001/api/predict -ContentType "application/json" -Body $body
```

**🐧 Sur Ubuntu (bash) :**

```bash
kubectl apply -k k8s
kubectl -n iris get pods -w                       # Ctrl+C quand tout est 1/1 Running
kubectl -n iris get deployments,replicasets
kubectl -n iris get pods -l app=backend -o wide

pod=$(kubectl -n iris get pods -l app=backend -o jsonpath='{.items[0].metadata.name}')
kubectl -n iris logs "$pod" -c wait-for-dependencies
kubectl -n iris logs "$pod" -c backend --tail 5
kubectl -n iris get endpoints

# Accès temporaire au backend depuis le PC (laisser tourner dans ce terminal)
kubectl -n iris port-forward svc/backend 5001:5000
```

**🐧 Sur Ubuntu** — dans un **second terminal bash** :

```bash
curl -s localhost:5001/api/live; echo
curl -s localhost:5001/api/health; echo
curl -s -w '  -> HTTP %{http_code}\n' -X POST localhost:5001/api/predict \
  -H "Content-Type: application/json" \
  -d '{"sepal_length":6.9,"sepal_width":3.1,"petal_length":5.4,"petal_width":2.1}'
```

Sur les deux plateformes, arrêtez ensuite le `port-forward` avec Ctrl+C dans le premier terminal.

### Résultats attendus

- Les pods `model-service-…` passent `Running` puis `1/1` après quelques secondes (sonde de démarrage).
- Les pods `backend-…` affichent d'abord `Init:0/1`, puis `PodInitializing`, puis `Running 1/1`.
- Les journaux de l'initContainer : éventuellement quelques `waiting for …`, puis `OK db:5432` et `OK model-service /health`. Ceux du backend : `Listening at: http://0.0.0.0:5000` et deux `Booting worker`.
- `kubectl get endpoints` : `backend` et `model-service` ont chacun **deux** adresses `10.1.x.x:port` ; `db` en a une.
- Via le port-forward : `/api/live` renvoie `status: alive` et un `pod` du type `backend-6d9f…-x7k2p` ; `/api/health` renvoie `database: ok`, `model_service: ok` ; la prédiction renvoie `virginica` avec le code `201`.

### Pourquoi est-ce important ?

Les sondes sont le **contrat** entre votre application et l'orchestrateur : elles lui disent quand envoyer du trafic et quand redémarrer. Mal choisies (par exemple une readiness qui dépend d'un autre service), elles transforment une petite panne en panne générale.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `ErrImagePull` / `ImagePullBackOff` sur `iris-model:1.0` ou `iris-backend:1.0` | Image absente du moteur utilisé par le cluster | 🪟 Tâche 2 : `.\scripts\build-images.ps1` ; avec Docker Desktop en mode **kind**, choisissez kubeadm. 🐧 Les images ont été construites dans le moteur du PC et non dans celui de minikube : `eval $(minikube docker-env)` puis `./scripts/build-images.sh` (ou `minikube image load iris-model:1.0`, etc.) ; ensuite `kubectl -n iris delete pod -l app=model-service` pour relancer les pods |
| Pod backend bloqué en `Init:0/1` | Dépendance indisponible | `kubectl -n iris logs <pod> -c wait-for-dependencies` : lisez ce qu'il attend |
| `CrashLoopBackOff` | Le conteneur s'arrête au démarrage | `kubectl -n iris logs <pod> --previous` : erreur du démarrage précédent |
| `CreateContainerConfigError: container has runAsNonRoot and image will run as root` | Image construite sans `USER 10001` | Vérifiez les Dockerfile, reconstruisez |
| `OOMKilled` dans `describe pod` | Limite mémoire trop basse | Augmentez `limits.memory`, puis `kubectl apply -k k8s` |
| `Unable to listen on port 5001` | Port déjà utilisé (pile Compose de l'Atelier 05 ?) | `docker compose down` dans `mlops-compose-lab` (🐧 dans un terminal **sans** `minikube docker-env`), ou choisissez un autre port (`5002:5000`) |

---

## Tâche 6. Exposer le front-end et tester l'application

### Objectif

Déployer le front-end avec sa configuration nginx issue d'une ConfigMap, l'exposer sur `localhost:30080`, puis tester l'application depuis le PC, depuis le cluster (Job) et redéployer le tout avec un script.

### Explication du concept

- **Service NodePort** : publie le Service sur un port de **chaque nœud** (plage 30000-32767). L'adresse dépend de l'endroit où se trouve le nœud :
  - **🪟 Docker Desktop :** le nœud est rattaché à votre PC, l'application est sur `http://localhost:30080` ;
  - **🐧 minikube :** le nœud est un conteneur avec sa propre adresse IP (`minikube ip`, souvent `192.168.49.2`), l'application est sur `http://<IP minikube>:30080`. On range cette adresse dans la variable `BASE_URL`, lue par les scripts de test.

  Le backend, le modèle et la base restent internes (ClusterIP), comme à l'Atelier 05.
- **ConfigMap montée comme fichier** : `frontend-nginx` est montée dans `/etc/nginx/conf.d/` ; nginx y trouve `default.conf`. Modifier `config/nginx.conf` puis `kubectl apply -k k8s` change le suffixe de la ConfigMap et **redéploie automatiquement** le front-end.
- **Plus besoin de `resolver` dans nginx** : à l'Atelier 05, l'adresse du conteneur backend pouvait changer à chaque recréation. Ici, `backend` est un **Service** dont l'IP virtuelle (ClusterIP) **ne change jamais**, même quand ses pods sont remplacés.
- **Job** : un pod qui exécute une tâche jusqu'au bout. Le Job `smoke-test` exécute `smoke_test.py` **dans le cluster** (comme le ferait une chaîne CI/CD après un déploiement), avec `BASE_URL=http://frontend`. Le script lui est fourni par une ConfigMap.
- **Script de déploiement** : `deploy.ps1` enchaîne namespace, `apply -k` et l'attente de chaque composant (`kubectl rollout status`). Une seule commande reconstruit l'application entière, de façon reproductible.

### Instructions pas à pas

1. Créer `k8s/40-frontend.yaml` et décommenter la dernière ligne de `resources`.
2. Appliquer, puis ouvrir l'application (🪟 `http://localhost:30080`, 🐧 `http://<IP minikube>:30080`) et faire quelques prédictions.
3. Lancer `smoke_test.py` depuis le PC.
4. Vérifier les données dans PostgreSQL.
5. Créer les scripts et lancer le test **dans le cluster** avec le Job.
6. Créer les scripts `deploy`, `status` et `teardown`, puis lancer `deploy.ps1` (il ne change rien si tout est déjà à jour).

### Commandes

`k8s/40-frontend.yaml` :

```yaml
# C1 - Front-end nginx: static page + reverse proxy /api -> backend.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: frontend
  labels:
    app: frontend
spec:
  replicas: 2
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: frontend
  template:
    metadata:
      labels:
        app: frontend
    spec:
      containers:
        - name: frontend
          image: iris-frontend:1.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
          volumeMounts:
            - name: nginx-config               # nginx.conf comes from a ConfigMap
              mountPath: /etc/nginx/conf.d
              readOnly: true
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 250m
              memory: 128Mi
      volumes:
        - name: nginx-config
          configMap:
            name: frontend-nginx
---
# NodePort: the Service is published on port 30080 of the node (your PC with Docker Desktop).
apiVersion: v1
kind: Service
metadata:
  name: frontend
  labels:
    app: frontend
spec:
  type: NodePort
  selector:
    app: frontend
  ports:
    - name: http
      port: 80
      targetPort: http
      nodePort: 30080
```

`k8s/kustomization.yaml` (**version finale**) :

```yaml
# Kustomize: assembles all the manifests of the application.
#   kubectl apply -f k8s/00-namespace.yaml   -> once, before the first deployment
#   kubectl apply -k k8s        -> create / update everything (idempotent)
#   kubectl delete -k k8s       -> delete the application, KEEP the database PVC   (~ docker compose down)
#   kubectl delete ns iris      -> delete EVERYTHING, data included                 (~ docker compose down -v)
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: iris

labels:
  - pairs:
      app.kubernetes.io/part-of: iris-app
    includeSelectors: false

# The namespace (00-namespace.yaml) is deliberately NOT listed here: see above.
resources:
  - 10-db.yaml
  - 20-model-service.yaml
  - 30-backend.yaml
  - 40-frontend.yaml

# Secret built from k8s/secret.env (NOT committed: copy secret.env.example).
# Kustomize adds a hash suffix to the name: when the content changes, the pods
# that use it are automatically restarted (rolling update).
secretGenerator:
  - name: postgres-secret
    envs:
      - secret.env

configMapGenerator:
  - name: backend-config
    literals:
      - MODEL_SERVICE_URL=http://model-service:8000
  - name: frontend-nginx
    files:
      - default.conf=config/nginx.conf

# Image versions in ONE place: change newTag and re-apply to roll out a new version.
images:
  - name: iris-frontend
    newTag: "1.0"
  - name: iris-backend
    newTag: "1.0"
  - name: iris-model
    newTag: "1.0"
```

**🪟 Sur Windows (PowerShell) :**

```powershell
kubectl apply -k k8s
kubectl -n iris rollout status deployment/frontend
kubectl -n iris get svc frontend
Start-Process http://localhost:30080

python tests/smoke_test.py

kubectl -n iris exec db-0 -- psql -U iris -d irisdb -c "SELECT id, prediction, round(confidence::numeric,2) AS confidence, latency_ms FROM predictions ORDER BY id DESC LIMIT 5;"
```

**🐧 Sur Ubuntu (bash) :**

```bash
kubectl apply -k k8s
kubectl -n iris rollout status deployment/frontend
kubectl -n iris get svc frontend

export BASE_URL="http://$(minikube ip):30080"     # à refaire dans chaque nouveau terminal
echo "$BASE_URL"
xdg-open "$BASE_URL"

python3 tests/smoke_test.py

kubectl -n iris exec db-0 -- psql -U iris -d irisdb -c "SELECT id, prediction, round(confidence::numeric,2) AS confidence, latency_ms FROM predictions ORDER BY id DESC LIMIT 5;"
```

(Si l'adresse IP de minikube n'est pas joignable, `minikube service frontend -n iris --url` donne une autre adresse utilisable ; laissez cette commande tourner et utilisez l'URL affichée comme `BASE_URL`.)

`tests/smoke_test.py` (repris de l'Atelier 05 ; seuls l'adresse par défaut et le test de la page d'accueil changent) :

```python
"""Smoke test of the whole stack (standard library only).

Usage:  python tests/smoke_test.py                                        # NodePort of the frontend
        BASE_URL=http://localhost:8080 python tests/smoke_test.py               # via kubectl port-forward
        BASE_URL=http://localhost:5001 SKIP_FRONTEND=1 python tests/smoke_test.py  # directly on the backend
In the cluster (Job), BASE_URL=http://frontend.
"""
import json
import os
import sys
import urllib.error
import urllib.request

BASE_URL = os.getenv("BASE_URL", "http://localhost:30080").rstrip("/")
CHECK_FRONTEND = os.getenv("SKIP_FRONTEND", "0") != "1"
FAILURES = []


def call(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE_URL + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode()


def check(name, condition, detail=""):
    print(f"[{'PASS' if condition else 'FAIL'}] {name} {detail}")
    if not condition:
        FAILURES.append(name)


def main() -> int:
    status, body = call("GET", "/api/health")
    check("health is OK", status == 200, f"-> {status} {body.strip()}")

    status, body = call("GET", "/api/stats")
    total_before = json.loads(body)["total"] if status == 200 else 0

    samples = {
        "setosa": {"sepal_length": 5.1, "sepal_width": 3.5, "petal_length": 1.4, "petal_width": 0.2},
        "versicolor": {"sepal_length": 6.0, "sepal_width": 2.9, "petal_length": 4.5, "petal_width": 1.5},
        "virginica": {"sepal_length": 6.9, "sepal_width": 3.1, "petal_length": 5.4, "petal_width": 2.1},
    }
    for expected, payload in samples.items():
        status, body = call("POST", "/api/predict", payload)
        label = json.loads(body).get("prediction") if status == 201 else None
        check(f"predict {expected}", status == 201 and label == expected, f"-> {status} {label}")

    status, body = call("POST", "/api/predict", {"sepal_length": -1})
    check("invalid input rejected", status == 400, f"-> {status} {body.strip()}")

    status, body = call("GET", "/api/stats")
    total_after = json.loads(body)["total"] if status == 200 else -1
    check("3 predictions stored in the database", total_after - total_before == 3,
          f"-> {total_before} then {total_after}")

    status, body = call("GET", "/api/history?limit=3")
    check("history returns 3 rows", status == 200 and len(json.loads(body)) == 3)

    if CHECK_FRONTEND:
        status, body = call("GET", "/")
        check("front-end page is served", status == 200 and "Iris classifier" in body)

    print("\nRESULT:", "ALL TESTS PASSED" if not FAILURES else f"{len(FAILURES)} FAILURE(S): {FAILURES}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
```

`k8s/extras/smoke-test-job.yaml` :

```yaml
# Job: runs tests/smoke_test.py ONCE inside the cluster, then stops.
# The script is provided by the ConfigMap "smoke-test-script" (created by scripts/smoke-test-in-cluster.*).
apiVersion: batch/v1
kind: Job
metadata:
  name: smoke-test
  namespace: iris
  labels:
    app.kubernetes.io/part-of: iris-app
spec:
  backoffLimit: 0                  # a failed test is not retried
  ttlSecondsAfterFinished: 600     # the Job is deleted 10 min after it ends
  template:
    metadata:
      labels:
        app: smoke-test
    spec:
      restartPolicy: Never
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
      containers:
        - name: smoke-test
          image: iris-backend:1.0        # any image with Python 3 works
          imagePullPolicy: IfNotPresent
          command: ["python", "/tests/smoke_test.py"]
          env:
            - name: BASE_URL
              value: http://frontend     # name of the frontend Service
          volumeMounts:
            - name: tests
              mountPath: /tests
              readOnly: true
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
      volumes:
        - name: tests
          configMap:
            name: smoke-test-script
```

Les scripts d'automatisation existent en deux versions qui font exactement la même chose.

**🪟 Sur Windows** — `scripts/smoke-test-in-cluster.ps1` :

```powershell
<#
.SYNOPSIS
  Run tests/smoke_test.py INSIDE the cluster with a Kubernetes Job and show its result.
#>
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    # 1. The test script goes into a ConfigMap (re-created at each run)
    kubectl -n iris create configmap smoke-test-script --from-file=tests/smoke_test.py --dry-run=client -o yaml | kubectl apply -f -
    if ($LASTEXITCODE -ne 0) { throw "ConfigMap creation failed" }

    # 2. A Job cannot be modified: delete the previous one, then create it again
    kubectl -n iris delete job smoke-test --ignore-not-found
    kubectl apply -f k8s/extras/smoke-test-job.yaml
    if ($LASTEXITCODE -ne 0) { throw "Job creation failed" }

    # 3. Wait for the end of the Job (success or failure), at most 2 minutes
    $result = "timeout"
    for ($i = 0; $i -lt 60; $i++) {
        $succeeded = kubectl -n iris get job smoke-test -o jsonpath="{.status.succeeded}"
        $failed = kubectl -n iris get job smoke-test -o jsonpath="{.status.failed}"
        if ($succeeded -eq "1") { $result = "succeeded"; break }
        if ($failed -ge 1) { $result = "failed"; break }
        Start-Sleep -Seconds 2
    }

    kubectl -n iris logs job/smoke-test
    if ($result -eq "succeeded") { Write-Host "Job smoke-test: SUCCEEDED" -ForegroundColor Green }
    else { Write-Host "Job smoke-test: $result" -ForegroundColor Red; exit 1 }
}
finally { Pop-Location }
```

**🐧 Sur Ubuntu** — `scripts/smoke-test-in-cluster.sh` :

```bash
#!/usr/bin/env bash
# Run tests/smoke_test.py INSIDE the cluster with a Kubernetes Job and show its result.
set -euo pipefail
cd "$(dirname "$0")/.."

kubectl -n iris create configmap smoke-test-script --from-file=tests/smoke_test.py --dry-run=client -o yaml | kubectl apply -f -
kubectl -n iris delete job smoke-test --ignore-not-found
kubectl apply -f k8s/extras/smoke-test-job.yaml

result="timeout"
for _ in $(seq 60); do
  succeeded="$(kubectl -n iris get job smoke-test -o jsonpath='{.status.succeeded}')"
  failed="$(kubectl -n iris get job smoke-test -o jsonpath='{.status.failed}')"
  if [ "${succeeded:-0}" = "1" ]; then result="succeeded"; break; fi
  if [ "${failed:-0}" -ge 1 ]; then result="failed"; break; fi
  sleep 2
done

kubectl -n iris logs job/smoke-test || true
echo "Job smoke-test: $result"
[ "$result" = "succeeded" ]
```

**🪟 Sur Windows** — `scripts/deploy.ps1` :

```powershell
<#
.SYNOPSIS
  Deploy (or update) the whole application in the "iris" namespace and wait until it is ready.
.EXAMPLE
  .\scripts\deploy.ps1
#>
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    function Invoke-Step([string]$Title, [scriptblock]$Command) {
        Write-Host "==> $Title" -ForegroundColor Cyan
        & $Command
        if ($LASTEXITCODE -ne 0) { throw "Step failed: $Title (exit code $LASTEXITCODE)" }
    }

    $context = kubectl config current-context
    Write-Host "Kubernetes context: $context"
    if ($context -ne "docker-desktop") {
        Write-Warning "The context is not 'docker-desktop'. Check that this is the cluster you want."
    }

    if (-not (Test-Path "k8s/secret.env")) {
        Copy-Item "k8s/secret.env.example" "k8s/secret.env"
        Write-Warning "k8s/secret.env created from secret.env.example: change the password."
    }

    Invoke-Step "Namespace iris" { kubectl apply -f k8s/00-namespace.yaml }
    Invoke-Step "Manifests (kubectl apply -k k8s)" { kubectl apply -k k8s }

    foreach ($resource in "statefulset/db", "deployment/model-service", "deployment/backend", "deployment/frontend") {
        Invoke-Step "Waiting for $resource" { kubectl -n iris rollout status $resource --timeout=180s }
    }

    kubectl -n iris get pods -o wide
    Write-Host "Application ready: http://localhost:30080" -ForegroundColor Green
}
finally { Pop-Location }
```

**🐧 Sur Ubuntu** — `scripts/deploy.sh` (il détecte minikube et affiche la bonne adresse) :

```bash
#!/usr/bin/env bash
# Deploy (or update) the whole application and wait until it is ready.   Usage: ./scripts/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

context="$(kubectl config current-context)"
echo "Kubernetes context: $context"
case "$context" in
  docker-desktop|minikube) ;;
  *) echo "WARNING: the context is neither 'docker-desktop' nor 'minikube'. Check that this is the cluster you want." ;;
esac

if [ ! -f k8s/secret.env ]; then
  cp k8s/secret.env.example k8s/secret.env
  echo "WARNING: k8s/secret.env created from secret.env.example: change the password."
fi

echo "==> Namespace iris";  kubectl apply -f k8s/00-namespace.yaml
echo "==> Manifests";       kubectl apply -k k8s
for resource in statefulset/db deployment/model-service deployment/backend deployment/frontend; do
  echo "==> Waiting for $resource"
  kubectl -n iris rollout status "$resource" --timeout=180s
done

kubectl -n iris get pods -o wide
if [ "$context" = "minikube" ]; then
  url="http://$(minikube ip):30080"
else
  url="http://localhost:30080"
fi
echo "Application ready: $url"
echo "For the tests:  export BASE_URL=$url"
```

**🪟 Sur Windows** — `scripts/status.ps1` :

```powershell
<#
.SYNOPSIS
  Show the state of the application (objects, pods, volumes, recent events).
#>
kubectl -n iris get deployments,statefulsets,hpa -o wide
kubectl -n iris get pods -o wide
kubectl -n iris get services,pvc
Write-Host "--- Last 10 events ---" -ForegroundColor Cyan
kubectl -n iris get events --sort-by=.lastTimestamp | Select-Object -Last 10
```

**🐧 Sur Ubuntu** — `scripts/status.sh` :

```bash
#!/usr/bin/env bash
# Show the state of the application (objects, pods, volumes, recent events).
kubectl -n iris get deployments,statefulsets,hpa -o wide
kubectl -n iris get pods -o wide
kubectl -n iris get services,pvc
echo "--- Last 10 events ---"
kubectl -n iris get events --sort-by=.lastTimestamp | tail -n 10
```

**🪟 Sur Windows** — `scripts/teardown.ps1` (utilisé à la Tâche 8) :

```powershell
<#
.SYNOPSIS
  Delete the application.
  Default : the database volume (PVC) is KEPT   (~ docker compose down)
  -Purge  : delete the namespace, data included (~ docker compose down -v)
.EXAMPLE
  .\scripts\teardown.ps1
  .\scripts\teardown.ps1 -Purge
#>
param([switch]$Purge)
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if ($Purge) {
        Write-Warning "Deleting the namespace 'iris' and ALL its data (PVC included)..."
        kubectl delete namespace iris --ignore-not-found
    }
    else {
        kubectl -n iris delete hpa model-service --ignore-not-found
        kubectl -n iris delete job smoke-test --ignore-not-found
        kubectl -n iris delete configmap smoke-test-script --ignore-not-found
        kubectl delete -k k8s --ignore-not-found
        Write-Host "Application deleted. Volume kept:" -ForegroundColor Green
        kubectl -n iris get pvc
    }
}
finally { Pop-Location }
```

**🐧 Sur Ubuntu** — `scripts/teardown.sh` (utilisé à la Tâche 8) :

```bash
#!/usr/bin/env bash
# Delete the application.
#   ./scripts/teardown.sh          the database volume (PVC) is KEPT    (~ docker compose down)
#   ./scripts/teardown.sh --purge  delete the namespace, data included  (~ docker compose down -v)
set -uo pipefail
cd "$(dirname "$0")/.."

if [ "${1:-}" = "--purge" ]; then
  echo "WARNING: deleting the namespace 'iris' and ALL its data (PVC included)..."
  kubectl delete namespace iris --ignore-not-found
else
  kubectl -n iris delete hpa model-service --ignore-not-found
  kubectl -n iris delete job smoke-test --ignore-not-found
  kubectl -n iris delete configmap smoke-test-script --ignore-not-found
  kubectl delete -k k8s --ignore-not-found
  echo "Application deleted. Volume kept:"
  kubectl -n iris get pvc
fi
```

Lancer les scripts :

**🪟 Sur Windows (PowerShell) :**

```powershell
.\scripts\smoke-test-in-cluster.ps1
kubectl -n iris get jobs,pods -l app=smoke-test
.\scripts\deploy.ps1
.\scripts\status.ps1
```

**🐧 Sur Ubuntu (bash) :**

```bash
chmod +x scripts/*.sh
./scripts/smoke-test-in-cluster.sh
kubectl -n iris get jobs,pods -l app=smoke-test
./scripts/deploy.sh
./scripts/status.sh
```

### Résultats attendus

- `svc/frontend` : `TYPE NodePort`, `PORT(S) 80:30080/TCP`.
- 🐧 `echo "$BASE_URL"` affiche une adresse du type `http://192.168.49.2:30080`.
- La page de l'application affiche `System status: all services OK` ; les trois boutons d'exemple donnent `setosa`, `versicolor`, `virginica`, et l'historique se remplit.
- `smoke_test.py` depuis le PC : 8 lignes `[PASS]` et `RESULT: ALL TESTS PASSED`.
- `psql` montre les dernières prédictions avec leur confiance et leur latence.
- `smoke-test-in-cluster.ps1` affiche les mêmes `[PASS]` (cette fois exécutés **dans** le cluster), puis `Job smoke-test: SUCCEEDED` ; le pod du Job est en `Completed`.
- `deploy.ps1` / `deploy.sh` affiche `unchanged` pour chaque objet, puis `successfully rolled out` pour les quatre composants et `Application ready: http://localhost:30080` (🪟) ou `Application ready: http://192.168.49.2:30080` suivi de la commande `export BASE_URL=…` (🐧).

### Pourquoi est-ce important ?

Un déploiement n'est fini que lorsqu'il est **vérifié**. Lancer automatiquement les tests dans l'environnement cible, juste après le déploiement, est le cœur d'une chaîne CI/CD. Et un script de déploiement unique rend la mise en production reproductible par n'importe qui.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| 🪟 `localhost:30080` ne répond pas | Service absent ou autre cluster | `kubectl -n iris get svc frontend` ; sinon `kubectl -n iris port-forward svc/frontend 8080:80`, puis `$env:BASE_URL="http://localhost:8080"` avant le smoke test |
| 🐧 `http://<IP minikube>:30080` ne répond pas | Réseau du conteneur minikube non joignable | `minikube service frontend -n iris --url` (laisser tourner), ou `kubectl -n iris port-forward svc/frontend 8080:80` puis `export BASE_URL=http://localhost:8080` |
| 🐧 `smoke_test.py` : `Connection refused` sur `localhost:30080` | `BASE_URL` non défini dans ce terminal | `export BASE_URL="http://$(minikube ip):30080"` |
| 🐧 `python: command not found` | Sous Ubuntu, la commande est `python3` | `python3 tests/smoke_test.py` |
| `provided port is already allocated` | Le port 30080 est déjà utilisé par un autre Service | Changez `nodePort` (30000-32767) |
| Page OK mais `502 Bad Gateway` sur `/api/…` | Aucun pod backend prêt | `kubectl -n iris get pods -l app=backend` ; `kubectl -n iris get endpoints backend` |
| Pod frontend en `CrashLoopBackOff`, journaux `host not found in upstream "backend"` | Service `backend` absent | Vérifiez `30-backend.yaml` dans `resources`, puis `kubectl apply -k k8s` |
| `smoke_test` : `3 predictions stored` en FAIL | Autre trafic pendant le test (page web ouverte, test de charge) | Relancez le test sans autre activité |
| Job en `Error` | Un test a échoué | `kubectl -n iris logs job/smoke-test` |
| `field is immutable` en relançant le Job | Un Job ne peut pas être modifié | Le script le supprime d'abord ; à la main : `kubectl -n iris delete job smoke-test` |

---

## Tâche 7. Auto-guérison, persistance et mise à l'échelle

### Objectif

Observer les automatismes de Kubernetes : recréation des pods, redémarrage des conteneurs, persistance des données, répartition de charge, mise à l'échelle et comportement en cas de panne.

### Explication du concept

Chaque Deployment est surveillé par un **contrôleur** qui compare en permanence le nombre de pods prêts au nombre demandé (`replicas`) et corrige l'écart. Kubernetes distingue deux réparations :

- **pod supprimé** (ou nœud perdu) → le ReplicaSet **crée un nouveau pod**, avec un nouveau nom et une nouvelle IP ;
- **conteneur arrêté** dans un pod existant → le kubelet **redémarre le conteneur** dans le même pod (le compteur `RESTARTS` augmente).

`kubectl scale` change le nombre de copies **à chaud**. Mais c'est une commande **impérative** : le fichier dit toujours `replicas: 2`, et le prochain `kubectl apply -k k8s` remettra 2 copies. La **source de vérité** reste le manifeste.

### Instructions pas à pas

- **A.** Supprimer un pod du service modèle et observer son remplacement.
- **B.** Arrêter le processus principal d'un conteneur et observer son redémarrage.
- **C.** Supprimer le pod de la base et vérifier que les données sont conservées.
- **D.** Passer le backend à 4 copies et observer la répartition de charge.
- **E.** Simuler une panne du service modèle (0 copie) puis le rétablir.
- **F.** Réappliquer les manifestes et constater le retour à l'état décrit.

### Commandes

**🪟 Sur Windows (PowerShell) :**

```powershell
# A - auto-guérison : un pod supprimé est recréé
kubectl -n iris get pods -l app=model-service
$pod = kubectl -n iris get pods -l app=model-service -o jsonpath="{.items[0].metadata.name}"
kubectl -n iris delete pod $pod
kubectl -n iris get pods -l app=model-service
kubectl -n iris get events --sort-by=.lastTimestamp | Select-Object -Last 6

# B - un conteneur arrêté est redémarré dans le même pod
$pod = kubectl -n iris get pods -l app=model-service -o jsonpath="{.items[0].metadata.name}"
kubectl -n iris exec $pod -- python -c "import os, signal; os.kill(1, signal.SIGTERM)"
Start-Sleep -Seconds 5
kubectl -n iris get pod $pod

# C - persistance : la base est recréée, les données restent
Invoke-RestMethod http://localhost:30080/api/stats
kubectl -n iris delete pod db-0
kubectl -n iris get pods -l app=db -w            # Ctrl+C quand db-0 est 1/1
Invoke-RestMethod http://localhost:30080/api/stats

# D - mise à l'échelle et répartition de charge
kubectl -n iris scale deployment backend --replicas=4
kubectl -n iris rollout status deployment/backend
1..12 | ForEach-Object { (Invoke-RestMethod http://localhost:30080/api/live).pod } | Group-Object | Select-Object Count, Name

# E - panne du service modèle
kubectl -n iris scale deployment model-service --replicas=0
try { Invoke-RestMethod http://localhost:30080/api/health } catch { $_.ErrorDetails.Message }
$body = '{"sepal_length":5.1,"sepal_width":3.5,"petal_length":1.4,"petal_width":0.2}'
try { Invoke-RestMethod -Method Post -Uri http://localhost:30080/api/predict -ContentType "application/json" -Body $body } catch { $_.Exception.Response.StatusCode.value__; $_.ErrorDetails.Message }
Invoke-RestMethod "http://localhost:30080/api/history?limit=2"
kubectl -n iris scale deployment model-service --replicas=2
kubectl -n iris rollout status deployment/model-service
Invoke-RestMethod http://localhost:30080/api/health

# F - retour à l'état décrit dans les fichiers
kubectl apply -k k8s
kubectl -n iris get deployments
```

**🐧 Sur Ubuntu (bash)** (si c'est un nouveau terminal : `export BASE_URL="http://$(minikube ip):30080"`) :

```bash
# A - auto-guérison : un pod supprimé est recréé
kubectl -n iris get pods -l app=model-service
pod=$(kubectl -n iris get pods -l app=model-service -o jsonpath='{.items[0].metadata.name}')
kubectl -n iris delete pod "$pod"
kubectl -n iris get pods -l app=model-service
kubectl -n iris get events --sort-by=.lastTimestamp | tail -n 6

# B - un conteneur arrêté est redémarré dans le même pod
pod=$(kubectl -n iris get pods -l app=model-service -o jsonpath='{.items[0].metadata.name}')
kubectl -n iris exec "$pod" -- python -c "import os, signal; os.kill(1, signal.SIGTERM)"
sleep 5
kubectl -n iris get pod "$pod"

# C - persistance : la base est recréée, les données restent
curl -s "$BASE_URL/api/stats"; echo
kubectl -n iris delete pod db-0
kubectl -n iris get pods -l app=db -w            # Ctrl+C quand db-0 est 1/1
curl -s "$BASE_URL/api/stats"; echo

# D - mise à l'échelle et répartition de charge
kubectl -n iris scale deployment backend --replicas=4
kubectl -n iris rollout status deployment/backend
for i in $(seq 12); do
  curl -s "$BASE_URL/api/live" | python3 -c "import json, sys; print(json.load(sys.stdin)['pod'])"
done | sort | uniq -c

# E - panne du service modèle
kubectl -n iris scale deployment model-service --replicas=0
curl -s -w '  -> HTTP %{http_code}\n' "$BASE_URL/api/health"
curl -s -w '  -> HTTP %{http_code}\n' -X POST "$BASE_URL/api/predict" \
  -H "Content-Type: application/json" \
  -d '{"sepal_length":5.1,"sepal_width":3.5,"petal_length":1.4,"petal_width":0.2}'
curl -s "$BASE_URL/api/history?limit=2"; echo
kubectl -n iris scale deployment model-service --replicas=2
kubectl -n iris rollout status deployment/model-service
curl -s "$BASE_URL/api/health"; echo

# F - retour à l'état décrit dans les fichiers
kubectl apply -k k8s
kubectl -n iris get deployments
```

### Résultats attendus

- **A.** Le pod supprimé passe en `Terminating` et un **nouveau** pod (nom différent) apparaît aussitôt ; il y a toujours 2 pods. Les événements montrent `Killing` puis `SuccessfulCreate` et `Started`. La page web n'a pas été interrompue : l'autre copie a répondu.
- **B.** Le **même** pod a `RESTARTS 1` : le conteneur a été relancé, le pod n'a pas été remplacé.
- **C.** `db-0` est recréé **avec le même nom** et rattaché à la même PVC `pgdata-db-0` ; le `total` de `/api/stats` est **identique** avant et après. (Pendant les quelques secondes où la base redémarre, une prédiction renverrait `503 database unavailable`.)
- **D.** 4 pods backend ; les 12 réponses se répartissent entre plusieurs noms de pods différents.
- **E.** Avec 0 copie : `/api/health` renvoie `503` avec `model_service: down` (🪟 dans `ErrorDetails.Message`, 🐧 suivi de `-> HTTP 503`), `/api/predict` renvoie `503 model service unavailable`, mais l'**historique reste accessible** (le backend est toujours prêt, grâce au choix de `/api/live` pour sa readiness). Après le retour à 2 copies, `/api/health` est de nouveau `ok`.
- **F.** `deployment.apps/backend configured` : `kubectl get deployments` affiche de nouveau `2/2` pour le backend.

### Pourquoi est-ce important ?

C'est la différence fondamentale avec Compose : l'état voulu est **maintenu en permanence**, sans intervention humaine. Une panne de pod, la nuit, est réparée en quelques secondes. Et comprendre que `scale` est temporaire alors que le fichier fait foi prépare au GitOps (le dépôt Git comme source de vérité).

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| Le pod recréé reste `Pending` | Ressources insuffisantes sur le nœud | `kubectl -n iris describe pod <pod>` : `Insufficient cpu/memory`. 🪟 Augmentez la mémoire de Docker Desktop · 🐧 `minikube stop` puis `minikube start --cpus=4 --memory=6144` (si le PC le permet) ; ou réduisez `replicas` |
| 🐧 `curl: (3) URL rejected: No host part` | `BASE_URL` vide dans ce terminal | `export BASE_URL="http://$(minikube ip):30080"` |
| D : toujours le même nom de pod | Les autres copies ne sont pas encore prêtes | Attendez `rollout status`, puis relancez |
| C : `total` différent | Prédictions faites entre les deux mesures | Normal si la page web tourne ; refaites le test au calme |
| `exec` : `container not found` | Pod en cours de redémarrage | Attendez quelques secondes, relisez le nom du pod |
| E : le statut reste `degraded` après le retour à 2 copies | Pods modèle encore en démarrage | Attendez `rollout status` |

---

## Tâche 8. Mises à jour progressives, retour arrière et autoscaling

### Objectif

Mettre à jour le modèle de la version 1.0 à la version 2.0 sans coupure, détecter une mauvaise version et revenir en arrière, mettre en place l'autoscaling, puis nettoyer.

### Explication du concept

- **Rolling update** : quand l'image d'un Deployment change, Kubernetes crée un **nouveau ReplicaSet** et remplace les pods un par un. Avec `maxSurge: 1` et `maxUnavailable: 0`, un nouveau pod doit être **prêt** (readiness OK) avant qu'un ancien soit arrêté. Le service n'est jamais interrompu.
- **Historique et retour arrière** : l'ancien ReplicaSet est conservé (`revisionHistoryLimit: 5`). `kubectl rollout undo` revient à la révision précédente en une commande.
- **Mise à jour déclarative ou impérative** : la bonne pratique est de changer la version **dans le fichier** (`newTag` dans `kustomization.yaml`) puis `kubectl apply -k`. `kubectl set image` est utile pour une démonstration rapide, mais crée un écart entre le cluster et le fichier.
- **Protection contre une mauvaise version** : si les nouveaux pods ne deviennent jamais prêts (image introuvable, sonde en échec), le rolling update **s'arrête** et les anciens pods continuent de servir.
- **HorizontalPodAutoscaler (HPA)** : toutes les 15 secondes, il compare la consommation CPU moyenne des pods à la cible (50 % de la `request`, soit 50m) et ajuste `replicas` entre `minReplicas` et `maxReplicas`. Il a besoin de **metrics-server**, qui collecte les mesures de CPU et de mémoire. Il n'est installé par défaut ni dans Docker Desktop ni dans minikube : 🪟 on applique le manifeste officiel et un correctif TLS ; 🐧 on active le module (addon) `metrics-server` de minikube, déjà préconfiguré.

### Instructions pas à pas

- **A.** Passer le modèle en version 2.0 en modifiant `kustomization.yaml`, avec un test de charge en parallèle pour vérifier l'absence d'erreurs.
- **B.** Déployer volontairement une version inexistante, observer le blocage, revenir en arrière.
- **C.** Installer metrics-server, appliquer le HPA et observer la montée puis la baisse du nombre de pods.
- **D.** Nettoyer : supprimer l'application en gardant les données, puis tout supprimer, et versionner avec Git.

### Commandes

**A. Mise à jour 1.0 → 2.0 sans coupure**

Dans un **second terminal**, lancez un trafic continu :

**🪟 Sur Windows (PowerShell) :**

```powershell
python tests/load_test.py --seconds 90 --threads 2
```

**🐧 Sur Ubuntu (bash) :**

```bash
export BASE_URL="http://$(minikube ip):30080"
python3 tests/load_test.py --seconds 90 --threads 2
```

Dans le premier terminal, modifiez `k8s/kustomization.yaml` (sur les deux plateformes) :

```yaml
  - name: iris-model
    newTag: "2.0"
```

puis :

**🪟 🐧 Windows et Ubuntu** (commandes identiques en PowerShell et en bash) :

```powershell
kubectl apply -k k8s
kubectl -n iris rollout status deployment/model-service
kubectl -n iris get replicasets -l app=model-service
kubectl -n iris rollout history deployment/model-service
kubectl -n iris exec deploy/backend -- python -c "import urllib.request; print(urllib.request.urlopen('http://model-service:8000/health').read().decode())"
```

`tests/load_test.py` :

```python
"""Small load generator (standard library only) to watch the autoscaler (HPA) react.

Usage:  python tests/load_test.py                    # 120 s, 8 threads, on http://localhost:30080
        python tests/load_test.py --seconds 300 --threads 16
"""
import argparse
import json
import os
import threading
import time
import urllib.error
import urllib.request

PAYLOAD = json.dumps({"sepal_length": 6.0, "sepal_width": 2.9,
                      "petal_length": 4.5, "petal_width": 1.5}).encode()


def worker(url, deadline, counters, lock):
    while time.time() < deadline:
        req = urllib.request.Request(url, data=PAYLOAD, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                key = "ok" if resp.status == 201 else "error"
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            key = "error"
        with lock:
            counters[key] += 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=os.getenv("BASE_URL", "http://localhost:30080").rstrip("/") + "/api/predict")
    parser.add_argument("--seconds", type=int, default=120)
    parser.add_argument("--threads", type=int, default=8)
    args = parser.parse_args()

    counters, lock = {"ok": 0, "error": 0}, threading.Lock()
    deadline = time.time() + args.seconds
    threads = [threading.Thread(target=worker, args=(args.url, deadline, counters, lock), daemon=True)
               for _ in range(args.threads)]
    print(f"Load test: {args.threads} threads for {args.seconds} s on {args.url}  (Ctrl+C to stop)")
    for t in threads:
        t.start()
    try:
        while any(t.is_alive() for t in threads):
            time.sleep(10)
            with lock:
                print(f"  {time.strftime('%H:%M:%S')}  ok={counters['ok']}  errors={counters['error']}", flush=True)
    except KeyboardInterrupt:
        print("Stopped by the user")
    print(f"TOTAL: ok={counters['ok']} errors={counters['error']}")


if __name__ == "__main__":
    main()
```

**B. Mauvaise version et retour arrière**

**🪟 Sur Windows (PowerShell) :**

```powershell
kubectl -n iris set image deployment/model-service model-service=iris-model:9.9
kubectl -n iris get pods -l app=model-service
kubectl -n iris rollout status deployment/model-service --timeout=30s
Invoke-RestMethod http://localhost:30080/api/health
kubectl -n iris rollout undo deployment/model-service
kubectl -n iris rollout status deployment/model-service
kubectl -n iris get pods -l app=model-service
```

**🐧 Sur Ubuntu (bash) :**

```bash
kubectl -n iris set image deployment/model-service model-service=iris-model:9.9
kubectl -n iris get pods -l app=model-service
kubectl -n iris rollout status deployment/model-service --timeout=30s
curl -s "$BASE_URL/api/health"; echo
kubectl -n iris rollout undo deployment/model-service
kubectl -n iris rollout status deployment/model-service
kubectl -n iris get pods -l app=model-service
```

**C. Autoscaling (HPA)**

`k8s/extras/hpa-model-service.yaml` :

```yaml
# Horizontal Pod Autoscaler: adds / removes model-service pods according to CPU.
# Requires metrics-server (see Tâche 8). Applied separately: kubectl apply -f k8s/extras/hpa-model-service.yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: model-service
  namespace: iris
  labels:
    app.kubernetes.io/part-of: iris-app
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: model-service
  minReplicas: 2
  maxReplicas: 5
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50      # % of the CPU "request" (100m)
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 60  # default 300 s: shortened for the lab
```

`k8s/extras/metrics-server-insecure-tls.json` (🪟 uniquement : Docker Desktop utilise des certificats auto-signés pour les nœuds, metrics-server doit l'accepter) :

```json
[
  {
    "op": "add",
    "path": "/spec/template/spec/containers/0/args/-",
    "value": "--kubelet-insecure-tls"
  }
]
```

Installer metrics-server et appliquer le HPA :

**🪟 Sur Windows (PowerShell) :**

```powershell
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl -n kube-system patch deployment metrics-server --type=json --patch-file k8s/extras/metrics-server-insecure-tls.json
kubectl -n kube-system rollout status deployment/metrics-server
Start-Sleep -Seconds 60
kubectl top nodes
kubectl -n iris top pods

kubectl apply -f k8s/extras/hpa-model-service.yaml
kubectl -n iris get hpa
```

**🐧 Sur Ubuntu (bash) :**

```bash
minikube addons enable metrics-server
kubectl -n kube-system rollout status deployment/metrics-server
sleep 60
kubectl top nodes
kubectl -n iris top pods

kubectl apply -f k8s/extras/hpa-model-service.yaml
kubectl -n iris get hpa
```

Dans le **second terminal**, générez de la charge pendant 3 minutes :

**🪟 Sur Windows (PowerShell) :**

```powershell
python tests/load_test.py --seconds 180 --threads 8
```

**🐧 Sur Ubuntu (bash) :**

```bash
python3 tests/load_test.py --seconds 180 --threads 8
```

Dans le premier terminal, observez (Ctrl+C pour arrêter l'observation), puis, après la fin du test de charge, attendez environ 2 minutes et regardez de nouveau :

**🪟 🐧 Windows et Ubuntu** (commandes identiques en PowerShell et en bash) :

```powershell
kubectl -n iris get hpa model-service -w
kubectl -n iris get hpa,pods -l app=model-service
kubectl -n iris describe hpa model-service
```

**D. Nettoyage et Git**

**🪟 Sur Windows (PowerShell) :**

```powershell
.\scripts\teardown.ps1
kubectl -n iris get all,pvc
.\scripts\deploy.ps1
Invoke-RestMethod http://localhost:30080/api/stats

.\scripts\teardown.ps1 -Purge
kubectl get namespaces

git init
git add .
git status --short
git commit -m "Atelier 06: application Iris sur Kubernetes"
```

**🐧 Sur Ubuntu (bash) :**

```bash
./scripts/teardown.sh
kubectl -n iris get all,pvc
./scripts/deploy.sh
curl -s "$BASE_URL/api/stats"; echo

./scripts/teardown.sh --purge
kubectl get namespaces

git init
git add .
git status --short
git commit -m "Atelier 06: application Iris sur Kubernetes"

# Arrêter le cluster minikube (il garde son état) ; "minikube delete" le supprime entièrement
minikube stop
```

### Résultats attendus

- **A.** `rollout status` affiche `Waiting for deployment "model-service" rollout to finish: 1 out of 2 new replicas have been updated…` puis `successfully rolled out`. Deux ReplicaSets : l'ancien à `0` pods, le nouveau à `2`. L'historique contient 2 révisions. `/health` renvoie `"model": "LogisticRegression"`, `"model_version": "2.0"`, `"test_accuracy": 0.967`. Le test de charge se termine avec **`errors=0`** : la mise à jour n'a provoqué aucune coupure.
- **B.** Un nouveau pod passe en `ErrImagePull` puis `ImagePullBackOff` ; `rollout status` s'arrête avec `error: timed out waiting for the condition`. Les **deux anciens pods restent `Running`** et `/api/health` reste `ok` : la mauvaise version n'a rien cassé. Après `rollout undo`, le pod défaillant disparaît et la version 2.0 tourne de nouveau.
- **C.** `kubectl top` affiche le CPU (en millicores, `m`) et la mémoire des pods. Pendant la charge, la colonne `TARGETS` de l'HPA dépasse `50%` et `REPLICAS` monte (3, 4, jusqu'à 5). Après la charge et la fenêtre de stabilisation (60 s), le nombre redescend à 2. `describe hpa` montre les événements `New size: …; reason: cpu resource utilization (percentage of request) above target`.
- **D.** Après `teardown.ps1` / `teardown.sh` : plus aucun pod ni Service, mais la PVC `pgdata-db-0` existe encore ; après `deploy.ps1`, `/api/stats` renvoie le **même total** qu'avant. Après `teardown.ps1 -Purge` / `teardown.sh --purge` : le namespace `iris` disparaît (avec la PVC). `git status` ne liste pas `k8s/secret.env`. 🐧 `minikube stop` affiche `1 node stopped.`

### Pourquoi est-ce important ?

Mettre à jour un modèle en production est une opération fréquente en MLOps. Kubernetes la rend **sûre** (pas de coupure, blocage automatique d'une version défaillante) et **réversible** (retour arrière en une commande). L'autoscaling adapte la capacité, et donc le coût, à la charge réelle.

### Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| A : `errors` > 0 dans le test de charge | Pas de `preStop` ou pas de readiness | Vérifiez `lifecycle.preStop` et `readinessProbe` dans `20-model-service.yaml` |
| A : le modèle reste en 1.0 | Image `iris-model:2.0` absente ou `newTag` mal écrit | `docker images iris-model` ; vérifiez l'indentation dans `kustomization.yaml` |
| Après B, `kubectl apply -k k8s` remet une autre version | Écart entre le cluster (impératif) et le fichier | Normal : le fichier fait foi. Changez la version **dans** `kustomization.yaml` |
| `kubectl top` : `Metrics API not available` | metrics-server pas encore prêt ou mal configuré | Attendez 1 min ; `kubectl -n kube-system logs deploy/metrics-server`. 🪟 Réappliquez le patch · 🐧 `minikube addons list` doit afficher `metrics-server: enabled` |
| 🪟 `x509: cannot validate certificate` dans les journaux de metrics-server | Correctif TLS non appliqué | Relancez la commande `kubectl -n kube-system patch …` |
| `TARGETS` affiche `<unknown>/50%` | Pas encore de mesures, ou pas de `requests.cpu` | Attendez 1 à 2 min ; vérifiez `resources.requests.cpu` |
| Le nombre de pods ne monte pas | Charge insuffisante | `--threads 16` ; vérifiez avec `kubectl -n iris top pods` |
| Le HPA et `kubectl apply -k` se contredisent sur `replicas` | Les deux pilotent le même champ | Avec un HPA actif, on retire en général `replicas` du manifeste |
| `teardown` : `the namespace … is being terminated` | Suppression en cours | Attendez la fin avant de redéployer |
| 🐧 Après `minikube stop` / `start`, `ErrImagePull` sur les images `iris-*` | Images effacées par un `minikube delete` | `eval $(minikube docker-env)` puis `./scripts/build-images.sh` |

---

## Bilan de l'atelier

### Compétences acquises

- Obtenir un cluster Kubernetes local, sous Windows (Docker Desktop) comme sous Ubuntu (minikube), et piloter les objets avec `kubectl` (`get`, `describe`, `logs`, `exec`, `port-forward`).
- Comprendre le pod et le rôle des contrôleurs (Deployment, ReplicaSet, StatefulSet, Job).
- Décrire une application complète en manifestes assemblés par Kustomize, avec Secret, ConfigMaps, volume persistant et Services.
- Configurer sondes, initContainer, ressources et contexte de sécurité.
- Observer l'automatisation : auto-guérison, persistance, répartition de charge, mise à l'échelle.
- Mettre à jour un modèle sans coupure, bloquer une mauvaise version et revenir en arrière.
- Automatiser les tests dans le cluster (Job) et la capacité (HPA), et scripter tout le cycle de vie.

### Récapitulatif des commandes

| Commande | Rôle |
|---|---|
| 🐧 `minikube start` / `stop` / `delete` / `status` | Démarrer, arrêter, supprimer, vérifier le cluster minikube |
| 🐧 `eval $(minikube docker-env)` | Construire les images dans le moteur Docker de minikube (terminal courant) |
| 🐧 `minikube ip` / `minikube service <svc> -n iris --url` | Adresse du nœud / URL d'un Service NodePort |
| 🐧 `minikube addons enable metrics-server` | Activer metrics-server |
| 🪟 Docker Desktop → Settings → Kubernetes | Activer / réinitialiser le cluster |
| `kubectl get nodes` / `kubectl config current-context` | Vérifier le cluster et le contexte |
| `kubectl apply -f <fichier>` | Créer / mettre à jour les objets d'un fichier |
| `kubectl kustomize k8s` / `kubectl apply -k k8s` | Prévisualiser / appliquer l'ensemble Kustomize |
| `kubectl -n iris get pods [-w] [-o wide] [-l app=…]` | Lister (et suivre) les pods |
| `kubectl -n iris describe pod <pod>` | Détails et **événements** d'un pod |
| `kubectl -n iris logs <pod> [-c conteneur] [--previous]` | Journaux (d'un conteneur, de l'exécution précédente) |
| `kubectl -n iris exec <pod> -- <cmd>` | Exécuter une commande dans un pod |
| `kubectl -n iris port-forward svc/<svc> <local>:<port>` | Accès temporaire à un Service interne |
| `kubectl -n iris scale deployment <nom> --replicas=N` | Changer le nombre de copies |
| `kubectl -n iris rollout status / history / undo deployment/<nom>` | Suivre, lister, annuler une mise à jour |
| `kubectl -n iris set image deployment/<nom> <conteneur>=<image>` | Changer l'image (impératif) |
| `kubectl top nodes` / `kubectl -n iris top pods` | Consommation CPU / mémoire (metrics-server) |
| `kubectl -n iris get hpa [-w]` | État de l'autoscaling |
| `kubectl -n iris get events --sort-by=.lastTimestamp` | Derniers événements du namespace |
| `kubectl delete -k k8s` | Supprimer l'application, **garder** le volume |
| `kubectl delete namespace iris` | Tout supprimer, **données comprises** |

### QCM (10 questions)

**Q1.** Que fait Kubernetes en permanence pour un Deployment ?
- A. Il reconstruit l'image toutes les minutes
- B. Il compare l'état réel à l'état voulu et corrige l'écart (boucle de réconciliation)
- C. Il sauvegarde la base de données
- D. Il supprime les pods inutilisés du PC

**Q2.** Vous supprimez un pod créé par le Deployment `model-service`. Que se passe-t-il ?
- A. Le pod disparaît définitivement
- B. Le Deployment est supprimé
- C. Le ReplicaSet crée un nouveau pod pour revenir à 2 copies
- D. Le nœud redémarre

**Q3.** Pourquoi la base de données est-elle un StatefulSet et non un Deployment ?
- A. Les StatefulSets sont plus rapides
- B. Pour un nom de pod stable (`db-0`) et un volume persistant propre à ce pod
- C. Parce que PostgreSQL l'exige
- D. Pour avoir plusieurs copies identiques sans stockage

**Q4.** Quel est le rôle d'un Service de type ClusterIP ?
- A. Publier l'application sur Internet
- B. Fournir une adresse stable, interne au cluster, qui répartit les requêtes entre les pods prêts
- C. Stocker les secrets
- D. Construire les images

**Q5.** Une `readinessProbe` échoue sur un pod. Quelle est la conséquence ?
- A. Le conteneur est redémarré immédiatement
- B. Le pod est supprimé
- C. Le pod est retiré du Service : il ne reçoit plus de trafic, sans être redémarré
- D. Rien

**Q6.** Pourquoi la readiness du backend utilise-t-elle `/api/live` et non `/api/health` ?
- A. `/api/health` n'existe pas
- B. Pour qu'une panne du modèle ou de la base ne retire pas tous les backends du Service, ce qui couperait toute l'application
- C. `/api/live` est plus sécurisé
- D. Kubernetes interdit `/api/health`

**Q7.** Que contient réellement un Secret Kubernetes par défaut ?
- A. Les valeurs chiffrées par une clé de l'administrateur
- B. Les valeurs encodées en base64, lisibles par quiconque a accès au Secret
- C. Un hachage irréversible
- D. Rien : les valeurs restent sur le PC

**Q8.** Pendant une mise à jour avec `maxUnavailable: 0`, les nouveaux pods ne démarrent pas (`ImagePullBackOff`). Que se passe-t-il ?
- A. L'application est coupée
- B. Les anciens pods sont supprimés quand même
- C. La mise à jour reste bloquée et les anciens pods continuent de servir ; `rollout undo` permet de revenir en arrière
- D. Kubernetes télécharge une autre version au hasard

**Q9.** De quoi l'HorizontalPodAutoscaler a-t-il besoin pour fonctionner sur le CPU ?
- A. D'un volume persistant
- B. De metrics-server et d'une `requests.cpu` déclarée sur les conteneurs
- C. D'un Service NodePort
- D. D'un Job

**Q10.** Quelle commande supprime l'application **en conservant** les données de la base ?
- A. `kubectl delete namespace iris`
- B. `kubectl delete -k k8s` (la PVC `pgdata-db-0` n'est pas supprimée)
- C. `kubectl delete pvc --all -n iris`
- D. `docker compose down -v`

### Questions de réflexion

1. Quelles automatisations Kubernetes apporte-t-il par rapport à Docker Compose ? Lesquelles avez-vous observées, et lesquelles seraient encore plus utiles avec **plusieurs** nœuds ?
2. Expliquez la différence entre redémarrer un **conteneur** (B de la Tâche 7) et recréer un **pod** (A). Dans quels cas chacun se produit-il ?
3. Pourquoi nginx n'a-t-il plus besoin de la directive `resolver` dans Kubernetes, alors qu'elle était nécessaire avec Compose ?
4. Le Secret est encodé en base64. Quelles mesures prendriez-vous en production (chiffrement au repos d'etcd, RBAC, gestionnaire de secrets externe, Sealed Secrets) ?
5. Pourquoi est-il dangereux de faire tourner **plusieurs** copies du StatefulSet PostgreSQL tel qu'il est écrit ? Quelles solutions existent (réplication, opérateurs comme CloudNativePG, base managée) ?
6. Le modèle est intégré à l'image. Quels avantages et inconvénients par rapport à un modèle téléchargé au démarrage depuis un registre de modèles (MLflow, stockage objet) ? Comment feriez-vous un déploiement **canary** (10 % du trafic sur la version 2.0) ?

### Exercice final : un CronJob de surveillance

Ajoutez un **CronJob** qui interroge l'application toutes les 2 minutes et écrit les statistiques dans ses journaux, comme le ferait une tâche de surveillance planifiée.

1. Créez `k8s/extras/stats-cronjob.yaml` en complétant les `TODO` :
   ```yaml
   apiVersion: batch/v1
   kind: CronJob
   metadata:
     name: stats-report
     namespace: iris
   spec:
     schedule: "TODO"                 # toutes les 2 minutes (syntaxe cron)
     successfulJobsHistoryLimit: 3
     failedJobsHistoryLimit: 1
     jobTemplate:
       spec:
         backoffLimit: 0
         template:
           spec:
             restartPolicy: Never
             containers:
               - name: report
                 image: iris-backend:1.0
                 imagePullPolicy: IfNotPresent
                 command:
                   - python
                   - -c
                   - |
                     import json, urllib.request
                     # TODO : appeler http://backend:5000/api/stats et afficher le résultat
   ```
2. Appliquez-le, puis vérifiez avec `kubectl -n iris get cronjobs,jobs,pods` qu'un Job est créé toutes les 2 minutes.
3. Faites quelques prédictions depuis l'interface web, puis lisez les journaux du dernier Job (`kubectl -n iris logs job/<nom>`) : le total doit augmenter.
4. Suspendez le CronJob sans le supprimer et vérifiez qu'aucun nouveau Job n'apparaît. La commande est la même sur 🪟 Windows et 🐧 Ubuntu : `kubectl -n iris patch cronjob stats-report -p "{spec: {suspend: true}}"`.
5. **Bonus :** ajoutez dans le backend un champ `version` à `/api/live`, construisez `iris-backend:1.1` (🪟 `docker build -t iris-backend:1.1 app/backend` ; 🐧 la même commande après `eval $(minikube docker-env)`), déployez-le en modifiant **uniquement** `kustomization.yaml`, et vérifiez qu'aucune erreur n'apparaît avec `load_test.py` pendant la mise à jour.
6. **À rendre :** le fichier `stats-cronjob.yaml`, la sortie de `kubectl -n iris get cronjobs,jobs`, les journaux d'un Job, et la sortie de `kubectl -n iris rollout history deployment/model-service`.

---

## Corrigé du QCM

| Q | Réponse | Explication |
|---|---|---|
| 1 | **B** | Les contrôleurs ramènent sans cesse l'état réel vers l'état décrit dans les manifestes. |
| 2 | **C** | Le ReplicaSet maintient le nombre de copies demandé : un pod supprimé est remplacé. |
| 3 | **B** | Le StatefulSet donne une identité stable et un volume propre à chaque pod, indispensables à une base. |
| 4 | **B** | Le Service ClusterIP est une adresse interne stable avec répartition de charge entre les pods prêts. |
| 5 | **C** | La readiness contrôle le trafic ; c'est la liveness qui provoque un redémarrage. |
| 6 | **B** | Une readiness dépendante d'autres services propage une panne locale à toute l'application. |
| 7 | **B** | Base64 est un encodage, pas un chiffrement : l'accès au Secret donne accès à la valeur. |
| 8 | **C** | Avec `maxUnavailable: 0`, aucun ancien pod n'est arrêté tant qu'un nouveau n'est pas prêt. |
| 9 | **B** | L'HPA lit les mesures de metrics-server et calcule un pourcentage de la `request` CPU. |
| 10 | **B** | Les PVC créées par `volumeClaimTemplates` ne sont pas supprimées avec le StatefulSet ; supprimer le namespace, si. |

---

## Fin de l'atelier

- [ ] Le cluster est actif : 🪟 Kubernetes dans Docker Desktop, contexte `docker-desktop` · 🐧 `minikube status` en `Running`, contexte `minikube`.
- [ ] Les quatre images `iris-*` sont construites (dont `iris-model:2.0`).
- [ ] Tous les pods du namespace `iris` sont `Running` et `READY`, l'application répond sur 🪟 `http://localhost:30080` ou 🐧 `http://<IP minikube>:30080`.
- [ ] `smoke_test.py` passe depuis le PC et dans le cluster (Job `Completed`).
- [ ] Vous avez observé l'auto-guérison (pod recréé, conteneur redémarré) et la persistance (`db-0` supprimé, données conservées).
- [ ] Vous avez mis le modèle à jour en 2.0 sans erreur, puis bloqué et annulé une mauvaise version.
- [ ] Vous avez vu l'HPA ajouter puis retirer des pods.
- [ ] `k8s/secret.env` n'est pas dans Git.
- [ ] Le cluster est nettoyé : 🪟 `teardown.ps1` (ou `teardown.ps1 -Purge` pour tout effacer), puis, pour libérer la mémoire, désactivation de Kubernetes dans Docker Desktop · 🐧 `teardown.sh` (ou `teardown.sh --purge`), puis `minikube stop`.
