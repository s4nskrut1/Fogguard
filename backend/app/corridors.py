"""Geographically grounded winter fog-prone road corridors.

Coordinates approximate real highway alignments in the Indo-Gangetic Plain
(Northern India), where dense radiation winter fog routinely impacts expressway
visibility. Individual corridor observations derived from weather models or
demo scenarios are explicitly labelled as model estimates or simulated data.
"""

from __future__ import annotations

from app.models import Corridor


DEFAULT_CORRIDORS: list[Corridor] = [
    Corridor(
        corridor_id="yamuna-exp-noida-mathura",
        name="Yamuna Expressway (Noida – Mathura)",
        highway_code="YEW",
        region="NCR – Uttar Pradesh",
        start_city="Greater Noida",
        end_city="Mathura",
        length_km=118.0,
        center_lat=27.898,
        center_lon=77.674,
        coordinates=[
            [28.4744, 77.5040],
            [28.3160, 77.5470],
            [28.1490, 77.5920],
            [27.9920, 77.6480],
            [27.8350, 77.6890],
            [27.6750, 77.7210],
            [27.4924, 77.6737],
        ],
        historical_fog_index=0.88,
        notes="Open agricultural stretch with frequent dense radiation fog between 01:00 and 09:00 IST.",
    ),
    Corridor(
        corridor_id="nh44-delhi-panipat-ambala",
        name="NH-44 Grand Trunk (Delhi – Ambala)",
        highway_code="NH-44",
        region="Delhi – Haryana",
        start_city="Singhu Border",
        end_city="Ambala",
        length_km=178.0,
        center_lat=29.591,
        center_lon=76.968,
        coordinates=[
            [28.8562, 77.1296],
            [29.0588, 77.0856],
            [29.3909, 76.9635],
            [29.6857, 76.9905],
            [29.9695, 76.8783],
            [30.3782, 76.7767],
        ],
        historical_fog_index=0.82,
        notes="High freight density corridor crossing canal and paddy belts susceptible to low visibility.",
    ),
    Corridor(
        corridor_id="agra-lucknow-west",
        name="Agra–Lucknow Expressway (Agra – Kannauj)",
        highway_code="ALE",
        region="Uttar Pradesh",
        start_city="Agra",
        end_city="Kannauj",
        length_km=196.0,
        center_lat=27.054,
        center_lon=79.021,
        coordinates=[
            [27.1767, 78.0081],
            [27.1100, 78.3800],
            [27.0320, 78.7300],
            [26.9850, 79.1300],
            [26.9920, 79.5100],
            [27.0514, 79.9137],
        ],
        historical_fog_index=0.85,
        notes="High-speed access-controlled expressway with documented winter visibility drops below 200 m.",
    ),
    Corridor(
        corridor_id="delhi-meerut-exp",
        name="Delhi–Meerut Expressway (Ghaziabad – Meerut)",
        highway_code="NE-3",
        region="NCR – Uttar Pradesh",
        start_city="Ghaziabad",
        end_city="Meerut",
        length_km=68.0,
        center_lat=28.805,
        center_lon=77.542,
        coordinates=[
            [28.6410, 77.3190],
            [28.6692, 77.4538],
            [28.7450, 77.5110],
            [28.8420, 77.5880],
            [28.9845, 77.7064],
        ],
        historical_fog_index=0.72,
        notes="Heavy commuter arterial linking eastern Delhi suburbs with Meerut.",
    ),
    Corridor(
        corridor_id="epe-kundli-palwal",
        name="Eastern Peripheral Expressway (Kundli – Palwal)",
        highway_code="NE-2",
        region="NCR – Haryana / UP",
        start_city="Kundli",
        end_city="Palwal",
        length_km=135.0,
        center_lat=28.487,
        center_lon=77.552,
        coordinates=[
            [28.8780, 77.1100],
            [28.8650, 77.3300],
            [28.7650, 77.5600],
            [28.5600, 77.6200],
            [28.3400, 77.5200],
            [28.1487, 77.3320],
        ],
        historical_fog_index=0.79,
        notes="Bypass ring serving night-time heavy vehicles across Yamuna floodplains.",
    ),
    Corridor(
        corridor_id="nh19-mathura-agra",
        name="NH-19 Corridor (Mathura – Agra)",
        highway_code="NH-19",
        region="Uttar Pradesh",
        start_city="Mathura",
        end_city="Agra",
        length_km=58.0,
        center_lat=27.332,
        center_lon=77.840,
        coordinates=[
            [27.4924, 77.6737],
            [27.3810, 77.7420],
            [27.2750, 77.8780],
            [27.1767, 78.0081],
        ],
        historical_fog_index=0.76,
        notes="Mixed-traffic highway bordering riverine low-lying terrain.",
    ),
]
