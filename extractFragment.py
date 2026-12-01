import json
import time
from collections import defaultdict, deque
from pathlib import Path

import lightrdf

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"

SCHEMA = str(DATA_DIR / "yago-schema.ttl")
TAXONOMY = str(DATA_DIR / "yago-taxonomy.ttl")
FACTS = str(DATA_DIR / "yago-facts.ttl")

SIGNATURE_FILE = DATA_DIR / "signature.json" # CHANGE

SUBCLASS = "<http://www.w3.org/2000/01/rdf-schema#subClassOf>"
TYPE = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"


def load_signature(signature_file: str = SIGNATURE_FILE):
    with open(signature_file, encoding="utf-8") as f:
        return json.load(f)


def write_custom_schema(signature, out_file):
    concept_names = set(signature["domain_classes"])
    concept_names.update(set(signature["neighbor_classes"]))

    with open(out_file, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0"?>\n')

        f.write("""<rdf:RDF
 xmlns="http://www.w3.org/2002/07/owl#"
 xml:base="http://www.w3.org/2002/07/owl"
 xmlns:owl="http://www.w3.org/2002/07/owl#"
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
 xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#">\n\n""")

        f.write("<Ontology/>\n\n")

        f.write("<!-- Classes -->\n")
        f.writelines(
            f'<Class rdf:about="{concept.strip("<>")}"/>\n'
            for concept in sorted(concept_names)
        )

        f.write("\n<!-- Object Properties -->\n")
        f.writelines(
            f'<ObjectProperty rdf:about="{role.strip("<>")}"/>\n'
            for role in sorted(signature["role_names"])
        )

        f.write("\n</rdf:RDF>\n")


def clean_name(uri: str):
    return (
        uri.replace("<http://yago-knowledge.org/resource/", "")
        .replace("<http://schema.org/", "")
        .replace(">", "")
    )


def load_taxonomy():
    parser = lightrdf.Parser()

    children = defaultdict(set)
    parents = defaultdict(set)

    for s, p, o in parser.parse(TAXONOMY):
        if p == SUBCLASS:
            children[o].add(s)
            parents[s].add(o)

    return children, parents


def collect_subclasses(target_class, children):
    subclasses = set()
    queue = deque([target_class])

    while queue:
        current = queue.popleft()

        for child in children[current]:
            if child not in subclasses:
                subclasses.add(child)
                queue.append(child)

    return subclasses


def collect_superclasses(target_class, parents):
    superclasses = set()
    queue = deque([target_class])

    while queue:
        current = queue.popleft()

        for parent in parents[current]:
            if parent not in superclasses:
                superclasses.add(parent)
                queue.append(parent)

    return superclasses


def determine_most_general_class(target_class, parents, top_level_classes, thing):
    superclasses = collect_superclasses(target_class, parents)

    for cls in top_level_classes:
        if cls in superclasses:
            return cls

    print(f"[WARN] No top-level class found for {target_class}")
    return thing


def extract(only_essential_roles: bool = False):
    total_start = time.perf_counter()

    signature = load_signature()

    domain_signature = set(signature["domain_signature"])

    OUTPUT_DIR.mkdir(exist_ok=True)

    children, _ = load_taxonomy()

    subclasses = set()
    for concept_name in domain_signature:
        subclasses |= collect_subclasses(concept_name, children)

    domain_classes = subclasses | domain_signature
    domain = set()

    rdf_parser = lightrdf.Parser()

    result_file = open(OUTPUT_DIR / "result.nt", "w", encoding="utf-8")

    written = 0

    def write(subj: str, pred: str, obj: str):
        nonlocal written
        written += 1

        result_file.write(f"{subj} {pred} {obj} .\n")

    # Part 1: SCHEMA
    print("Processing yago-schema.ttl")
    start = time.perf_counter()
    for subj, pred, obj in rdf_parser.parse(SCHEMA):
        if not ("shacl" in pred or "shacl" in obj):
            write(subj, pred, obj)
    print(f"Done ({time.perf_counter() - start:.2f}s)")

    # Part 2: TAXONOMY
    print("Processing yago-taxonomy.ttl")
    start = time.perf_counter()
    for subj, pred, obj in rdf_parser.parse(TAXONOMY, base_iri=None):
        if not ("shacl" in pred or "shacl" in obj):
            write(subj, pred, obj)
    print(f"Done ({time.perf_counter() - start:.2f}s)")

    # Part 3: FACTS
    # 3.1:
    print(
        "Processing yago-facts.ttl == First Pass: Gather Domain Elements for the domain signature"
    )
    start = time.perf_counter()
    for subj, pred, obj in rdf_parser.parse(FACTS):
        if pred != TYPE:
            continue

        if obj in domain_classes:
            domain.add(subj)
    print(f"Done ({time.perf_counter() - start:.2f}s)")
    print(f"Collected {len(domain)} Domain-Elements")

    # 3.2: Gather neighbors of our sampled domain
    print(
        "Processing yago-facts.ttl == Second Pass: Gather neighbors and role_names of the domain elements"
    )
    start = time.perf_counter()

    neighbors = set()
    role_names = set()
    unwanted_roles = set(signature["unwanted_roles"])

    for subj, pred, obj in rdf_parser.parse(FACTS):
        if pred == TYPE or pred in unwanted_roles or (only_essential_roles and pred not in signature["essential_roles"]):
            continue
        elif subj in domain and obj in domain:
            role_names.add(pred)
            continue
        elif subj in domain and obj not in domain:
            neighbors.add(obj)
            role_names.add(pred)
        elif subj not in domain and obj in domain:
            neighbors.add(subj)
            role_names.add(pred)

    final_domain = domain | neighbors

    print(f"Done ({time.perf_counter() - start:.2f}s)")
    print(f"Collected {len(neighbors)} neigbors and {len(role_names)} role_names")

    neighbor_classes = set()
    # 3.3: Write the triples to both .nt files
    print(
        "Processing yago-facts.ttl == Third Pass: Write relevant triples to result.nt"
    )
    start = time.perf_counter()
    for subj, pred, obj in rdf_parser.parse(FACTS):
        if pred in role_names:
            if subj in final_domain and obj in final_domain:
                write(subj, pred, obj)

        elif pred == TYPE and subj in final_domain:
            write(subj, pred, obj)
            if obj not in domain_classes:
                neighbor_classes.add(obj)

    print(f"Done ({time.perf_counter() - start:.2f}s)")

    result_file.close()

    output_signature = {
        "target_concept": signature["target_concept"],
        "domain_signature": signature["domain_signature"],
        "domain_classes": sorted(domain_classes),
        "neighbor_classes": sorted(neighbor_classes),
        "role_names": sorted(role_names),
        "top_level_classes": signature["top_level_classes"],
        "thing": signature["thing"]
    }

    with open(OUTPUT_DIR / "signature.json", "w", encoding="utf-8") as f:
        json.dump(output_signature, f, indent=4, ensure_ascii=False)

    write_custom_schema(output_signature, out_file=OUTPUT_DIR / "custom-schema.owl")

    print(f"Finished extraction in {time.perf_counter() - total_start:.2f}s")
    print("Overview of the resulting Interpretation/Fragment:")
    print(f"Domain size: {len(final_domain)}")
    print(f"Signature relevant Elements: {len(domain)}")
    print(f"Neighbors: {len(neighbors)}")
    print(f"Written triples: {written}")
    print(f"Classes overall: {len(domain_classes) + len(neighbor_classes)}")
    print(f"Signature relevant classes: {len(domain_classes)}")
    print(f"Neighbor classes: {len(neighbor_classes)}")


def main():
    extract(only_essential_roles=True)


if __name__ == "__main__":
    main()

# Actor vs. ...
# Finished extraction in 1234.91s
# Overview of the resulting Interpretation/Fragment:
# Domain size: 2114911
# Signature relevant Elements: 1711130
# Neighbors: 403781
# Written triples: 7412292
# Classes overall: 22023
# Signature relevant classes: 8278
# Neighbor classes: 13745

# Musician vs. Artist Fragment
# ---------------------------------------------------
# Finished extraction in 1214.01s
# Overview of the resulting Interpretation/Fragment:
# Domain size: 877375
# Signature relevant Elements: 545059
# Neighbors: 332316
# Written triples: 3410196
# Classes overall: 13685
# Signature relevant classes: 1699
# Neighbor classes: 11986

# Film Actor vs. Actor
# Finished extraction in 1231.35s
# Overview of the resulting Interpretation/Fragment:
# Domain size: 307565
# Signature relevant Elements: 124616
# Neighbors: 182949
# Written triples: 1614829
# Classes overall: 5915
# Signature relevant classes: 103
# Neighbor classes: 5812

# singer vs. creative and performing artist
# Finished extraction in 1251.83s
# Overview of the resulting Interpretation/Fragment:
# Domain size: 545379
# Signature relevant Elements: 298078
# Neighbors: 247301
# Written triples: 2299789
# Classes overall: 9505
# Signature relevant classes: 731
# Neighbor classes: 8774

# big city vs. city fragment
# Finished extraction in 1226.95s
# Overview of the resulting Interpretation/Fragment:
# Domain size: 447337
# Signature relevant Elements: 57686
# Neighbors: 389651
# Written triples: 1798707
# Classes overall: 11068
# Signature relevant classes: 309
# Neighbor classes: 10759