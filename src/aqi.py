"""Indian AQI from 24-hour PM means (CPCB breakpoints) and the GRAP stage it falls in."""

PM25 = [(0, 30), (30, 60), (60, 90), (90, 120), (120, 250), (250, 380)]
PM10 = [(0, 50), (50, 100), (100, 250), (250, 350), (350, 430), (430, 510)]
BANDS = [(0, 50), (50, 100), (100, 200), (200, 300), (300, 400), (400, 500)]
# WAQI publishes the US EPA index, not the concentration, so it has to be turned back into µg/m³.
US_PM25 = [(0, 12, 0, 50), (12, 35.4, 50, 100), (35.4, 55.4, 100, 150), (55.4, 150.4, 150, 200),
           (150.4, 250.4, 200, 300), (250.4, 350.4, 300, 400), (350.4, 500.4, 400, 500)]
US_PM10 = [(0, 54, 0, 50), (54, 154, 50, 100), (154, 254, 100, 150), (254, 354, 150, 200),
           (354, 424, 200, 300), (424, 504, 300, 400), (504, 604, 400, 500)]
STAGES = {1: (201, 300), 2: (301, 400), 3: (401, 450), 4: (451, 500)}


def sub_index(value, table):
    if value is None:
        return None
    if value < 0:
        raise ValueError("concentration cannot be negative")
    for (lo, hi), (a, b) in zip(table, BANDS):
        if value <= hi:
            return a + (value - lo) * (b - a) / (hi - lo)
    return 500.0


def aqi(pm25, pm10):
    """The higher of the two sub-indices; None when neither is known."""
    parts = [p for p in (sub_index(pm25, PM25), sub_index(pm10, PM10)) if p is not None]
    return round(max(parts)) if parts else None


def us_index_to_conc(index, table):
    for lo, hi, a, b in table:
        if index <= b:
            return lo + (index - a) * (hi - lo) / (b - a)
    return float(table[-1][1])


def stage(value):
    """0 means the air is below Stage I."""
    if value is None:
        return None
    return 4 if value > 450 else 3 if value > 400 else 2 if value > 300 else 1 if value > 200 else 0


def edge_distance(value):
    """How far the AQI is from the nearest stage boundary."""
    return min(abs(value - edge) for edge in (200.5, 300.5, 400.5, 450.5))
