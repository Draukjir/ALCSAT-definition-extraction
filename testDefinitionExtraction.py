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
fragment_file = str(OUTPUT_DIR / "film_actor-fragment.owl")
signature_file = str(OUTPUT_DIR / "film_actor-signature.json")
signature = load_signature(signature_file)
target_concept = signature["target_concept"]
language = "alci"
timeout = 180
fixed_conjuncts = [c.strip("<>") for c in (signature["domain_signature"] or [])]
#fixed_conjuncts = ["http://yago-knowledge.org/resource/Artist"]
# fixed_conjuncts = []
exclude_top_classes = False
clear_sub_classes = False
# SETTINGS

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
