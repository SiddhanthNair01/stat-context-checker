from src.structure import Claim
from src.scorer import score_claim

weak = Claim(claim_id=0, sentence="Thanks to the scheme, incomes rose 40% in a historic jump.",
             metric="incomes", value="40%", change="40%", base_value=None, period=None,
             unit="%", definition=None, cited_source=None, causal_claim="the scheme",
             percent_change_only=True, money_nominal_or_real=None)

solid = Claim(claim_id=0,
              sentence="Real GDP grew 7.8% to Rs 74 lakh crore from Rs 68 lakh crore in Q2, MoSPI said.",
              metric="Real GDP", value="Rs 74 lakh crore", change="7.8%",
              base_value="Rs 68 lakh crore", period="Q2", unit="lakh crore",
              definition="constant prices", cited_source="MoSPI", causal_claim=None,
              percent_change_only=False, money_nominal_or_real="real")

for c in (weak, solid):
    print(c.sentence)
    print(score_claim(c.sentence, [c]), "\n")