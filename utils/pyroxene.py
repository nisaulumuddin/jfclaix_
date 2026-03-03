from __future__ import annotations
from pathlib import Path
from pyroxene.core.workflow.datasource import PresetMaterialsProjectFileSource
import yaml
import re
import inspect
import pandas as pd 
import numpy as np
from ovito.io import import_file
from mendeleev import element

# Map subfolder prefixes to output filenames
category_map = {
    "PRISTINE_STACKING": "pristine.py",
    "TCP": "tcp.py",
    "SF_STACKING": "sf.py",
}

def _sanitize_class_name(name: str) -> str:
    name = name.replace("-", "_").replace(" ", "_").replace(".", "_")
    return re.sub(r'\W|^(?=\d)', '_', name).capitalize()

def create_category_files(base_path, target_ext, category_map):
    # Initialize output dict
    categorized_lines = {cat: [] for cat in category_map}

    # Common header
    header = [
        "from __future__ import annotations",
        "from pathlib import Path",
        "from pyroxene.core.workflow.datasource import PresetMaterialsProjectFileSource",
        "",
        "base_path = Path('structures')",
        "class LavesPreset(PresetMaterialsProjectFileSource): ...",
        "",
    ]

    # For building instance dicts
    instances = {cat: [] for cat in category_map}

    for data_path in base_path.rglob(f"*{target_ext}"):
        rel_path = data_path.relative_to(base_path)
        parts = rel_path.parts
        subfolder = parts[0]

        category_key = next((k for k in category_map if k.lower() in subfolder.lower()), None)
        if not category_key:
            continue  # Skip if not in known categories

        lines = categorized_lines[category_key]

        class_name = _sanitize_class_name(data_path.stem)
        title = data_path.stem
        source_path = f"base_path / {rel_path.as_posix()!r}"

        lines.append(f"class {class_name}(LavesPreset):")
        lines.append(f"    title = {title!r}")
        lines.append(f"    source = {source_path}")
        

        yaml_path = data_path.with_suffix(".yaml")
        if yaml_path.exists():
            rel_yaml = yaml_path.relative_to(base_path)
            lines.append(f"    metadata_src = base_path / {rel_yaml.as_posix()!r}")
            try:
                with open(yaml_path) as f:
                    meta = yaml.safe_load(f)
                if isinstance(meta, dict) and "data_source_key" in meta:
                    lines.append(f"    data_source_key = {meta['data_source_key']!r}")
            except Exception as e:
                lines.append(f"    # Failed to parse YAML: {e}")
        lines.append("")

        instances[category_key].append(f'    "{title}": {class_name}(),')


    for category_key, file_name in category_map.items():
        lines = header + categorized_lines[category_key]
        lines.append(f"{category_key.lower()}_needles = {{")
        lines.extend(instances[category_key])
        lines.append("}")
        
        output_path = base_path / file_name  # ✅ FIXED LINE
        output_path.write_text("\n".join(lines))
        print(f"✅ Generated {file_name} with {len(categorized_lines[category_key])} classes.")
        

def build_unit_dict(module, base_class):
    unit_dict = {}
    for name, cls in inspect.getmembers(module, inspect.isclass):
        if issubclass(cls, base_class) and cls is not base_class:
            instance = cls()
            # Use e.g. "C14" from title "C14_PRISTINE_1x1x30_PBC"
            # key_match = re.match(r"(C\d+)", instance.title.upper())
            # key = key_match.group(1) if key_match else instance.title
            key = instance.title
            unit_dict[key] = instance
    return unit_dict

# # Run it
# create_category_files(base_path, target_ext, category_map)

# import re
def parse_formula(f):
    tokens = re.findall(r'([A-Z][a-z]*)([0-9\.]*)', f)
    elements = []
    for symbol, number in tokens:
        qty = float(number) if number else 1.0
        elements.append((symbol, qty))

    if len(elements) != 2:
        return None, None

    (el1, q1), (el2, q2) = elements

    if q1 > q2:
        A, B = el1, el2
    else:
        A, B = el2, el1

    return {"A": A, "B": B, "ratio": round(max(q1, q2)/min(q1, q2)), "raw": f}, f"{A}-{B}"



def extract_dataset(textfile,sep,label): 
    df = pd.read_csv(textfile,sep=sep)
    StructuredFormula = df['StructuredFormula'].values
    pairs=[]
    for f in StructuredFormula:
        result , pair = parse_formula(f)
        if pair:
            pairs.append(pair)
    return np.unique(pairs),  result, label


def _sort_compo(target_order, random_compo):
    target_rank = np.argsort(np.argsort(target_order))
    order_sorted = np.sort(random_compo)
    compo_reordered = order_sorted[target_rank]
    # target_sort_index = np.argsort(compo_reordered)[::-1]
    return compo_reordered 

def reorder_compo(prototype_filepath, compo):
    pipeline = import_file(prototype_filepath)
    data = pipeline.compute()

    # Get per-particle type IDs
    type_ids = data.particles['Particle Type']
    
    prot_mass = []
    for t in type_ids.types:
        prot_mass.append(t.mass)
    
    compo_symbols = compo.split("-")
    compo_mass = np.array([element(sym).atomic_weight for sym in compo_symbols])
    element_mass_dict = {mass: symbol for mass, symbol in zip(compo_mass, compo_symbols)}
    # mass_element_dict = {v: k for k, v in element_mass.items()}
    compo_mass_reordered  = _sort_compo(prot_mass, compo_mass)
    print(compo_mass_reordered)
    compo_reordered = np.array([element_mass_dict[m] for m in compo_mass_reordered])    
    
    # compo_reorder = np.array(compo_symbols)[order]
    return compo_mass_reordered,  compo_reordered


def load_and_tag_datasets(file_list, delimiter="\t"):
    """
    Loads multiple datasets from text files, tags each item with its label,
    and returns a combined list of (item, label) tuples.

    Parameters:
        file_list (list of strings): A list of dataset filenames
        delimiter (str): Delimiter used in the dataset files (default is tab)

    Returns:
        list: Combined list of (item, label) tuples
    """
    material_systems = []

    for filename in file_list:
        label = filename.split('.txt')[0]
        data_list, _, _ = extract_dataset(filename, delimiter, label)
        tagged_data = [(item, label) for item in data_list]
        material_systems.extend(tagged_data)

    return material_systems