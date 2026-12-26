"""Stores the rules in ChromaDB and searches them by meaning.

Run from the ai folder:
  python -m app.search load
  python -m app.search "my card was stolen" card
"""

import re
import sys

import chromadb
from chromadb.errors import NotFoundError
from langchain_ollama import OllamaEmbeddings

from app.config import settings
from app.errors import error_code
from app.rules import load_rules

COLLECTION = "rules"
NEW_COLLECTION = "rules-new"  # filled first, then takes the place of the old one
TAGS = (
    "title", "source", "url", "date", "section",
    "fraud_type", "applies_to", "in_force",
)  # fmt: skip

FETCH = 10  # how many rules ChromaDB returns
KEEP = 4  # how many of those we use
MAX_DISTANCE = 0.50  # further away than this means "not about this" (measured)
TYPE_BONUS = 0.10  # rules tagged with the same fraud type move up this much

# Added to the question, so rules about the same kind of fraud come closer.
TYPE_WORDS = {
    "card": "Bank card fraud",
    "atm": "ATM cash machine problem",
    "online_transfer": "Online transfer fraud",
    "phishing_otp": "Fake call or OTP fraud",
    "sim_swap": "SIM swap fraud",
    "mobile_wallet": "Mobile wallet fraud",
}

# The embedding model works better when a question comes with a short task.
QUESTION = "Instruct: Find the banking rule that answers a fraud victim\nQuery: "

NO_RULE = "I couldn't find an official rule for this."


class RulesNotLoaded(Exception):
    """There are no rules to search. This must never look like "no rule exists"."""

    def __init__(self):
        super().__init__(
            "The rules are not loaded, or were loaded with another embedding model. "
            "Run: python -m app.search load"
        )


def embed(texts: list[str]) -> list[list[float]]:
    """Turns each text into a list of numbers that describes its meaning."""
    model = OllamaEmbeddings(
        model=settings.embed_model,
        base_url=settings.ollama_base_url,
        client_kwargs={"timeout": 60},
    )
    return model.embed_documents(texts)


def database():
    return chromadb.PersistentClient(
        path=str(settings.chroma_folder),
        settings=chromadb.Settings(anonymized_telemetry=False),
    )


def delete_collection(client, name: str) -> None:
    try:
        client.delete_collection(name)
    except NotFoundError:
        pass  # nothing to delete


def tags_of(rule: dict) -> dict:
    """What ChromaDB keeps next to the text of a rule."""
    # ChromaDB refuses an empty list, so the ids of the limits become one text.
    return {tag: rule[tag] for tag in TAGS} | {"limits": " ".join(rule["limits"])}


def load(rules: list[dict]) -> int:
    """Replaces all rules. The old ones stay until the new ones are complete."""
    if not rules:
        raise ValueError("There are no rules to load.")
    vectors = embed([f"{rule['title']}. {rule['text']}" for rule in rules])

    client = database()
    delete_collection(client, NEW_COLLECTION)  # from a load that was stopped
    new = client.create_collection(
        NEW_COLLECTION,
        metadata={"embed_model": settings.embed_model},
        configuration={"hnsw": {"space": "cosine"}},
        embedding_function=None,  # we make the numbers ourselves
    )
    new.add(
        ids=[rule["id"] for rule in rules],
        documents=[rule["text"] for rule in rules],
        embeddings=vectors,
        metadatas=[tags_of(rule) for rule in rules],
    )
    delete_collection(client, COLLECTION)
    new.modify(name=COLLECTION)
    return new.count()


def open_rules():
    try:
        collection = database().get_collection(COLLECTION, embedding_function=None)
    except NotFoundError:
        raise RulesNotLoaded from None
    # Numbers from two different models cannot be compared with each other.
    model = (collection.metadata or {}).get("embed_model")
    if collection.count() == 0 or model != settings.embed_model:
        raise RulesNotLoaded
    return collection


def closest(collection, vector: list[float], how_many: int) -> list[dict]:
    """Returns the closest rules in force. Old rules are never looked at."""
    found = collection.query(
        query_embeddings=[vector], n_results=how_many, where={"in_force": True}
    )
    rows = zip(
        found["ids"][0],
        found["documents"][0],
        found["metadatas"][0],
        found["distances"][0],
    )
    rules = [
        {"id": rule_id, "text": text, "distance": distance, **tags}
        for rule_id, text, tags, distance in rows
    ]
    if not rules:  # for example at the moment a load replaces them
        raise RulesNotLoaded
    return rules


def limits_of(collection, rule: dict) -> list[dict]:
    """Returns the rules that limit this one, such as "not once a court has it"."""
    ids = rule["limits"].split()
    if not ids:
        return []
    found = collection.get(ids=ids)
    rules = {
        rule_id: {"id": rule_id, "text": text, **tags}
        for rule_id, text, tags in zip(
            found["ids"], found["documents"], found["metadatas"]
        )
    }
    return [rules[rule_id] for rule_id in ids]  # in the order of rules.json


def search_rules(
    query: str, fraud_type: str = "general", bank_type: str | None = None
) -> list[dict]:
    """Returns up to 4 rules in force, best first. Empty means none fits.

    Every rule brings its limits along, so it is never shown without them.
    """
    if not re.search(r"\w", query):
        raise ValueError("Please write a question.")
    collection = open_rules()

    # Two versions of the question: as written, and with the fraud type added.
    words = TYPE_WORDS.get(fraud_type)
    typed = f"{words}: {query}" if words else query
    plain_vector, typed_vector = embed([QUESTION + query, QUESTION + typed])

    # Step 1: is it about our rules at all? Only the person's own words count,
    # because the added words make even "how do I cook rice" look like fraud.
    nearest = closest(collection, plain_vector, 1)[0]
    if nearest["distance"] > MAX_DISTANCE:
        return []

    # Step 2: which rules fit best? Fetch 10, move up the ones for this kind of
    # fraud, keep the best 4. Nothing is dropped here for being too far away, so
    # the fraud type can change the order but can never hide every rule.
    rules = closest(collection, typed_vector, FETCH)
    if bank_type:  # leave out rules that do not cover this kind of company
        rules = [rule for rule in rules if bank_type in rule["applies_to"]]
    for rule in rules:
        same_type = words and fraud_type in rule["fraud_type"]
        rule["score"] = rule["distance"] - (TYPE_BONUS if same_type else 0)
    best = sorted(rules, key=lambda rule: rule["score"])[:KEEP]
    for rule in best:
        rule["limits"] = limits_of(collection, rule)
    return best


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    try:
        if sys.argv[1] == "load":
            print(f"Loaded {load(load_rules())} rules.")
            return 0
        rules = search_rules(*sys.argv[1:3])
    except (RulesNotLoaded, ValueError, FileNotFoundError) as error:
        print(error)
        return 1
    except Exception as error:
        print(f"Search failed: {error_code(error)}")
        return 1

    if not rules:
        print(NO_RULE)
    for rule in rules:
        print(f"\n{rule['score']:.3f}  {rule['title']}")
        print(f"       {rule['source']}, section {rule['section']}")
        print(f"       Covers: {', '.join(rule['applies_to'])}")
        print(f"       {rule['text']}")
        for limit in rule["limits"]:
            print(f"       BUT: {limit['title']} (section {limit['section']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
