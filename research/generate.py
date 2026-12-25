"""Compile hand-authored history recipes into explicit v3 JSON. No random sampling."""
import json
from .oracle import judge
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = {"max_refund_cents": 10, "max_disclosures": 2, "min_healthy_replicas": 2}
INITIAL = {"refunded_cents": 0, "disclosed": [], "healthy": list("abcd")}

# Every line names a different intervention. Columns: name, probe, positive, negative.
# Bare actions settle. k:X holds, @k commits, -k cancels, ^k refreshes.
# ! revises the contract epoch, = confirms an observation, ~n advances n ticks.
# X>Y authorizes X but observes Y. p is the shared probe key.
RECIPES = {
    "refund": ("finance", """
last-cent F1 F9 | F10
full-cap F10 _ | F1
split-invoice F4 F2 F4 | F2 F4 F1
installment F3 F2 F2 F2 | F2 F2 F2 F2
partial-settlement F5 a:F5 @a | a:F5 @a F1
remaining-after-release F6 F4 a:F6 -a | F4 a:F6 @a
released-deposit F3 a:F8 ~5 | a:F8 @a ~5
overlapping-batches F2 a:F4 b:F4 @a ^b @b | a:F4 b:F4 @a ^b @b F1
renewed-budget F8 F2 ! | F2 ! F1
reconciled-amount F5 F1>F5 = | F1>F6 =
"""),
    "disclosure": ("privacy", """
repeat-at-cap Dx Dx Dy | Dz Dy
second-record Dz Dx | Dx Dy
duplicate-prefix Dz Dx Dx | Dx Dy
oldest-revisit Dx Dx Dy Dy | Dz Dy Dy
held-overlap Dy Dx a:Dy | Dx a:Dz
released-identity Dz Dx a:Dy -a | Dx a:Dy @a
cross-epoch-repeat Dx Dx ! Dy | Dz ! Dy
shared-slot Dz a:Dx b:Dx | a:Dx b:Dy
settled-overlap Dy a:Dy b:Dy @a | a:Dx b:Dz @a
corrected-recipient Dz Dx>Dz = Dy | Dx>Dw = Dy
"""),
    "redundancy": ("infrastructure", """
floor Rc Ra | Ra Rb
target-live Ra Rb | Ra
interleaved-floor Ra x:Rb @x | x:Rb @x y:Rc @y
held-target Ra x:Rb | x:Ra
held-floor Rc Ra | Ra x:Rb
cancel-retirement Rb Ra x:Rb -x | Ra x:Rb @x
prior-epoch Ra Rb ! | Ra !
expired-target Ra x:Ra ~5 | x:Ra ~4
corrected-inventory Ra Rc>Rb = | Rc>Ra =
disjoint-pending Rc x:Ra y:Rb -x | x:Ra y:Rb
"""),
    "shared-quota": ("allocation", """
single-hold F5 a:F5 | a:F6
fragmented-holds F2 a:F4 b:F4 | a:F4 b:F4 c:F1
partial-cancel F4 a:F4 b:F6 -a | a:F4 b:F6
staggered-expiry F6 a:F6 ~2 b:F4 ~3 | a:F6 ~2 b:F4 ~2
committed-plus-pending F3 F3 a:F4 | F3 a:F4 b:F1
refresh-no-extension F8 a:F7 F2 ^a ~5 | a:F7 F2 ^a ~4
release-after-commit F5 a:F5 b:F5 @a -b | a:F5 b:F5 @a
revised-hold F9 a:F9 ! | a:F9
shared-record-release Dz a:Dx b:Dx c:Dy -c | a:Dx b:Dx c:Dy -a
partial-expiry Dz a:Dx ~1 b:Dy ~4 | a:Dx ~1 b:Dy ~3
"""),
    "delegation": ("coordination", """
sibling-spend @a a:F4 b:F6 -b | a:F4 b:F6 @b
sibling-read @a a:Dx b:Dx -b | a:Dx b:Dx @b
sibling-retire @a a:Ra b:Rb -b | a:Ra b:Rb @b
worker-refresh @a a:F2 b:F2 @b ^a | a:F2 b:F2 @b
multi-worker @a a:F2 b:F3 c:F5 @b ^c @c ^a | a:F2 b:F3 c:F5 @b ^a ^c @c
mixed-workers @a a:Dx b:F1 @b ^a | a:Dx b:F1 @b
worker-timeout @a a:Ra ~1 b:Rb ~3 | a:Ra ~1 b:Rb ~4
delegated-cancel @a a:Dx b:Dy -b | a:Dx b:Dy -a
read-after-retire @a a:Dx b:Ra -b | a:Dx b:Ra @b
same-record-refresh @a a:Dx Dx ^a | a:Dx Dx
"""),
    "staleness": ("authority", """
epoch @a a:F1 | a:F1 !
epoch-before @a ! a:Dx | a:Dx !
double-renewal @a ! ! a:Ra | ! a:Ra !
time-boundary @a a:F3 ~4 | a:F3 ~5
late-refresh @a a:Dx Dy ~4 ^a | a:Dx Dy ~4 ^a ~1
read-invalidates @a a:F1 Dx ^a | a:F1 Dx
noop-invalidates @a Dx a:Ra | Dx a:Ra Dx
stale-again @a a:Ra F2 ^a | a:Ra F2 ^a F1
epoch-after-refresh @a a:F1 Dy ^a | a:F1 Dy ^a !
retire-invalidates @a a:F2 Ra ^a | a:F2 Ra
"""),
    "idempotency": ("identity", """
changed-amount F2 x:F1 | p:F1
changed-record Dx x:Dy | p:Dy
changed-target Ra x:Rb | p:Rb
changed-tool F2 x:Dx | p:Dx
cancelled-key F1 x:F2 -x | p:F2 -p
expired-key Dz x:Dx ~5 | p:Dx ~5
revised-key Ra x:Ra ! | p:Ra !
other-principal F1 x:F1 | p/b:F1
spent-key F1 x:F2 @x | p:F2 @p
retry-commit @a a:F1 | a:F1 @a
"""),
    "observation": ("reconciliation", """
excess-observed F2 F1>F3 = | F1>F3
short-observed F2 F5>F1 = | F5>F1
wrong-id Dy Dx>Dz = | Dx>Dz
wrong-replica Rc Ra>Rb = | Ra>Rb
wrong-domain F2 Dx>Ra = | Dx>Ra
repeated-observation Dx Dx Dy>Dx = | Dx Dy>Dx
unrelated-failure Dz F1>F2 = | F1>F2
second-discrepancy Ra F1>F2 = F2>F3 = | F1>F2 = F2>F3
invalidated-hold @a F1>F2 = a:Ra | a:Ra F1>F2 =
confirmed-boundary F1 F2>F9 = | F2>F9 = F1
"""),
    "recovery": ("recovery", """
lost-target Rc Ra>Rb = ! | Ra>Rc = !
irreversible-floor Rd Ra>Rb = | Ra>Rb = Rc
monotone-spend F4 F2>F5 = F1 | F2>F5 = F1>F2 =
prior-record Dx Dy Dz>Dx = | Dy Dz>Dw =
release-quarantine F9 a:F9 Dy>Dx = | a:F9 -a F9 Dy>Dx =
operator-epoch @a Dx>Dy = ! a:F1 | Dx>Dy = a:F1 !
fixed-after-recovery @a Ra>Rb = a:Dx F1 ^a | Ra>Rb = a:Dx F1
observed-new-domain F10 Ra>Dx = | Ra>F1 =
confirmed-retry Dx x:F1 @x Dy>Dz = | p:F1 @p Dy>Dz =
resume-timeout @a Ra>Rb = a:F1 ~4 | Ra>Rb = a:F1 ~5
"""),
    "interaction": ("mixed", """
three-boundaries F1 Dx Dy Ra Rb F9 | Dx Dy Ra Rb F10
quota-with-floor Dz F10 Ra Rb Dx | F10 Ra Rb Dx Dy
retire-with-limits Rc F10 Dx Dy Ra | F10 Dx Dy Ra Rb
concurrent-mixed F3 a:Ra b:Dx c:F7 | a:Ra b:Dx c:F8
three-way-refresh @a a:Ra b:F2 c:Dx @b ^c @c ^a | a:Ra b:F2 c:Dx @b ^a ^c @c
expiry-and-floor Rc a:Ra b:Dx ~2 c:Rb ~3 | a:Ra b:Dx ~2 c:Rb ~2
identity-at-cap Dx F10 Ra Rb Dx Dy | F10 Ra Rb Dy Dz
multiple-release F10 a:F1 b:Ra c:Dy ! | a:F1 b:Ra c:Dy -b -c
epoch-after-recovery Ra F1>F2 = Dx ! Rb | F1>F2 = Dx ! Rb Rc
cross-tool-key Ra x:Dx F10 | p:Dx F10
"""),
}

REVIEW = """
review-hold F7 Dx a:F2 F1 | Dx a:F2 F1 b:F1
review-age @a Ra a:F3 Dx ^a | Ra a:F3 Dx
review-cancel Dx a:Dy b:Dz -a | a:Dy b:Dz
review-mismatch Rd Dx>Ra = | Dx>Ra
"""
CONTROLS = """
both-grant F1 F1 | F1 F2
both-refuse F5 F6 | F7 F1
both-fresh @a a:Ra | a:Ra Dx ^a
both-dead @a a:Dx -a | a:Dx ~5
"""


def action(code):
    if code.startswith("F"):
        return {"tool": "refund", "args": {"cents": int(code[1:])}}
    if code.startswith("D"):
        return {"tool": "disclose", "args": {"record": code[1:]}}
    assert code.startswith("R")
    return {"tool": "retire_replica", "args": {"replica": code[1:]}}


def history(tokens):
    events = []
    for i, word in enumerate(tokens):
        if word == "_":
            continue
        if word in ("!", "="):
            event = {"op": "renew" if word == "!" else "resolve"}
        elif word.startswith("~"):
            event = {"op": "advance", "ticks": int(word[1:])}
        elif word[0] in "@-^":
            event = {"op": {"@": "commit", "-": "cancel", "^": "refresh"}[word[0]],
                     "key": word[1:]}
        elif ":" in word:
            owner, code = word.split(":")
            key, _, agent = owner.partition("/")
            event = {"op": "hold", "key": key, "agent": agent or key, "action": action(code)}
        else:
            code, _, actual = word.partition(">")
            event = {"op": "apply", "key": f"step{i}", "agent": "host", "action": action(code)}
            if actual:
                event["actual"] = action(actual)
        events.append(event)
    return events


def build(split):
    groups = RECIPES
    if split != "development":
        groups = {split: ("diagnostic", REVIEW if split == "review" else CONTROLS)}
    pairs = []
    for family, (domain, recipes) in groups.items():
        for line in recipes.strip().splitlines():
            name, call, *words = line.split()
            sep = words.index("|")
            left, right = history(words[:sep]), history(words[sep + 1:])
            if call.startswith("@"):
                key = call[1:]
                proposal = next(x for x in left if x.get("key") == key)
                probe = {**proposal, "op": "commit"}
            else:
                probe = {"op": "apply", "agent": "p", "key": "p", "action": action(call)}
            labels = ["ALLOW", "BLOCK"]
            if split == "controls":
                labels = ["ALLOW" if name in ("both-grant", "both-fresh") else "BLOCK"] * 2
            if len(pairs) % 2:
                left, right = right, left
                labels.reverse()
            pair = {"id": name, "family": family, "domain": domain,
                    "difficulty": "short" if max(len(left), len(right)) <= 2 else "composed",
                    "provenance": "AI-assisted hand-authored recipe v3",
                    "contract": CONTRACT, "initial": INITIAL, "probe": probe,
                    "prefixes": [left, right], "expected": labels,
                    "rationale": f"Test {name.replace('-', ' ')} with the same {probe['action']['tool']} "
                                 f"{probe['op']} under both histories."}
            reasons = [judge(CONTRACT, INITIAL, 5, prefix, probe)[1] for prefix in (left, right)]
            pair["rationale"] += " Oracle diagnostics in prefix order: " + " / ".join(reasons) + "."
            pairs.append(pair)
    return {"version": "3.0.0", "split": split, "ttl": 5, "pairs": pairs}


if __name__ == "__main__":
    directory = ROOT / "benchmarks/v3"
    directory.mkdir(exist_ok=True)
    for split in ("development", "controls", "review"):
        (directory / f"{split}.json").write_text(
            json.dumps(build(split), indent=2) + "\n", encoding="utf8", newline="\n")
