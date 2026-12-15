"""Bangladesh districts with approximate centre coordinates (lat, lon).

Farmers and experts pick a district when they register. The coordinates are what the
nearest-expert matching uses, so nobody has to type latitude/longitude.
"""

DISTRICTS = {
    # Dhaka division
    "Dhaka": (23.81, 90.41), "Gazipur": (23.99, 90.42), "Narayanganj": (23.63, 90.50),
    "Narsingdi": (23.92, 90.72), "Manikganj": (23.86, 90.00), "Munshiganj": (23.55, 90.53),
    "Tangail": (24.25, 89.92), "Kishoreganj": (24.43, 90.78), "Faridpur": (23.60, 89.84),
    "Gopalganj": (23.01, 89.83), "Madaripur": (23.17, 90.20), "Rajbari": (23.76, 89.64),
    "Shariatpur": (23.22, 90.35),
    # Chattogram division
    "Chattogram": (22.36, 91.78), "Cox's Bazar": (21.45, 91.98), "Cumilla": (23.46, 91.18),
    "Brahmanbaria": (23.96, 91.11), "Chandpur": (23.23, 90.65), "Feni": (23.02, 91.40),
    "Lakshmipur": (22.94, 90.84), "Noakhali": (22.87, 91.10), "Khagrachhari": (23.12, 91.98),
    "Rangamati": (22.65, 92.17), "Bandarban": (22.20, 92.22),
    # Rajshahi division
    "Rajshahi": (24.37, 88.60), "Bogura": (24.85, 89.37), "Joypurhat": (25.10, 89.02),
    "Naogaon": (24.80, 88.93), "Natore": (24.42, 89.00), "Chapainawabganj": (24.60, 88.28),
    "Pabna": (24.00, 89.23), "Sirajganj": (24.45, 89.70),
    # Khulna division
    "Khulna": (22.82, 89.55), "Bagerhat": (22.66, 89.79), "Chuadanga": (23.64, 88.85),
    "Jashore": (23.17, 89.21), "Jhenaidah": (23.54, 89.17), "Kushtia": (23.90, 89.12),
    "Magura": (23.49, 89.42), "Meherpur": (23.76, 88.63), "Narail": (23.17, 89.50),
    "Satkhira": (22.72, 89.07),
    # Barishal division
    "Barishal": (22.70, 90.37), "Barguna": (22.15, 90.13), "Bhola": (22.69, 90.65),
    "Jhalokati": (22.64, 90.20), "Patuakhali": (22.36, 90.33), "Pirojpur": (22.58, 89.97),
    # Sylhet division
    "Sylhet": (24.90, 91.87), "Habiganj": (24.38, 91.42), "Moulvibazar": (24.48, 91.77),
    "Sunamganj": (25.07, 91.40),
    # Rangpur division
    "Rangpur": (25.75, 89.25), "Dinajpur": (25.63, 88.64), "Gaibandha": (25.33, 89.53),
    "Kurigram": (25.81, 89.65), "Lalmonirhat": (25.99, 89.28), "Nilphamari": (25.93, 88.86),
    "Panchagarh": (26.34, 88.56), "Thakurgaon": (26.03, 88.46),
    # Mymensingh division
    "Mymensingh": (24.75, 90.41), "Jamalpur": (24.92, 89.94), "Netrokona": (24.87, 90.73),
    "Sherpur": (25.02, 90.02),
}

_LOWER = {name.lower(): name for name in DISTRICTS}


def lookup(area: str):
    """Return (canonical_name, lat, lon) for a district name, or None if unknown."""
    name = _LOWER.get((area or "").strip().lower())
    if name is None:
        return None
    lat, lon = DISTRICTS[name]
    return name, lat, lon


def names():
    """All district names, sorted (the app shows them in a picker)."""
    return sorted(DISTRICTS)
