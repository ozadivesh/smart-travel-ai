# SmartTrip AI Itinerary Generator

## Generation Flow

1. Validate travel dates, duration, budget, and traveler count.
2. Resolve the requested destination in the database.
3. Load attraction records for that destination.
4. Rank attractions by interest relevance.
5. Arrange each interest group geographically using approximate Haversine distance.
6. Remove duplicate attraction names.
7. Allocate visits to morning and afternoon slots.
8. Add an estimated evening meal and rest period.
9. Estimate activities, meals, and local transportation costs.
10. Save the resulting JSON itinerary for the authenticated user.

## Cost Estimates

The generator uses project-owned planning estimates:

- Activity cost: ₹250 per attraction per person
- Meal cost: ₹500 per person per day
- Local transportation: ₹600 per day

These are planning estimates only. The system does not claim live prices or verified bookings.

## Missing Data

- A missing destination returns general planning slots instead of invented attraction names.
- Missing attraction coordinates do not cause an exception and are excluded from proximity confidence.
- A missing attraction catalog produces morning and afternoon general planning entries.
- An insufficient budget adds an `over_budget` status and warning.

## ML Integration

The itinerary endpoint consults the existing TF-IDF/cosine destination ranker and reports:

- Whether ML ranking was available
- The requested destination's ML match score when present
- The model name used

It does not replace the destination requested by the itinerary user.

## Persistence

Generated itineraries use the existing `Itinerary` table and remain retrievable through:

```text
GET /api/itinerary/{itinerary_id}
GET /api/itineraries
PUT /api/itinerary/{itinerary_id}
DELETE /api/itinerary/{itinerary_id}
```
