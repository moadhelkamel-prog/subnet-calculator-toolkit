#!/usr/bin/env python3
"""
subnet_toolkit.py — Boîte à outils de calcul de sous-réseaux IPv4.

Projet personnel d'apprentissage (réseaux) : les calculs sont faits
explicitement, bit à bit, à partir de la notation CIDR. Le module
standard ``ipaddress`` n'est utilisé que pour valider le format des
adresses saisies, pas pour faire les calculs à notre place.

Sous-commandes :
    info     <CIDR>              Détails d'un sous-réseau
    contains <CIDR> <IP>         L'adresse IP appartient-elle au réseau ?
    vlsm     <CIDR de base> <hôtes...>   Découpage VLSM (plus grand d'abord)

Exemples :
    python3 subnet_toolkit.py info 192.168.1.10/24
    python3 subnet_toolkit.py contains 192.168.1.0/24 192.168.1.42
    python3 subnet_toolkit.py vlsm 192.168.1.0/24 50 20 10 2
"""

from __future__ import annotations

import argparse
import ipaddress
import sys

IPV4_BITS = 32
MAX_IPV4 = (1 << IPV4_BITS) - 1  # 0xFFFFFFFF


# ---------------------------------------------------------------------------
# Conversions et masques : la logique de base, écrite à la main
# ---------------------------------------------------------------------------

def ip_to_int(ip: str) -> int:
    """Convertit une adresse IPv4 pointée en entier 32 bits.

    Exemple : "192.168.1.10" -> (192 << 24) | (168 << 16) | (1 << 8) | 10.
    ``ipaddress`` sert uniquement à valider le format.
    """
    ipaddress.IPv4Address(ip)  # validation du format (lève ValueError si invalide)
    octets = ip.split(".")
    value = 0
    for octet in octets:
        value = (value << 8) | int(octet)
    return value


def int_to_ip(value: int) -> str:
    """Convertit un entier 32 bits en adresse IPv4 pointée."""
    if not 0 <= value <= MAX_IPV4:
        raise ValueError(f"Valeur hors plage IPv4 : {value}")
    return ".".join(str((value >> shift) & 0xFF) for shift in (24, 16, 8, 0))


def mask_from_prefix(prefix: int) -> int:
    """Masque de sous-réseau (entier) pour une longueur de préfixe donnée.

    /24 -> 11111111.11111111.11111111.00000000 -> 255.255.255.0
    """
    if not 0 <= prefix <= IPV4_BITS:
        raise ValueError(f"Longueur de préfixe invalide : /{prefix} (attendu 0 à 32)")
    if prefix == 0:
        return 0
    return (MAX_IPV4 << (IPV4_BITS - prefix)) & MAX_IPV4


def parse_cidr(cidr: str) -> tuple[int, int]:
    """Analyse "adresse/préfixe" et renvoie (adresse en entier, préfixe).

    L'adresse n'a pas besoin d'être l'adresse réseau : 192.168.1.10/24
    est accepté, l'adresse réseau sera calculée ensuite.
    """
    if "/" not in cidr:
        raise ValueError(f"Notation CIDR attendue (ex. 192.168.1.0/24), reçu : {cidr!r}")
    ip_part, _, prefix_part = cidr.partition("/")
    try:
        prefix = int(prefix_part)
    except ValueError:
        raise ValueError(f"Préfixe invalide dans {cidr!r} : {prefix_part!r} n'est pas un nombre") from None
    if not 0 <= prefix <= IPV4_BITS:
        raise ValueError(f"Longueur de préfixe invalide : /{prefix} (attendu 0 à 32)")
    return ip_to_int(ip_part.strip()), prefix


def is_private(ip_int: int) -> bool:
    """Vrai si l'adresse est dans une plage privée RFC 1918.

    Plages privées : 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16.
    Le test se fait en masquant l'adresse et en comparant à la base.
    """
    private_ranges = (
        (ip_to_int("10.0.0.0"), 8),
        (ip_to_int("172.16.0.0"), 12),
        (ip_to_int("192.168.0.0"), 16),
    )
    return any(ip_int & mask_from_prefix(prefix) == base for base, prefix in private_ranges)


# ---------------------------------------------------------------------------
# info
# ---------------------------------------------------------------------------

def subnet_info(cidr: str) -> dict:
    """Calcule les informations d'un sous-réseau à partir de sa notation CIDR.

    Cas particuliers :
    - /31 : lien point à point (RFC 3021) — les 2 adresses sont utilisables,
      il n'y a ni adresse réseau ni broadcast réservés.
    - /32 : une seule adresse (route hôte) — réseau = broadcast = l'adresse.
    - /0 à /30 : cas classique, réseau et broadcast réservés,
      hôtes utilisables = 2^(32-préfixe) - 2.
    """
    ip_int, prefix = parse_cidr(cidr)
    mask = mask_from_prefix(prefix)
    wildcard = MAX_IPV4 ^ mask  # inverse du masque, bit à bit

    network = ip_int & mask           # ET logique : on garde les bits réseau
    broadcast = network | wildcard    # OU logique : bits hôte à 1
    total_addresses = 1 << (IPV4_BITS - prefix)

    if prefix == 32:
        first_host = last_host = network
        usable_hosts = 1
    elif prefix == 31:
        first_host, last_host = network, broadcast
        usable_hosts = 2
    else:
        first_host = network + 1
        last_host = broadcast - 1
        usable_hosts = total_addresses - 2

    return {
        "input": cidr,
        "address": int_to_ip(ip_int),
        "prefix": prefix,
        "network": int_to_ip(network),
        "broadcast": int_to_ip(broadcast),
        "netmask": int_to_ip(mask),
        "wildcard": int_to_ip(wildcard),
        "first_host": int_to_ip(first_host),
        "last_host": int_to_ip(last_host),
        "total_addresses": total_addresses,
        "usable_hosts": usable_hosts,
        "is_private": is_private(network),
    }


def format_info(info: dict) -> str:
    kind = "privée (RFC 1918)" if info["is_private"] else "publique"
    rows = [
        ("Adresse saisie", f"{info['address']}/{info['prefix']}"),
        ("Adresse réseau", f"{info['network']}/{info['prefix']}"),
        ("Adresse broadcast", info["broadcast"]),
        ("Masque de sous-réseau", info["netmask"]),
        ("Masque inverse (wildcard)", info["wildcard"]),
        ("Première adresse utilisable", info["first_host"]),
        ("Dernière adresse utilisable", info["last_host"]),
        ("Nombre total d'adresses", str(info["total_addresses"])),
        ("Hôtes utilisables", str(info["usable_hosts"])),
        ("Type d'adresse", kind),
    ]
    lines = [f"{label:<32} : {value}" for label, value in rows]
    if info["prefix"] == 31:
        lines.append("Note : /31 = lien point à point (RFC 3021), les 2 adresses sont utilisables.")
    elif info["prefix"] == 32:
        lines.append("Note : /32 = une seule adresse (route hôte).")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# contains
# ---------------------------------------------------------------------------

def contains(cidr: str, ip: str) -> bool:
    """Vrai si ``ip`` appartient au réseau ``cidr``.

    Principe : on applique le masque aux deux adresses ; si les parties
    réseau sont identiques, l'adresse est dans le sous-réseau.
    """
    network_base, prefix = parse_cidr(cidr)
    mask = mask_from_prefix(prefix)
    return (ip_to_int(ip) & mask) == (network_base & mask)


# ---------------------------------------------------------------------------
# vlsm
# ---------------------------------------------------------------------------

def block_size_for_hosts(hosts_needed: int) -> int:
    """Plus petite taille de bloc (puissance de 2) pouvant accueillir les hôtes.

    On compte l'adresse réseau et le broadcast : il faut
    taille_du_bloc - 2 >= hôtes demandés. Ex. 50 hôtes -> bloc de 64 (/26,
    62 hôtes utilisables) ; 2 hôtes -> bloc de 4 (/30, 2 hôtes utilisables).
    """
    if hosts_needed < 1:
        raise ValueError(f"Le nombre d'hôtes doit être >= 1, reçu : {hosts_needed}")
    size = 4  # plus petit bloc classique : /30
    while size - 2 < hosts_needed:
        size <<= 1
    return size


def allocate_vlsm(base_cidr: str, hosts_list: list[int]) -> list[dict]:
    """Découpe le réseau de base en sous-réseaux VLSM.

    Les demandes sont traitées de la plus grande à la plus petite : c'est
    ce qui évite le gaspillage et garde chaque bloc aligné sur sa taille.
    Lève ValueError si l'ensemble ne tient pas dans le réseau de base.
    """
    if not hosts_list:
        raise ValueError("Il faut au moins une demande d'hôtes (ex. vlsm 192.168.1.0/24 50 20 10).")

    base_ip, base_prefix = parse_cidr(base_cidr)
    base_mask = mask_from_prefix(base_prefix)
    base_network = base_ip & base_mask
    base_size = 1 << (IPV4_BITS - base_prefix)
    base_end = base_network + base_size  # première adresse après le réseau de base

    allocations = []
    cursor = base_network  # prochaine adresse libre

    for hosts_needed in sorted(hosts_list, reverse=True):
        size = block_size_for_hosts(hosts_needed)
        prefix = IPV4_BITS - (size.bit_length() - 1)

        # Alignement : un bloc doit commencer sur un multiple de sa taille.
        # (Avec un tri décroissant depuis une base alignée, c'est déjà le cas,
        # mais on le vérifie explicitement.)
        if cursor % size != 0:
            cursor += size - (cursor % size)

        if cursor + size > base_end:
            raise ValueError(
                f"Impossible d'allouer un sous-réseau pour {hosts_needed} hôtes "
                f"(bloc de {size} adresses, /{prefix}) : il ne reste pas assez de place "
                f"dans {int_to_ip(base_network)}/{base_prefix} "
                f"({base_size} adresses au total)."
            )

        network = cursor
        broadcast = network + size - 1
        allocations.append({
            "hosts_needed": hosts_needed,
            "network": int_to_ip(network),
            "prefix": prefix,
            "cidr": f"{int_to_ip(network)}/{prefix}",
            "netmask": int_to_ip(mask_from_prefix(prefix)),
            "first_host": int_to_ip(network + 1),
            "last_host": int_to_ip(broadcast - 1),
            "broadcast": int_to_ip(broadcast),
            "usable_hosts": size - 2,
            "total_addresses": size,
        })
        cursor += size

    return allocations


def format_vlsm(base_cidr: str, allocations: list[dict]) -> str:
    base = subnet_info(base_cidr)
    lines = [
        f"Réseau de base : {base['network']}/{base['prefix']} "
        f"({base['total_addresses']} adresses, masque {base['netmask']})",
        f"Découpage VLSM (plus grand sous-réseau d'abord) :",
        "",
    ]
    header = (
        f"{'#':<3} {'Hôtes demandés':<15} {'Sous-réseau (CIDR)':<20} "
        f"{'Plage utilisable':<33} {'Broadcast':<16} {'Hôtes disponibles'}"
    )
    lines.append(header)
    lines.append("-" * len(header))
    for i, alloc in enumerate(allocations, start=1):
        plage = f"{alloc['first_host']} - {alloc['last_host']}"
        lines.append(
            f"{i:<3} {alloc['hosts_needed']:<15} {alloc['cidr']:<20} "
            f"{plage:<33} {alloc['broadcast']:<16} {alloc['usable_hosts']}"
        )
    used = sum(a["total_addresses"] for a in allocations)
    lines.append("")
    lines.append(
        f"Adresses utilisées : {used} / {base['total_addresses']} "
        f"(reste {base['total_addresses'] - used} adresses libres)"
    )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Interface en ligne de commande
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="subnet_toolkit.py",
        description="Boîte à outils de calcul de sous-réseaux IPv4 (info, contains, vlsm).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_info = subparsers.add_parser("info", help="Détails d'un sous-réseau (ex. info 192.168.1.10/24)")
    p_info.add_argument("cidr", help="Adresse en notation CIDR, ex. 192.168.1.10/24")

    p_contains = subparsers.add_parser("contains", help="Tester si une IP est dans un réseau")
    p_contains.add_argument("cidr", help="Réseau en notation CIDR, ex. 192.168.1.0/24")
    p_contains.add_argument("ip", help="Adresse IP à tester, ex. 192.168.1.42")

    p_vlsm = subparsers.add_parser("vlsm", help="Découpage VLSM d'un réseau de base")
    p_vlsm.add_argument("cidr", help="Réseau de base en notation CIDR, ex. 192.168.1.0/24")
    p_vlsm.add_argument("hosts", nargs="+", type=int,
                        help="Nombre d'hôtes par sous-réseau, ex. 50 20 10 2")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "info":
            print(format_info(subnet_info(args.cidr)))
        elif args.command == "contains":
            result = contains(args.cidr, args.ip)
            network = subnet_info(args.cidr)
            if result:
                print(f"Oui : {args.ip} appartient au réseau {network['network']}/{network['prefix']}.")
            else:
                print(f"Non : {args.ip} n'appartient pas au réseau {network['network']}/{network['prefix']}.")
        elif args.command == "vlsm":
            allocations = allocate_vlsm(args.cidr, args.hosts)
            print(format_vlsm(args.cidr, allocations))
    except ValueError as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
