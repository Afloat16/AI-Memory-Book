"""Invented long conversations for source-retention checks.

Each query has its own project and a trace of original user statements.
No reference answers, external files, model calls or global RNG state.
"""

from datetime import datetime, timedelta
from random import Random


# Each realm mixes three related projects using the same technical vocabulary.
_REALMS = (
    (
        "garden",
        (("Canal Steps", "the landing", "riverbank planter"),
         ("Copper Court", "the courtyard", "school herb bed"),
         ("Lantern Lane", "the alley", "night garden")),
        ("relocated the seed trays", "fitted a mesh cover", "switched to drip irrigation",
         "replaced the damaged stakes", "mulched the paths", "installed a rain gauge",
         "mixed compost into the soil", "marked the pollinator plots"),
    ),
    (
        "pottery",
        (("Fieldstone", "the stoneware run", "breakfast mugs"),
         ("Reed Hall", "the reed series", "serving bowls"),
         ("Salt Road", "the seaside batch", "carved tiles")),
        ("adjusted the clay blend", "reworked the rims", "swapped the underglaze",
         "trimmed the feet", "put spacers in the kiln", "ran a cooler firing",
         "replaced the cracked pieces", "sealed the sample board"),
    ),
    (
        "recording",
        (("Market Voices", "the stall tapes", "oral history interviews"),
         ("East Platform", "the station reel", "railway sound walk"),
         ("Rafter Sessions", "the attic tracks", "acoustic music demos")),
        ("moved the stereo pair", "replaced a faulty cable", "reduced the input gain",
         "added a pop filter", "recorded another take", "cut the room noise",
         "aligned the left channel", "backed up the masters"),
    ),
    (
        "bicycle",
        (("Harbor Relay", "the dock fleet", "courier bikes"),
         ("Hill School", "the school pool", "student loan bikes"),
         ("Willow Touring", "the willow group", "touring cycles")),
        ("replaced the front pads", "straightened the wheels", "shortened the chains",
         "changed the tire pressure", "installed reflective tape", "moved the baskets",
         "replaced the saddle bolts", "repaired the shifters"),
    ),
    (
        "public kitchen",
        (("North Window", "the north counter", "community breakfasts"),
         ("Banyan Tables", "the tree team", "weekend dinners"),
         ("Quarry Pantry", "the quarry crew", "packed lunches")),
        ("revised the allergen cards", "moved the prep tables", "replaced the cooler lids",
         "split the serving queue", "introduced washable trays", "assigned a cleanup rotation",
         "added a produce delivery", "changed the portion sizes"),
    ),
    (
        "archive",
        (("River Ledger", "the river files", "old maps"),
         ("Marigold House", "the yellow room", "family photographs"),
         ("North Loom", "the weaving files", "textile sketches")),
        ("replaced the acidic sleeves", "updated the catalog entries", "rescanned faded originals",
         "repaired the storage boxes", "standardized the filenames", "added contributor notes",
         "sorted the duplicate copies", "moved the index online"),
    ),
    (
        "amateur astronomy",
        (("Birch Ridge", "the birch crew", "school telescope nights"),
         ("Garden Roof", "the roof club", "rooftop sky watches"),
         ("Silver Quarry", "the pit group", "lunar photography sessions")),
        ("recalibrated the finder", "raised the tripod", "changed the eyepieces",
         "installed a dew shield", "shielded the path lights", "balanced the mount",
         "added a red lamp", "updated the observing charts"),
    ),
    (
        "theater",
        (("Paper Bridge", "the paper show", "puppet performance"),
         ("Amber Season", "the autumn play", "neighborhood drama"),
         ("Window Seat", "the seat piece", "solo performance")),
        ("rewrote the opening", "changed the entrance cues", "painted the backdrop",
         "simplified the costumes", "moved the rehearsal space", "adjusted the lighting",
         "reworked the finale", "replaced the stage props"),
    ),
    (
        "water monitoring",
        (("Fox Creek", "the fox site", "creek samples"),
         ("Meadow Bend", "the bend", "wetland samples"),
         ("Old Locks", "the gates", "canal samples")),
        ("replaced the probe batteries", "calibrated the meter", "changed the sampling depth",
         "added a second collection point", "replaced the cracked vials", "marked the shoreline",
         "trained a backup volunteer", "corrected the field log"),
    ),
    (
        "bookbinding",
        (("West Fold", "the fold set", "travel journals"),
         ("Blue Moss", "the moss edition", "linen albums"),
         ("Willow Press", "the press order", "sketchbooks")),
        ("changed the thread weight", "trimmed the cover boards", "replaced the hinges",
         "dyed the endpapers", "reinforced the spines", "swapped the adhesive",
         "reworked the stitching", "added protective jackets"),
    ),
)

_PEOPLE = ("Mira", "Theo", "Sam", "Amal", "Noor", "Rae", "Avery", "Jo", "Kit", "Alex")
_NOTES = (
    "I heard a suggestion about {project} from {who}. They {step} on a different job. Would that suit us?",
    "Before anyone tries it on {project}, what could go wrong if we copied a team that {step}?",
    "I'm sorting possibilities for {task} at {project}. The example in the handbook says someone {step}.",
    "Can we leave the {project} idea on hold? {who} says a nearby team {step}, with mixed results.",
    "My notes for {project} mention {task}. Does it matter that the contractor at another site {step}?",
    "For {project}, I need an estimate for {task}. {who} knows a workshop that {step}.",
    "This is for the {realm} club newsletter. How should I phrase a hypothetical where a group {step}?",
    "I still haven't tried the idea for {project}. When {who} {step} elsewhere, what did it cost?",
)
_REPLIES = (
    "I'd keep the example separate from your own log. Check what changed and how it was measured.",
    "A small trial could help. Agree on the scope, then compare notes with the rest of the team.",
    "Start by asking about time, materials and the number of people needed for the work.",
    "Consider the trade-offs before making a decision. There is no need to change everything at once.",
    "Ask for the original notes and check whether the setting was similar to yours.",
    "It may help to separate the suggestion from the work already done and list the outstanding decisions.",
)


def generate():
    """Return 100 shuffled sessions, aligned dates and 30 chronological evidence probes."""
    rng = Random(740213)
    projects = [(realm, name, alias, task, actions)
                for realm, group, actions in _REALMS for name, alias, task in group]
    dates = [(datetime(2027, 1, 4, 8, 15) + timedelta(days=i * 3, minutes=rng.randrange(600)))
             .strftime("%Y/%m/%d (%a) %H:%M") for i in range(100)]
    sessions = []
    for _ in dates:
        turns = []
        for block in range(20):
            realm, name, alias, task, actions = rng.choice(projects)
            who = rng.choice(_PEOPLE)
            for _ in range(5):
                text = rng.choice(_NOTES).format(
                    realm=realm, project=rng.choice((name, alias)), task=task,
                    who=who, step=rng.choice(actions))
                turns.extend((dict(role="user", content=text),
                              dict(role="assistant", content=rng.choice(_REPLIES))))
        sessions.append(turns)

    # Reserve disjoint three-pair spans so a later probe cannot overwrite an earlier one.
    free = [list(range(1, 96, 5)) for _ in sessions]
    tests = []
    for idx, (realm, name, alias, task, actions) in enumerate(projects):
        kind = "ordering" if idx % 2 else "multi_session"
        who = _PEOPLE[(idx * 7 + 1) % len(_PEOPLE)]
        count = 4 + idx % 3
        days = sorted(rng.sample(range(100), count))
        steps = rng.sample(actions, count + 1)
        targets = []
        for j, day in enumerate(days):
            pair = free[day].pop(rng.randrange(len(free[day])))
            start = pair * 2
            ref = name if j == 0 or (idx + j) % 3 == 0 else alias
            if j == 0:
                topic = f"My {realm} project {name} is the one I call {alias}. It's for {task}."
            else:
                topic = rng.choice((
                    f"Back to {ref}. I was working with {who} again today.",
                    f"I have an update on {ref}, the project for {task}.",
                    f"Remember {ref}? {who} wanted to know how things went.",
                ))
            continuation = (idx + j) % 3 == 1
            progress = rng.choice((
                f"I finally {steps[j]} this afternoon.",
                f"That part is done. I {steps[j]} myself.",
                f"After the morning review, I {steps[j]}.",
            ))
            if not continuation:
                progress = f"For {ref}, " + progress
            extra = j == count - 1 and idx % 4 == 1
            after = (f"Later the same day I also {steps[-1]} for {ref}."
                     if extra else "Let's wait before deciding on the next change.")
            content = (topic, "What did you manage to finish?", progress,
                       "Was there anything else to record?", after, "Thanks for the update.")
            for k, line in enumerate(content):
                sessions[day][start + k]["content"] = line
            if j == 0 or continuation:
                targets.append((dates[day], start + 1, topic))
            targets.append((dates[day], start + 3, steps[j]))
            if extra:
                targets.append((dates[day], start + 5, steps[-1]))

        label = (name, f"{alias} ({task})", f"{name}, the {task} project")[idx % 3]
        if kind == "ordering":
            query = (f"For {label}, in what order did I actually finish the changes "
                     f"across my updates? Leave out proposals and examples from other groups.")
        else:
            query = (f"What changes did I personally carry out for {label} over our conversations? "
                     f"Include follow-ups, but leave out possibilities and other people's work.")
        tests.append((query, sorted(targets, key=lambda t: (t[0], t[1])), kind))

    order = list(range(len(dates)))
    rng.shuffle(order)
    return [sessions[i] for i in order], [dates[i] for i in order], tests
