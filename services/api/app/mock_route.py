"""The demo route: Koramangala to Indiranagar metro, about 7.0 km, so the meter fare comes to ₹126.

These points are an approximate, blocky path chosen for the demo. They are NOT a real road trace
and the length was tuned to 7.0 km on purpose. Replace with real routing (e.g. OSRM) for production.
"""

from .route import Polyline

MOCK_ORIGIN_NAME = "Koramangala"
MOCK_DESTINATION_NAME = "Indiranagar metro"

MOCK_ROUTE_POINTS = (
    (12.9352, 77.6245),  # Koramangala (start)
    (12.9352, 77.6340),
    (12.9530, 77.6340),
    (12.9530, 77.6400),
    (12.9530, 77.64278),
    (12.9710, 77.64278),
    (12.9710, 77.6408),
    (12.9784, 77.6408),  # Indiranagar metro (end)
)

MOCK_ROUTE = Polyline(MOCK_ROUTE_POINTS)
