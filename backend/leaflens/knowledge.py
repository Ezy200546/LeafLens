"""M4 - Advisory knowledge base (FR-07, FR-08).

IMPORTANT: this text is a DRAFT written from general rice-pathology guidance.
It must be reviewed by an agricultural expert before real use (see proposal FR-07).
"""

DISEASES = {
    "healthy": {
        "name": "Healthy leaf",
        "symptoms": "Uniform green colour, no spots, streaks or dried tips.",
        "treatment": [
            "No treatment needed.",
            "Keep scouting the field every few days, especially after rain.",
            "Maintain balanced fertiliser and avoid water stress.",
        ],
        "prevention": ["Use clean certified seed.", "Keep field and bunds free of weeds."],
    },
    "blast": {
        "name": "Rice Leaf Blast",
        "symptoms": "Diamond or spindle-shaped lesions with gray-green or ashy centres and dark brown borders.",
        "treatment": [
            "Ask a local expert about a blast-specific fungicide (for example tricyclazole) and follow the label dose.",
            "Reduce nitrogen fertiliser; excess nitrogen makes blast worse.",
            "Remove and destroy badly infected plants.",
        ],
        "prevention": [
            "Plant blast-resistant varieties.",
            "Avoid very dense planting and keep good drainage.",
            "Treat seed before sowing.",
        ],
    },
    "brown_spot": {
        "name": "Brown Spot",
        "symptoms": "Small circular to oval dark brown spots, often with a yellow halo.",
        "treatment": [
            "Correct nutrient deficiency (potassium and balanced NPK); brown spot is common on poor soil.",
            "Ask a local expert about a suitable fungicide if infection is spreading.",
            "Avoid water stress in the field.",
        ],
        "prevention": ["Use healthy, treated seed.", "Apply balanced fertiliser.", "Clear infected crop residue."],
    },
    "bacterial_blight": {
        "name": "Bacterial Leaf Blight",
        "symptoms": "Water-soaked yellow to straw-coloured stripes that start at leaf tips or edges and dry out.",
        "treatment": [
            "Drain the field and avoid flooding from infected fields.",
            "Stop applying nitrogen until symptoms reduce.",
            "Fungicides do not work on bacteria: ask a local expert before spraying anything.",
        ],
        "prevention": [
            "Plant resistant varieties.",
            "Do not clip leaf tips at transplanting.",
            "Keep tools and boots clean between fields.",
        ],
    },
}

CLASS_ORDER = ["healthy", "blast", "brown_spot", "bacterial_blight"]


def advice(key: str) -> dict:
    d = DISEASES[key]
    return {"key": key, **d}
