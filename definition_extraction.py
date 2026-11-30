import json
import random
import sys
import time
from datetime import datetime
from pathlib import Path

from alcsat.fitting_alc import FittingALC, FittingMode
from alcsat.instance import OP, ALCConcept
from alcsat.structures import Structure, ind, structure_from_owl
from extractFragment import (
    collect_subclasses,
    collect_superclasses,
    load_signature,
    load_taxonomy,
)

# from yago_fragmentation import signature
# from yago_fragmentation.taxonomy import collect_superclasses

LANGUAGES = [
    "el",
    "eli",
    "fl0",
    "ex-or",
    "all-or",
    "elu",
    "alc",
    "alcq",
    "alci",
    "alcqif",
]
L_OP = {
    "el": [OP.EX, OP.AND],
    "eli": [OP.EX, OP.AND, OP.INV],
    "fl0": [OP.ALL, OP.AND],
    "ex-or": [OP.EX, OP.OR],
    "all-or": [OP.ALL, OP.OR],
    "elu": [OP.EX, OP.OR, OP.AND],
    "alc": [OP.ALL, OP.EX, OP.OR, OP.AND, OP.NEG],
    "alcf": [OP.ALL, OP.EX, OP.OR, OP.AND, OP.NEG, OP.DGEQ],
    "alci": [OP.ALL, OP.EX, OP.OR, OP.AND, OP.NEG, OP.INV],
    "alcif": [OP.ALL, OP.EX, OP.OR, OP.AND, OP.NEG, OP.INV, OP.DGEQ],
    "alcq": [OP.ALL, OP.EX, OP.OR, OP.AND, OP.NEG, OP.LE, OP.GE],
    "alcqi": [OP.ALL, OP.EX, OP.OR, OP.AND, OP.NEG, OP.LE, OP.GE, OP.INV],
    "alcqif": [OP.ALL, OP.EX, OP.OR, OP.AND, OP.NEG, OP.LE, OP.GE, OP.INV, OP.DGEQ],
    "alcqf": [OP.ALL, OP.EX, OP.OR, OP.AND, OP.NEG, OP.LE, OP.GE, OP.DGEQ],
}

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"

SIGNATURE_FILE = DATA_DIR / "signature.json"


# def load_examples(path: str, owlfile: str, A: Structure) -> list[int]:
#     examples: list[int] = []
#     with open(path, encoding="UTF-8") as file:
#         for line in file:
#             ind = line.rstrip()
#             if ind not in A.indmap:
#                 print(
#                     f"[ERR] The {path}-example {ind} does not seem to occur in {owlfile}"
#                 )
#                 sys.exit(1)
#             examples.append(A.indmap[ind])

#     return examples


def prepare_extraction(
    A: Structure,
    target_concept: str,
    signature,
    exclude_top_classes: bool = False,
    clear_sub_classes: bool = False,
):

    A.cn_ext["http://www.w3.org/1999/02/22-rdf-syntax-ns#Description"].clear()
    A.cn_ext["http://www.w3.org/2002/07/owl#Thing"].clear()

    if len(A.cn_ext[target_concept.strip("<>")]) == 0:
        print(f"[WARN] The target_concept_name-Extension {target_concept} is EMPTY!")
        sys.exit(1)

    target_extension = A.cn_ext[
        target_concept.strip("<>")
    ].copy()  # target extension speichern
    A.cn_ext[
        target_concept.strip("<>")
    ].clear()  # target extension leeren um triviale lösung zu vermeiden

    children, parents = load_taxonomy()

    if clear_sub_classes:
        target_subclasses = collect_subclasses(target_concept, children)

        for subclass in target_subclasses:
            A.cn_ext[
                subclass.strip("<>")
            ].clear()  # extension von subclasses leeren um aufzählung usw. zu verhindern

    target_superclasses = collect_superclasses(target_concept, parents)

    if not exclude_top_classes:
        target_superclasses -= set(signature["top_level_classes"]) | {
            signature["thing"]
        }

    print("!Checking for equivalent superclasses!")
    for concept_name in target_superclasses:
        concept_name = concept_name.strip("<>")

        if concept_name not in A.cn_ext:
            print(f"[WARN] Concept_name {concept_name} does not exist!")
            sys.exit(1)
        elif len(A.cn_ext[concept_name]) == 0:
            print(f"[WARN] Concept {concept_name} has no individuals!")
            continue
        else:
            concept_name_extension = A.cn_ext[concept_name]
            removed = 0

            if concept_name_extension == target_extension:
                removed = len(A.cn_ext[concept_name])
                A.cn_ext[concept_name].clear()

            if removed > 0:
                print(
                    f"Removed {removed} individuals of {concept_name}, because they are equivalent to {target_concept}"
                )

    return target_extension


def compute_overall_accuracy(
    A: Structure,
    concept_result: ALCConcept,
    target_extension: set,
):
    true_positives = set()
    false_negatives = set()
    true_negatives = set()
    false_positives = set()

    for a in ind(A):
        if concept_result.mc(A, a):
            if a in target_extension:
                true_positives.add(a)
            else:
                false_positives.add(a)
        else:
            if a in target_extension:
                false_negatives.add(a)
            else:
                true_negatives.add(a)

    correctly_classfied = len(true_positives) + len(true_negatives)

    overall_accuracy = correctly_classfied / len(ind(A))

    return overall_accuracy


def definition_extraction(
    kb_owl_file: str,
    language: str,
    max_size: int = 12,
    max_q: int = 2,
    mode: FittingMode = FittingMode.APPROX,
    notop: bool = False,
    nobot: bool = False,
    fixed_conjuncts: list[str] = [],
    timeout: int = -1,
    workers: int = 1,
    samples: int = 100,
    seed: int | None = None,
    exclude_top_classes: bool = False,
    clear_sub_classes: bool = False,
    signature_file : str = str(OUTPUT_DIR / "signature.json"),
):
    time_start = time.perf_counter()
    signature = load_signature(signature_file)
    target_concept = signature["target_concept"]

    print(f"== Loading {kb_owl_file}")
    A = structure_from_owl(kb_owl_file)

    target_extension = prepare_extraction(A, target_concept, signature, exclude_top_classes, clear_sub_classes)
    rest = set()
    for c in signature["domain_signature"]:
        rest |= A.cn_ext[c.strip("<>")].copy()
    rest -= target_extension

    if seed is None:
        seed = random.SystemRandom().randrange(2 * 32)
    rng = random.Random(seed)
    print(f"== Seed: {seed}")

    min_size = min(len(target_extension), len(rest), samples)
    P = rng.sample(sorted(target_extension), min_size)
    N = rng.sample(sorted(rest), min_size)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_file = OUTPUT_DIR / f"run_{stamp}_seed{seed}.json"
    inv = {v: k for k, v in A.indmap.items()}

    run_info = {
        "timestamp": stamp,
        "seed": seed,
        "kb_owl_file": kb_owl_file,
        "target_concept": target_concept,
        "language": language,
        "mode": str(mode),
        "max_size": max_size,
        "max_q": max_q,
        "workers": workers,
        "timeout": timeout,
        "notop": notop,
        "nobot": nobot,
        "fixed_conjuncts": fixed_conjuncts,
        "clear_sub_classes": clear_sub_classes,
        "samples_requested": samples,
        "samples_used": min_size,
        "n_target": len(target_extension),
        "n_rest": len(rest),
        "P": [inv[i] for i in P],
        "N": [inv[i] for i in N],
        "status": "started",
    }

    def save_run_info():
        OUTPUT_DIR.mkdir(exist_ok=True)
        with open(run_file, "w", encoding="utf-8") as f:
            json.dump(run_info, f, indent=2, ensure_ascii=False, default=str)

    save_run_info()

    time_parsed = time.perf_counter()

    exclude_atomic = []
    if notop:
        exclude_atomic.append(OP.TOP)
    if nobot:
        exclude_atomic.append(OP.BOT)

    print("== Starting incremental search search for fitting query")
    time_start_solve = time.perf_counter()

    training_accuracy = 0
    concept_result = None
    f = FittingALC(
        A,
        max_size,
        P,
        N,
        op=frozenset(L_OP[language]),
        workers=workers,
        max_q=max_q,
        exclude_atomic=exclude_atomic,
        fixed_conjuncts=fixed_conjuncts,
    )
    remaining_time = -1
    if timeout != -1:
        remaining_time = timeout - (time.perf_counter() - time_start)

    if mode == FittingMode.EXACT:
        training_accuracy, _, concept_result = f.solve_incr(
            max_size, timeout=remaining_time
        )
    elif mode == FittingMode.APPROX:
        training_accuracy, _, concept_result = f.solve_incr_approx(
            max_size, timeout=remaining_time
        )

    time_solved = time.perf_counter()

    print(
        f"== Took {time_parsed - time_start:.2f}s for reading input and {time_solved - time_start_solve:.3f}s for solving"
    )
    print(f"== Reached accuracy {training_accuracy:.4f}")

    overall_accuracy = None

    run_info["solve_time_s"] = round(time_solved - time_start_solve, 3)
    run_info["training_accuracy"] = training_accuracy

    if concept_result is None:
        run_info["status"] = "no_result"
    else:
        overall_accuracy = compute_overall_accuracy(A, concept_result, target_extension)
        run_info["status"] = "ok"
        run_info["concept"] = str(concept_result)
        run_info["clean_concept"] = concept_result.to_dl_concept()
        run_info["overall_accuracy"] = overall_accuracy

    save_run_info()

    return (
        (training_accuracy, overall_accuracy),
        concept_result,
        A,
        P,
        N,
        target_extension,
    )
