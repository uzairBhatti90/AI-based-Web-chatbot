import sys
import json
import os
import re
import logging
import subprocess
from difflib import SequenceMatcher

# ------------------------------
# Logging setup
# ------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
log_path = os.path.join(BASE_DIR, "chatbot.log")

logging.basicConfig(
    filename=log_path,
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s",
    encoding="utf-8"
)

sys.stdout.reconfigure(encoding="utf-8")

# ------------------------------
# Load ERP routes
# ------------------------------
json_path = os.path.join(BASE_DIR, "erp_routes.json")

def load_erp_data():
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logging.error(f"Failed to load ERP JSON: {e}")
        return {}

erp_data = load_erp_data()

# ------------------------------
# Precompute maps
# ------------------------------
submodule_map = {}
module_map = {}
qa_list = []

for module_name, module in erp_data.items():
    module_map[module_name.lower()] = module_name

    for sub_name, sub_route in module.get("submodules", {}).items():
        route = sub_route.get('route') if isinstance(sub_route, dict) else sub_route
        submodule_map[sub_name.lower()] = (module_name, route, sub_name)

    for qa in module.get("qa", []):
        q = qa.get("question", "").strip()
        a = qa.get("answer", "").strip()
        if q and a:
            qa_list.append((q.lower(), a, module_name))

# ------------------------------
# Config
# ------------------------------
QA_MIN_SCORE = 0.70
FUZZY_MIN_SCORE = 0.50

# ------------------------------
# Helpers
# ------------------------------
def normalize_text(text: str) -> str:
    text = re.sub(r"[^a-zA-Z0-9\s]", " ", text.lower())
    tokens = []
    for tok in text.split():
        if tok.endswith("es"):
            tok = tok[:-2]
        elif tok.endswith("s"):
            tok = tok[:-1]
        tokens.append(tok)
    return " ".join(tokens)

def strict_fuzzy_match(query, candidates, min_score=FUZZY_MIN_SCORE):
    query_norm = normalize_text(query)
    best_score, best_item = 0.0, None

    for cand_text, cand_value in candidates.items():
        cand_norm = normalize_text(cand_text)
        # Fuzzy similarity
        score = SequenceMatcher(None, query_norm, cand_norm).ratio()
        if score > best_score:
            best_score = score
            best_item = (cand_text, cand_value, score)
    if best_item and best_score >= min_score:
        return best_item
    return None

def best_qa_match(query, qa_list, min_score=QA_MIN_SCORE):
    query_norm = normalize_text(query)
    best_score = 0.0
    best_item = None
    for q_text, answer, module_name in qa_list:
        score = SequenceMatcher(None, query_norm, normalize_text(q_text)).ratio()
        if score > best_score:
            best_score = score
            best_item = (answer, module_name, score)
    if best_item and best_score >= min_score:
        return best_item
    return None

# ------------------------------
# Generic AI fallback (LPG ERP only)
# ------------------------------
def generic_ai_answer(query):
    """Call Ollama model to generate generic LPG ERP guidance if JSON has no match."""
    try:
        prompt = f"""
        The user entered: "{query}".
        Provide a helpful answer strictly within the context of LPG ERP system.
        Do not invent unrelated features.
        Respond in 1-2 sentences.
        """
        result = subprocess.run(
            ["ollama", "run", "phi"],
            input=prompt.encode("utf-8"),
            capture_output=True
        )
        answer = result.stdout.decode("utf-8").strip()
        if answer:
            logging.info(f"Ollama generic answer: {answer}")
            return answer
    except Exception as e:
        logging.error(f"Ollama error: {e}")
    return "⚠️ Not found in ERP data"

# ------------------------------
# Query processing
# ------------------------------
def find_best_match(user_input, erp_data):
    query = user_input.strip()
    logging.info(f"Received query: {query}")

    # 1) Submodule match
    sub_match = strict_fuzzy_match(query, submodule_map)
    if sub_match:
        cand_text, (module_name, route, sub_name), score = sub_match
        return {"response": f"➡️ Submodule: {sub_name} → Route: {route}", "module": module_name}

    # 2) Module match
    mod_match = strict_fuzzy_match(query, module_map)
    if mod_match:
        cand_text, mod_name, score = mod_match
        return {"response": f"➡️ Module: {mod_name}", "module": mod_name}

    # 3) QA match
    qa_match = best_qa_match(query, qa_list)
    if qa_match:
        answer, module_name, score = qa_match
        return {"response": f"💡 {answer}", "module": module_name}

    # 4) Generic AI fallback
    return {"response": generic_ai_answer(query), "module": None}

# ------------------------------
# Main
# ------------------------------
def main():
    try:
        if len(sys.argv) == 1 or sys.argv[1].strip() == "":
            print(json.dumps({"modules": erp_data}, ensure_ascii=False, indent=2))
            return

        query = " ".join(sys.argv[1:])
        result = find_best_match(query, erp_data)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    except Exception as e:
        logging.exception(f"Unhandled exception in main: {e}")
        print(json.dumps({"response": "Internal error processing query", "module": None}, ensure_ascii=False))

if __name__ == "__main__":
    main()
