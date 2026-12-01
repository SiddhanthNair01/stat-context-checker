import pandas as pd

FILE = "data/raw/india_sentences.csv"
df = pd.read_csv(FILE)
before = len(df)

# 1. Strip "Advertisement" stuck to the front of real sentences
df["sentence"] = df["sentence"].str.replace(r"^Advertisement\s+", "", regex=True).str.strip()

# 2. Drop website boilerplate (not article content)
JUNK = (r"^(also read|read more|click here|disclaimer|join our|please click here)"
        r"|follow us|preferred and trusted news source|subscribe to|download the app"
        r"|for informational purposes only|written exclusively for educational purposes")
df = df[~df["sentence"].str.contains(JUNK, case=False, regex=True)]

# 3. Drop run-together paragraphs and fragments
df = df[df["sentence"].str.len().between(30, 500)]

df = df.drop_duplicates("sentence").reset_index(drop=True)
df.to_csv(FILE, index=False)
print(f"{before} -> {len(df)} sentences")
print(df["url"].str.split("/").str[2].value_counts().head(8))