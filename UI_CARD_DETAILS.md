# Functional Analysis for Warehouse Product UI

This project works best as a warehouse operations and dispatch tool, not as an AI demo. The UI should help users answer practical questions:

- What is slowing picking down?
- Which items or areas are most active?
- What is the best picking route?
- Which items are often picked together?
- How should deliveries be grouped?
- How many vehicles or trips are needed?
- How much distance or time are we saving?

## What Should Be Primary

These features make strong sense for warehouse and logistics users:

- order volume
- tracked SKUs
- congestion hotspots
- recommended pick route
- common item pairings
- next-item suggestions
- total deliveries
- vehicles or routes needed
- total route distance
- estimated delivery time
- distance or trip reduction
- route warnings

These are operational, easy to explain, and directly useful.

## What Should Be Secondary

These are fine for documentation, project defense, or an advanced view, but should not dominate the main product UI:

- FP-Growth
- Random Forest
- Gradient Boosting
- K-Means
- Clarke-Wright
- support
- lift
- confidence
- heuristic benchmark
- standard deviation
- academic-result wording

Users should feel like they are using a warehouse planning system, not tuning machine learning models.

## Warehouse Tab

### Strong product-facing cards

#### Items in Catalog
- Useful because it confirms the SKU scope and warehouse layout.
- Better label: `Tracked SKUs`

#### Orders Analyzed
- Useful because it shows how much historical order data the insights come from.
- Good label as-is.

#### Path Improvement
- Useful because it translates optimization into distance saved.
- Better label: `Picking Distance Saved`
- Better subtitle: `Compared with an unoptimized pick sequence`

#### Heatmap
- One of the strongest features.
- Helps managers see congestion, demand hotspots, and layout pressure.
- Better title: `Congestion Heatmap`

#### Path Optimizer
- One of the strongest operational tools.
- Directly helps pickers and supervisors plan an efficient route.
- Better title: `Pick Route Planner`

#### Optimized Picking Path
- Strong because it turns the model output into a route workers can follow.
- Focus on stop order, walking distance, and savings.
- Keep technical benchmark details secondary.

### Useful but should be reframed

#### Rules Found / FP-Growth Rules / Association Rules
- The underlying insight is valuable: items often picked together.
- The current wording is too academic.
- Better labels:
  `Common Item Pairings`
  `Common Picking Patterns`
  `Items Often Picked Together`

#### AI Sequence Predictor
- Useful as a smart recommendation tool.
- Better if framed as assisted picking rather than AI for its own sake.
- Better labels:
  `Suggested Next Items`
  `Pick Recommendation`

### Lower priority for daily use

#### Detailed association metrics
- Confidence, lift, and support are more useful for analysts than frontline warehouse users.
- Keep available, but not as main-screen language.

## Delivery Tab

### Strong product-facing cards

#### Total Deliveries
- Clear workload metric.
- Good label as-is.

#### Vehicles Used
- Strong dispatch metric.
- Good label, though `Routes Needed` or `Trips Needed` may fit some operations better.

#### Optimized Distance
- Useful because it shows total planned route effort.
- Better label: `Total Route Distance`

#### Distance Saved
- Excellent KPI for product value.
- Good label as-is.

#### Route Optimizer
- Core feature of the delivery module.
- Better button label: `Plan Delivery Routes`
- `Number of clusters` is too technical; better as `Delivery groups` or an advanced option.

#### ETA Predictor
- Useful for dispatch planning and customer promise windows.
- Better label: `Estimated Delivery Time`

#### Delivery Map
- One of the strongest cards in the whole product.
- Helps dispatchers understand routes immediately.
- Keep route warnings, but phrase them in business language.

#### Distance by Vehicle
- Useful for spotting route imbalance.
- Good label, though `Distance by Route` may be even clearer.

#### Route Details
- Strong operational detail for supervisors and dispatch teams.
- In future, add area or locality, not just stop IDs.

### Useful but should be secondary

#### ETA Model
- Training controls feel more like admin or demo functionality than daily warehouse use.
- Better moved to settings or an admin area in a real product.

#### Optimization Comparison
- Good for demos, reviews, and project defense.
- Less important as a primary operational card.
- Replace labels like `Academic result` and `Naive baseline` with simpler business wording if kept.

## Recommended Terminology Changes

Current term -> Better product term

- `Items in Catalog` -> `Tracked SKUs`
- `FP-Growth Rules` -> `Common Picking Patterns`
- `Rules Found` -> `Common Item Pairings`
- `AI Sequence Predictor` -> `Suggested Next Items`
- `Path Optimizer` -> `Pick Route Planner`
- `Path Improvement` -> `Picking Distance Saved`
- `Run Full Optimizer` -> `Plan Delivery Routes`
- `Number of clusters` -> `Delivery groups`
- `Optimized Distance` -> `Total Route Distance`
- `ETA Predictor` -> `Estimated Delivery Time`
- `Academic result` -> remove
- `Naive (Out-and-Back)` -> `Without route planning`
- `AI-Optimized` -> `Planned with route optimization`

## Final Recommendation

The most product-ready parts of the system are:

- congestion heatmap
- pick route planning
- item pairing insight
- next-item recommendation
- delivery route planning
- ETA estimation
- route map and workload views

The main improvement needed is terminology. Keep the intelligence in the backend, but make the UI sound operational, simple, and decision-focused. That will make the project feel much more like a real warehouse product.
