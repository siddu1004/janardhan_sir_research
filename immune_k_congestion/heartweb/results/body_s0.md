# HeartWeb body — seed 0, 30 days, 15-min steps (2880 steps)

Synthetic: IEEE 30-bus (PyPower case30), one load rhythm per area, economic dispatch on cost only, uniform 30 MW line limit (both ends).

## Areas (from the grid's Laplacian modes)

| Area | Type | Buses | Base load (MW) |
|---|---|---|---:|
| 0 | residential | 1, 2, 3, 4, 5, 6, 7, 8, 28 | 84.5 |
| 1 | industrial | 12, 13, 14, 15, 16, 18, 19, 20, 23, 24, 25, 26, 27, 29, 30 | 72.4 |
| 2 | commercial | 9, 10, 11, 17, 21, 22 | 32.3 |

## Outcome

- Power flows converged: 2880/2880
- Steps congested (any line > limit): 148 (5.1%)
- Steps in persistent congestion (>= 30 min): 140 (4.9%)
- One-step congestion blips: 8
- Max line loading: 112.7%
- Min bus voltage: 0.9403 pu
- Jacobian smallest singular value: 0.186 to 0.219

## Events

| Kind | Count | Real | Steps active | Steps congested while active |
|---|---:|---|---:|---:|
| wind | 137 | False | 132 | 10 |
| heatwave | 3 | True | 288 | 45 |
| demand_spike | 4 | True | 28 | 0 |
| line_outage | 3 | True | 40 | 20 |
| gen_trip | 2 | True | 19 | 0 |

## Lines that congest most

| Branch (from-to) | Steps over limit |
|---|---:|
| 21-22 | 78 |
| 6-8 | 67 |
| 4-6 | 3 |
