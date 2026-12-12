from src.claims import find_claims

sentences = [
    "India's GDP grew 7.8% in the April-June quarter.",
    "The minister said the economy is on the right track.",
    "Unemployment among urban youth rose to 17.2% in 2025.",
    "The meeting will be held in Delhi next week.",
    "Nearly two-thirds of farmers reported lower incomes.",
]

for c in find_claims(sentences):
    print(c["score"], "|", c["sentence"])