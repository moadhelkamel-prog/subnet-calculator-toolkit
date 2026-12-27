# Subnet Calculator Toolkit — calcul de sous-réseaux IPv4

Petit outil en ligne de commande, en Python, pour calculer des sous-réseaux
IPv4 : informations d'un réseau en notation CIDR, test d'appartenance d'une
adresse, et découpage VLSM.

**Auteur :** Moadh EL KAMEL — étudiant en Bachelor Cybersécurité et
Technologie Cloud (CSTC) à l'EST Sidi Bennour (Université Chouaib Doukkali).

> **Projet personnel d'apprentissage.** Je l'ai écrit pour pratiquer les
> notions de réseaux vues en cours (adressage IPv4, masques, CIDR, VLSM) et
> pour m'entraîner à écrire du Python propre et testé. Ce n'est pas un outil
> de production : les calculs sont volontairement écrits « à la main », bit
> à bit, pour comprendre ce qui se passe sous le capot.

## Objectif

Savoir faire à la main — puis automatiser — les calculs de base d'un plan
d'adressage IPv4 :

- retrouver l'adresse réseau et l'adresse broadcast à partir d'une adresse
  quelconque et d'un préfixe ;
- déterminer la plage d'adresses utilisables et le nombre d'hôtes ;
- vérifier si une adresse appartient à un sous-réseau donné ;
- découper un réseau en sous-réseaux de tailles différentes (VLSM) en
  fonction du nombre d'hôtes demandés, sans gaspiller d'adresses.

Le module standard `ipaddress` n'est utilisé que pour valider le format des
adresses saisies. Tous les calculs (masque, ET/OU logiques, alignement des
blocs VLSM) sont implémentés explicitement dans `subnet_toolkit.py`.

## Fonctionnalités

Trois sous-commandes :

| Commande | Rôle |
|---|---|
| `info <CIDR>` | Adresse réseau, broadcast, masque, masque inverse (wildcard), première/dernière adresse utilisable, nombre d'hôtes, adresse privée (RFC 1918) ou publique. Gère les cas particuliers `/31` (lien point à point, RFC 3021) et `/32` (une seule adresse). |
| `contains <CIDR> <IP>` | Répond Oui/Non : l'adresse IP appartient-elle au réseau ? |
| `vlsm <CIDR de base> <hôtes...>` | Découpe le réseau de base en sous-réseaux VLSM, du plus grand au plus petit, et affiche un tableau : sous-réseau/CIDR, plage utilisable, broadcast, hôtes demandés vs hôtes disponibles. Erreur claire si les demandes ne tiennent pas dans le réseau de base. |

## Installation

Aucune dépendance externe : Python 3.10 ou plus récent suffit (bibliothèque
standard uniquement).

```bash
git clone <url-du-depot>
cd subnet-calculator-toolkit
python3 subnet_toolkit.py --help
```

## Utilisation

```bash
# Détails d'un sous-réseau (l'adresse n'a pas besoin d'être l'adresse réseau)
python3 subnet_toolkit.py info 192.168.1.10/24

# Une adresse appartient-elle à un réseau ?
python3 subnet_toolkit.py contains 192.168.1.0/24 192.168.1.42

# Découpage VLSM : 4 sous-réseaux de 50, 20, 10 et 2 hôtes dans un /24
python3 subnet_toolkit.py vlsm 192.168.1.0/24 50 20 10 2
```

## Exemple travaillé réel

Sorties réelles du programme (copiées telles quelles depuis le terminal).

### `info`

```console
$ python3 subnet_toolkit.py info 192.168.1.10/24
Adresse saisie                   : 192.168.1.10/24
Adresse réseau                   : 192.168.1.0/24
Adresse broadcast                : 192.168.1.255
Masque de sous-réseau            : 255.255.255.0
Masque inverse (wildcard)        : 0.0.0.255
Première adresse utilisable      : 192.168.1.1
Dernière adresse utilisable      : 192.168.1.254
Nombre total d'adresses          : 256
Hôtes utilisables                : 254
Type d'adresse                   : privée (RFC 1918)
```

### `contains`

```console
$ python3 subnet_toolkit.py contains 192.168.1.0/24 192.168.1.42
Oui : 192.168.1.42 appartient au réseau 192.168.1.0/24.
$ python3 subnet_toolkit.py contains 192.168.1.0/24 192.168.2.1
Non : 192.168.2.1 n'appartient pas au réseau 192.168.1.0/24.
```

### `vlsm`

Demande : découper `192.168.1.0/24` en sous-réseaux de 50, 20, 10 et 2 hôtes.
Le programme trie les demandes de la plus grande à la plus petite, choisit
pour chacune le plus petit bloc qui suffit (50 hôtes → bloc de 64 adresses,
soit un `/26` avec 62 hôtes utilisables, etc.), puis les place à la suite
les uns des autres :

```console
$ python3 subnet_toolkit.py vlsm 192.168.1.0/24 50 20 10 2
Réseau de base : 192.168.1.0/24 (256 adresses, masque 255.255.255.0)
Découpage VLSM (plus grand sous-réseau d'abord) :

#   Hôtes demandés  Sous-réseau (CIDR)   Plage utilisable                  Broadcast        Hôtes disponibles
-------------------------------------------------------------------------------------------------------------
1   50              192.168.1.0/26       192.168.1.1 - 192.168.1.62        192.168.1.63     62
2   20              192.168.1.64/27      192.168.1.65 - 192.168.1.94       192.168.1.95     30
3   10              192.168.1.96/28      192.168.1.97 - 192.168.1.110      192.168.1.111    14
4   2               192.168.1.112/30     192.168.1.113 - 192.168.1.114     192.168.1.115    2

Adresses utilisées : 116 / 256 (reste 140 adresses libres)
```

Si les demandes dépassent la capacité du réseau de base, le programme
s'arrête avec une erreur explicite (code de sortie 1) :

```console
$ python3 subnet_toolkit.py vlsm 192.168.1.0/24 200 100
Erreur : Impossible d'allouer un sous-réseau pour 100 hôtes (bloc de 128 adresses, /25) : il ne reste pas assez de place dans 192.168.1.0/24 (256 adresses au total).
```

## Tests

Tests unitaires avec `unittest` (bibliothèque standard), dans
`tests/test_subnet_toolkit.py` : valeurs connues pour `info`
(`192.168.1.10/24`, `10.0.0.0/30`, cas `/31` et `/32`), `contains`
vrai/faux, allocation VLSM exacte pour l'exemple ci-dessus, et erreur en
cas de dépassement de capacité.

```bash
python3 -m unittest discover -s tests -v
```

## Ce que j'ai appris

- Une adresse IPv4 se manipule bien mieux comme un entier de 32 bits :
  l'adresse réseau est un ET logique avec le masque, le broadcast un OU
  logique avec le masque inverse.
- Le nombre d'hôtes utilisables (`2^(32-préfixe) - 2`) vient des deux
  adresses réservées (réseau et broadcast) — et les cas `/31` (RFC 3021,
  liens point à point) et `/32` (route hôte) sont des exceptions à connaître.
- En VLSM, l'ordre compte : allouer les plus grands sous-réseaux d'abord
  garde chaque bloc aligné sur un multiple de sa taille et évite de
  fragmenter l'espace d'adressage.
- Écrire les tests avant de faire confiance au résultat : comparer la sortie
  du programme à des valeurs calculées à la main (par exemple le découpage
  50/20/10/2) permet de vérifier le code au lieu de le croire sur parole.
- Structurer une CLI avec `argparse` et des sous-commandes, et séparer les
  fonctions de calcul (testables) de l'affichage.

## Limites

- IPv4 uniquement ; pas d'IPv6.
- Le VLSM suit la convention classique « adresse réseau + broadcast
  réservés » : une demande de 2 hôtes donne donc un `/30`, pas un `/31`.
- La distinction privée/publique couvre les plages RFC 1918
  (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) ; les plages spéciales
  (loopback, link-local, multicast…) ne sont pas distinguées.
- Pas d'interface graphique ni d'export : sortie texte dans le terminal
  uniquement.

## Structure du projet

```
subnet-calculator-toolkit/
├── subnet_toolkit.py            # CLI + fonctions de calcul
├── tests/
│   └── test_subnet_toolkit.py   # tests unitaires (unittest)
├── README.md
├── LICENSE
└── .gitignore
```

## Licence

MIT — voir le fichier [LICENSE](LICENSE).
