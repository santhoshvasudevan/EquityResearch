RULES = [
    ("SPECULATION", ["rumor", "reportedly", "sources say", "may acquire", "could acquire", "exploring options", "in talks", "considering bid", "unconfirmed", "market chatter", "speculation"]),
    ("ANALYST_VIEW", ["upgrade", "downgrade", "price target", "analyst", "initiates coverage", "reiterates", "raises target", "cuts target"]),
    ("EARNINGS", ["earnings", "quarterly results", "revenue", "profit", "eps", "guidance", "beat estimates", "missed estimates"]),
    ("LEGAL", ["lawsuit", "antitrust", "settlement"]),
    ("REGULATORY", ["sec", "doj", "ftc", "regulator", "investigation", "fine", "probe"]),
    ("MACRO", ["federal reserve", "fed", "inflation", "interest rates", "jobs report", "gdp", "treasury yields", "recession", "tariff", "oil prices", "dollar"]),
    ("M_AND_A", ["acquisition", "merger", "takeover", "buyout", "deal to acquire"]),
]

POSITIVE_TERMS = ["beat", "surge", "rises", "gain", "record", "raises", "upgrade", "strong"]
NEGATIVE_TERMS = ["miss", "falls", "drop", "cuts", "downgrade", "lawsuit", "probe", "weak", "decline"]


def classify_information_type(title="", summary=""):
    text = f"{title} {summary}".lower()
    for label, terms in RULES:
        if any(term in text for term in terms):
            return label
    if any(term in text for term in ["stock market", "s&p 500", "nasdaq", "dow jones", "wall street"]):
        return "MARKET_NEWS"
    return "UNKNOWN"


def classify_sentiment(title="", summary="", provider_label=None):
    normalized = (provider_label or "").upper()
    if normalized in {"POSITIVE", "NEGATIVE", "NEUTRAL", "MIXED"}:
        return normalized
    text = f"{title} {summary}".lower()
    pos = sum(term in text for term in POSITIVE_TERMS)
    neg = sum(term in text for term in NEGATIVE_TERMS)
    if pos and neg:
        return "MIXED"
    if pos:
        return "POSITIVE"
    if neg:
        return "NEGATIVE"
    return "UNKNOWN"
