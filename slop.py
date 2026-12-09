SLOP_PHRASES = [
    "revolutionize your workflow",
    "unlock seamless",
    "empower your business",
    "elevate your experience",
    "game-changing",
    "cutting-edge solutions",
    "seamlessly integrate",
    "unleash your potential",
    "transform your business",
    "next-generation solutions",
    "reimagine the future",
    "supercharge your productivity",
    "all-in-one solution",
    "effortlessly manage",
    "the future is here",
]


def detect_copywriting(text: str) -> dict:
    text = " ".join(text.lower().split())

    matches = [phrase for phrase in SLOP_PHRASES if phrase in text]

    return {
        "slop_copywriting": matches,
        "slop_copywriting_count": len(matches),
    }
