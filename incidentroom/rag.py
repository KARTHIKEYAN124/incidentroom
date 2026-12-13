"""Bounded local retrieval, extractive generation and independent quote checking."""
from functools import lru_cache
from pathlib import Path
import re

from incidentroom.investigate import INSTRUCTION, related, recovery_signal

MODEL = Path("data/flan-local")


def plan_search(revision, objection):
    """Route a reviewer objection to a different tool, without executing free text."""
    previous = revision["criterion"]
    if re.search(r"\b(dependency|dependencies|upstream|neighbor|other services?)\b", objection, re.I):
        requested = "neighbor"
    elif re.search(r"\b(repeat|repeated|retry|retries|same service)\b", objection, re.I):
        requested = "service"
    else:
        requested = "recovery"
    if requested != previous:
        return requested
    return "neighbor" if previous == "recovery" else "recovery"


@lru_cache(maxsize=1)
def generator():
    if not (MODEL / "model.safetensors").is_file():
        raise FileNotFoundError("Install the local FLAN weights")
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    torch.set_num_threads(1)
    tokenizer = AutoTokenizer.from_pretrained(MODEL, local_files_only=True)
    model = AutoModelForSeq2SeqLM.from_pretrained(MODEL, local_files_only=True,
                                                  use_safetensors=True).eval()
    return tokenizer, model


def generate(events):
    tokenizer, model = generator()
    context = " ".join(e["message"][:180] + "." for e in events)
    prompt = "Answer the question with a quote from the text. Text: " + context
    prompt += " Question: What happened?"
    inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=384)
    choices = [tokenizer.encode(e["message"]) for e in events if len(e["message"]) <= 180]
    choices = [ids for ids in choices if len(ids) <= 64]
    if not choices:
        return ""
    def allowed(_, sequence):
        prefix = sequence.tolist()[1:]
        return sorted({ids[len(prefix)] for ids in choices
                       if len(ids) > len(prefix) and ids[:len(prefix)] == prefix})
    output = model.generate(**inputs, max_new_tokens=64, do_sample=False,
                            prefix_allowed_tokens_fn=allowed)
    return tokenizer.decode(output[0], skip_special_tokens=True).strip()


def critic(draft, events):
    """Only allow full, verbatim event messages as attributed quotes."""
    for e in events:
        if (draft.strip().rstrip(".") == e["message"].strip().rstrip(".")
                and draft.strip().rstrip(".") and not INSTRUCTION.search(e["message"])):
            return e["id"]
    return None


def augment(state, revision, generate_fn=generate):
    by_id = {e["id"]: e for e in state["events"]}
    anchor = by_id[revision["anchor"]]
    pool = [by_id[i] for i in revision["evidence_ids"]]
    terms = set(re.findall(r"\w+", anchor["message"].lower()))
    def rank(event):
        overlap = len(terms.intersection(re.findall(r"\w+", event["message"].lower())))
        return (event == anchor, recovery_signal(anchor, event), overlap)
    events = sorted((e for e in pool if related(anchor, e) and not INSTRUCTION.search(e["message"])
                     and e["message"].strip()), key=rank, reverse=True)[:5]
    result = {"search": revision["criterion"], "retrieved": [e["id"] for e in events],
              "limit": "Cause unverified. Quotes describe log messages only.", "quotes": []}
    revision["assistant"] = result
    if not events or events[0] != anchor:
        result["critic"] = "Abstained: missing or instruction-like anchor"
        return
    repeats = [e["id"] for e in pool if e["id"] != anchor["id"]
               and e["service"] == anchor["service"] and e["message"] == anchor["message"]
               and e["severity"] == anchor["severity"] and related(anchor, e)]
    result["repeat_ids"] = repeats
    if repeats:
        result["context"] = f"The same {anchor['severity']} message appears on {len(repeats)} other retrieved lines."
    elif revision["recovery_ids"]:
        result["context"] = "A later health signal does not confirm resolution of this operation."
    elif len(events) == 1:
        result["context"] = "No additional related evidence in this search."
    try:
        draft = generate_fn(events)
        match = critic(draft, events)
        result["generator"] = "FLAN-T5 small"
        result["critic"] = "Verified exact quote" if match else "Draft rejected: no exact match"
        result["generated_line"] = match
    except (OSError, ImportError, ValueError, RuntimeError, TypeError) as error:
        match = None
        result.update(generator="Extractive fallback", critic="Model unavailable: " + type(error).__name__)
    for e in events:
        if e == anchor or e["id"] == match or recovery_signal(anchor, e):
            result["quotes"].append({"line": e["id"], "text": e["message"]})
    if not match or match != anchor["id"]:
        result["fallback"] = "Original source lines retained"
    result["next_search"] = plan_search(revision, "")
