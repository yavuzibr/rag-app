from rag import answer

# İki çelişki sorusu: v1 ve v2 farklı cevap veriyor
QUESTIONS = [
    "How long are run logs kept on the Business plan?",          # v1: 90 gün, v2: 180 gün
    "How long after a workspace is deleted is its data purged?", # v1: 60 gün, v2: 30 gün
]

for q in QUESTIONS:
    print(f"\n=== {q}")
    for only_current in (True, False):
        r = answer(q, only_current=only_current)
        label = "Filtre AÇIK  " if only_current else "Filtre KAPALI"
        print(f"\n{label}: {r['answer']}")
        print(f"   kaynak    : {r['source_files']}")
        print(f"   getirilen : {r['retrieved']}")