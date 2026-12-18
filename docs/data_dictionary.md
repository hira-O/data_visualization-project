# Data dictionary

Every file the dashboard reads lives in `data/exports/`. The browser only draws; all cleaning, joining and reduction happens in the notebooks.

## Sources

| Source | Grain | Used for |
| --- | --- | --- |
| CelesTrak SATCAT | One row per catalogued object (about 71,000) | Object type, owner, launch and decay dates, apogee, perigee, inclination |
| CelesTrak GP elements (OMM) | One element set per active satellite (16,928) | SGP4 positions, launch year, altitude, constellation, passes over Pakistan |
| World Bank `IT.NET.USER.ZS` and income groups | Country × year | Share of people online, income group |
| TeleGeography submarine cable map | Cable routes and landing points | Cable lines, landing points per country |
| Kaggle, All Space Missions from 1957 | One row per launch (to August 2020) | Launch sites, outcomes |
| Published factors | Constants | 0.12 kg Al₂O₃ per kg re-entered (Ferreira et al. 2024); orbit capacity loss by 2100 (Parker and Linares 2025, MIT); about 99% of international traffic on cables (UN News 2026) |

## Files by notebook

### Notebook 01, SATCAT base table

| File | Shape | Fields |
| --- | --- | --- |
| `kpis.json` | object | `as_of`, `objects_catalogued`, `objects_in_orbit`, `payloads_in_orbit`, `debris_in_orbit`, `rocket_bodies_in_orbit`, `starlink_in_orbit`, `reentries_last_year`, `starlink_share_of_payloads_%` |
| `population_by_year.json` | list, one per year 1957 to today | `year`, `Payload`, `Rocket body`, `Debris`, `Unknown`, `total` (objects in orbit at year end) |
| `reentries_by_year.json` | list, one per year | `year`, counts by type, `total` (objects whose decay date falls in that year) |
| `payloads_launched_by_year.json` | list | `launch_year`, `payloads_launched` |
| `altitude_shells.json` | list, one per 50 km shell | `shell_low_km`, `count`, `density` (per billion km³), counts by type |
| `top_debris_events.json` | list, top 10 | `launch_designator`, `parent_name`, `parent_owner`, `debris_pieces`, `debris_in_orbit` |
| `owners_payloads.json` | list | `OWNER` (SATCAT owner code), `payloads_in_orbit`, `payloads_ever` |
| `debris_cloud_sample.json` | list, 10,000 rows | `t` (P, R, D, U = payload, rocket body, debris, unknown), `a` apogee km, `p` perigee km, `i` inclination degrees. Stratified by type so each type keeps its real share |
| `correlation_matrix.json` | object | `features`, `r` (Pearson matrix) |
| `chi_square.json` | list | `test`, `chi2`, `dof`, `p_value`, `cramers_v`, `n`, `reject_h0`, `observed` (contingency table) |
| `pca_kmeans_3d.json`, `countries_dendrogram.json` | object | Earlier clustering exports, kept for reference; the dashboard now uses the notebook 05 versions |

### Notebook 02, connectivity

| File | Shape | Fields |
| --- | --- | --- |
| `satellites_omm.json` | list, 16,928 rows | CCSDS OMM fields (`OBJECT_NAME`, `OBJECT_ID`, `EPOCH`, `MEAN_MOTION`, `ECCENTRICITY`, `INCLINATION`, `RA_OF_ASC_NODE`, `ARG_OF_PERICENTER`, `MEAN_ANOMALY`, `BSTAR`, ...), plus `constellation` and `over_pakistan` (crossed Pakistan in a 24 hour SGP4 run) |
| `pakistan_overhead_hourly.json` | list, 24 rows | `hour_pkt`, `overhead`, `Starlink`, `OneWeb`, `Other` (average satellites with ground point inside Pakistan) |
| `constellations.json` | list | `constellation`, `operator`, `purpose`, `satellites`, `median_alt_km` |
| `countries_connectivity.json` | list, one per country | `iso3`, `country`, `region`, `income`, `internet_pct`, `year` (of that value), `payloads_ever`, `payloads_in_orbit`, `landing_points` |
| `internet_vs_satellites_stats.json` | object | Pearson and Spearman results for satellites vs internet use |
| `cables.geojson`, `landing_points.json` | GeoJSON, list | Cable routes; landing points with `name`, `iso3`, `lat`, `lon` |

### Notebook 03, atmosphere and launches

| File | Shape | Fields |
| --- | --- | --- |
| `reentries_al2o3.json` | list, 1990 to today | `year`, `payload_reentries`, `starlink_reentries`, `al2o3_low_t`, `al2o3_mid_t`, `al2o3_high_t` |
| `launch_sites.json` | list | `site_key`, `country`, `lat`, `lon`, `launches`, `failures`, `failure_rate_%`, `first_year`, `last_year` |
| `launches_by_year_outcome.json` | list | `year`, `Success`, `Failure`, `Partial Failure`, `Prelaunch Failure` |
| `chi_square_launch.json` | list | Same shape as `chi_square.json` |
| `climate_capacity.json` | object | `source`, `altitude_band_km`, `capacity_reduction_2100_%` (`low`, `high`), `note` |

### Notebook 04, story layer (`notebooks/04_story_layer.py`, standard library only)

| File | Shape | Fields |
| --- | --- | --- |
| `fleet_compact.json` | object of parallel arrays | `groups`; per satellite `y` launch year, `h` mean altitude km, `i` inclination, `o` right ascension of node, `u` argument of latitude, `g` group index |
| `shells_by_year.json` | object | `bin_km` (25), `bins`, `groups`, `frames` (per year: cumulative counts per group per shell, for satellites working today) |
| `flows_by_year.json` | list | `year`, `added` (stock change + re-entries), `removed` (negative re-entries), `net`, `in_orbit` |
| `scenarios.json` | object | `history`, `years`, `assumptions` (exit rates, added per year, start stock), `scenarios` (`key`, `label`, `mid`, `low`, `high`) |
| `countries_story.json` | list | `countries_connectivity.json` with stale values set to missing, plus `stale` and `cluster` |
| `data_issues.json` | list | `country`, `iso3`, `value`, `year`, `rule`, `action` |
| `wealth_check.json` | object | `overall` and per income group: `n`, `spearman`, `median_internet`, `share_with_satellites`; `pakistan` |
| `landing_groups.json` | list | `group`, `n`, `q1`, `median`, `q3`, `points` (every country in the group) |

### Notebook 05, clustering and quality (`notebooks/05_clustering_and_quality.py`, numpy, scipy, scikit-learn)

| File | Shape | Fields |
| --- | --- | --- |
| `orbit_clusters.json` | object | `features`, `ks`, `inertia` (elbow), `silhouette`, chosen `k`, `profiles` (`name`, `n`, `share`, `median_alt_km`, `median_incl`, `types`), `points` (plotting sample) |
| `pca_2d.json` | object | `features`, `explained_variance`, `loadings` (PC1, PC2 per feature), `points` (`x`, `y`, cluster `c`) |
| `country_clusters.json` | object | `features`, `method`, `silhouette` by k, `k`, `cut_height`, `max_height`, `tree` (truncated dendrogram), `profiles`, `ari_vs_income`, `crosstab`, `pakistan_cluster`, `points` |
| `outliers.json` | object | `altitude` (per type: quartiles, fences, `iqr_outliers`, `z_outliers`, `geo_objects`, `outlier_sample`), `internet`, `decision` |
| `sankey.json` | object | `links` (`source`, `target`, `value`) for type → orbit zone → altitude band, `note` |
| `pakistan_satellites.json` | object | `satellites` (`name`, `norad`, `launch_year`, `intl_id`, `alt_km`, `incl`, `orbit`, `over_pakistan_24h`), `payloads_in_orbit`, `payloads_ever`, `crossing_24h` |

## Rules applied in the story layer

| Rule | Where | Why |
| --- | --- | --- |
| Internet values older than 2010 are missing, not zero | 04 | Four places carried a 1990 or 2004 reading of 0% as their latest value |
| Altitude is log scaled before clustering | 05 | Otherwise geostationary distances dominate every Euclidean distance |
| k for K-means is the best silhouette with at least 4 groups | 05 | k = 2 or 3 only separates low from high orbit |
| k for countries is the best silhouette with at least 3 groups | 05 | Two groups only separate the least connected countries from the rest |
| Altitude outliers are kept | 05 | IQR and z score flag real geostationary and elliptical orbits, not errors |
| Scenario re-entries are a share of last year's stock | 04 | Mean of 2021 to 2025; the band uses the lowest and highest yearly share |

The full run log of notebooks 04 and 05 is in `docs/story_layer_log.txt`.
