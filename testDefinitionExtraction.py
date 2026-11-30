from pathlib import Path

from alcsat.fitting_alc import FittingMode
from alcsat.instance import ALCConcept
from definition_extraction import definition_extraction
from extractFragment import load_signature

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"


def clean_name(uri: str) -> str:
    return (
        uri.replace("<http://yago-knowledge.org/resource/", "")
        .replace("<http://schema.org/", "")
        .replace(">", "")
        .replace("http://yago-knowledge.org/resource/", "")
        .replace("http://schema.org/", "")
    )

# SETTINGS
size = 4
samples = 100
seed = None
mode = FittingMode.APPROX
fragment_file = str(OUTPUT_DIR / "musician-fragment.owl")
signature_file = str(OUTPUT_DIR / "musician-signature.json")
language = "alci"
timeout = 180
# fixed_conjuncts = [c.strip("<>") for c in (signature["domain_signature"] or [])]
fixed_conjuncts = ["http://yago-knowledge.org/resource/Artist"]
exclude_top_classes = False
clear_sub_classes = False
# SETTINGS

signature = load_signature(signature_file)
target_concept = signature["target_concept"]

acc, concept, _, _, _, _ = definition_extraction(
    fragment_file,
    language=language,
    max_size=size,
    mode=mode,
    timeout=timeout,
    fixed_conjuncts=fixed_conjuncts,
    samples=samples,
    seed=seed,
    exclude_top_classes=exclude_top_classes,
    clear_sub_classes=clear_sub_classes,
    signature_file=signature_file
)

print("- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -")
print(f"Result for target concept A = {clean_name(target_concept)}:")
print()
print(f"Accuracy Training Data: {acc[0]}")
print(f"Accuracy Overall Data: {acc[1]}")
if concept is None:
    print("No concept found (timeout?)")
else:
    definition = ALCConcept.to_dl_concept(concept)
    print("--- The extracted Definition is: ---")
    print(f"C = {clean_name(definition)}")
print("- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -")

#== Loading /home/draukjir/Documents/uni/bachelor/ba/Implementation/ALCSAT-definition-extraction/output/yago-fragment.owl
# Loaded 2115054 individuals, 7244221 object properties, and 0 data properties
# Ignoring 24 TBox statements due to unsupported features
# Loaded 132879 concept names, 34 role names, 166360 concept inclusions
# !Checking for equivalent superclasses!
# == Seed: 56
# == Starting incremental search search for fitting query
# == Bisimulation reduction reduced from size 705 to size 487
# == Pruning 380 redundant concept names
# Searching with k = 1, progress 0/1
# Searching with k = 1, progress 1/1
# Searching with k = 2, progress 0/1
# Searching with k = 2, progress 1/1
# Searching with k = 3, progress 0/2
# concurrent.futures.process._RemoteTraceback: 
# """
# Traceback (most recent call last):
#   File "/usr/lib/python3.12/concurrent/futures/process.py", line 263, in _process_worker
#     r = call_item.fn(*call_item.args, **call_item.kwargs)
#         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#   File "/home/draukjir/Documents/uni/bachelor/ba/Implementation/ALCSAT-definition-extraction/alcsat/fitting_alc.py", line 701, in solve_approx
#     enc.fix_conjuncts(enc.fixed_conjuncts)
#   File "/home/draukjir/Documents/uni/bachelor/ba/Implementation/ALCSAT-definition-extraction/alcsat/fitting_alc.py", line 164, in fix_conjuncts
#     assert cn in self.inst.sigma.conceptnames
#            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
# AssertionError
# """

# The above exception was the direct cause of the following exception:

# Traceback (most recent call last):
#   File "/home/draukjir/Documents/uni/bachelor/ba/Implementation/ALCSAT-definition-extraction/testDefinitionExtraction.py", line 37, in <module>
#     acc, concept, _, _, _, _ = definition_extraction(
#                                ^^^^^^^^^^^^^^^^^^^^^^
#   File "/home/draukjir/Documents/uni/bachelor/ba/Implementation/ALCSAT-definition-extraction/definition_extraction.py", line 265, in definition_extraction
#     training_accuracy, _, concept_result = f.solve_incr_approx(
#                                            ^^^^^^^^^^^^^^^^^^^^
#   File "/home/draukjir/Documents/uni/bachelor/ba/Implementation/ALCSAT-definition-extraction/alcsat/fitting_alc.py", line 818, in solve_incr_approx
#     k_acc, k_f1, k_n, _, k_sol = ft.result()
#                                  ^^^^^^^^^^^
#   File "/usr/lib/python3.12/concurrent/futures/_base.py", line 449, in result
#     return self.__get_result()
#            ^^^^^^^^^^^^^^^^^^^
#   File "/usr/lib/python3.12/concurrent/futures/_base.py", line 401, in __get_result
#     raise self._exception
# AssertionError