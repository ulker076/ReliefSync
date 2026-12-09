-- ==========================================
-- ReliefSync Realistic Seed Data (English)
-- ==========================================

-- 1. Users (12 records across 3 roles)
INSERT INTO users (full_name, email, password_hash, role) VALUES
('Elena Vance', 'elena.vance@reliefsync.org', 'hash_coord_01', 'CRISIS_COORDINATOR'),
('Marcus Sterling', 'marcus.sterling@reliefsync.org', 'hash_coord_02', 'CRISIS_COORDINATOR'),
('Sarah Jenkins', 'sarah.jenkins@reliefsync.org', 'hash_log_01', 'LOGISTICS_OFFICER'),
('David Chen', 'david.chen@reliefsync.org', 'hash_log_02', 'LOGISTICS_OFFICER'),
('Olivia Brooks', 'olivia.brooks@reliefsync.org', 'hash_log_03', 'LOGISTICS_OFFICER'),
('Liam Carter', 'liam.carter@reliefsync.org', 'hash_log_04', 'LOGISTICS_OFFICER'),
('Noah Patel', 'noah.patel@reliefsync.org', 'hash_lead_01', 'FIELD_TEAM_LEADER'),
('Maya Lin', 'maya.lin@reliefsync.org', 'hash_lead_02', 'FIELD_TEAM_LEADER'),
('Lucas Meyer', 'lucas.meyer@reliefsync.org', 'hash_lead_03', 'FIELD_TEAM_LEADER'),
('Chloe Adams', 'chloe.adams@reliefsync.org', 'hash_lead_04', 'FIELD_TEAM_LEADER'),
('Ethan Wright', 'ethan.wright@reliefsync.org', 'hash_lead_05', 'FIELD_TEAM_LEADER'),
('Aria Gomez', 'aria.gomez@reliefsync.org', 'hash_lead_06', 'FIELD_TEAM_LEADER');

-- 2. Disaster Zones (10 records)
INSERT INTO disaster_zones (zone_name, city, disaster_type, severity_level, declared_at) VALUES
('Northern Fault Sector', 'San Francisco', 'EARTHQUAKE', 5, NOW() - INTERVAL '14 days'),
('Coastal Basin District', 'Miami', 'FLOOD', 4, NOW() - INTERVAL '10 days'),
('Pine Ridge Valley', 'Portland', 'WILDFIRE', 5, NOW() - INTERVAL '8 days'),
('Highland Gorge', 'Denver', 'LANDSLIDE', 3, NOW() - INTERVAL '12 days'),
('Riverbend Metro', 'New Orleans', 'FLOOD', 5, NOW() - INTERVAL '6 days'),
('Cedar Creek Region', 'Sacramento', 'WILDFIRE', 4, NOW() - INTERVAL '9 days'),
('Bayview Fault Line', 'Seattle', 'EARTHQUAKE', 4, NOW() - INTERVAL '5 days'),
('Oakwood Hills', 'Austin', 'WILDFIRE', 3, NOW() - INTERVAL '7 days'),
('Delta Harbor Zone', 'Houston', 'FLOOD', 4, NOW() - INTERVAL '4 days'),
('Summit Ridge Area', 'Salt Lake City', 'EARTHQUAKE', 2, NOW() - INTERVAL '3 days');

-- 3. Shelters (40 records across 10 zones)
INSERT INTO shelters (zone_id, shelter_name, location_address, capacity, current_occupancy, status, coordinator_id)
SELECT
    ((g - 1) % 10) + 1 AS zone_id,
    'Emergency Shelter #' || g AS shelter_name,
    (100 + g * 15) || ' Relief Ave, Sector ' || (((g - 1) % 10) + 1) AS location_address,
    cap,
    occ,
    CASE WHEN occ = cap THEN 'FULL' ELSE 'ACTIVE' END AS status,
    ((g - 1) % 2) + 1 AS coordinator_id
FROM (
    SELECT
        g,
        (200 + (g * 37) % 600) AS cap,
        LEAST((200 + (g * 37) % 600), (50 + (g * 83) % 620)) AS occ
    FROM generate_series(1, 40) AS g
) sub;

-- 4. Supply Items (15 essential items)
INSERT INTO supply_items (item_name, category, unit, central_stock_qty, critical_threshold) VALUES
('Bottled Water (1L Pack)', 'WATER', 'cases', 12000, 500),
('Water Purification Tablets', 'WATER', 'boxes', 4500, 200),
('Ready-to-Eat Meal Kits', 'FOOD', 'packs', 15000, 800),
('Infant Formula Cans', 'FOOD', 'cans', 3200, 150),
('High-Energy Protein Bars', 'FOOD', 'boxes', 6000, 300),
('Trauma First Aid Kits', 'MEDICAL', 'kits', 2500, 100),
('Antibiotic Supply Packs', 'MEDICAL', 'packs', 1800, 80),
('Insulin Cold Packs', 'MEDICAL', 'units', 950, 50),
('Thermal Emergency Blankets', 'SHELTER_GEAR', 'pieces', 8500, 400),
('4-Person Weatherproof Tents', 'SHELTER_GEAR', 'tents', 1400, 75),
('Portable Solar Lanterns', 'SHELTER_GEAR', 'units', 3100, 150),
('Foldable Camp Cots', 'SHELTER_GEAR', 'units', 2200, 120),
('Personal Hygiene Kits', 'HYGIENE', 'kits', 7000, 350),
('Medical-Grade Disinfectant', 'HYGIENE', 'bottles', 5400, 250),
('N95 Protective Masks (Box)', 'HYGIENE', 'boxes', 9000, 400);

-- 5. Shelter Inventories (~300 M:N records)
INSERT INTO shelter_inventories (shelter_id, item_id, quantity, last_updated)
SELECT
    s.shelter_id,
    i.item_id,
    ((s.shelter_id * 17 + i.item_id * 29) % 450) + 10 AS quantity,
    NOW() - ((s.shelter_id % 7) || ' days')::INTERVAL
FROM shelters s
CROSS JOIN supply_items i
WHERE (s.shelter_id + i.item_id) % 2 = 0
ON CONFLICT (shelter_id, item_id) DO NOTHING;

-- 6. Relief Teams (25 records)
INSERT INTO relief_teams (team_name, specialty, member_count, leader_id, availability_status)
SELECT
    'Response Team ' || CHR(64 + ((g - 1) % 26) + 1) || '-' || g,
    (ARRAY['SEARCH_RESCUE', 'MEDICAL', 'LOGISTICS', 'PSYCHOSOCIAL'])[1 + (g % 4)],
    6 + (g % 10),
    7 + (g % 6),
    CASE WHEN g <= 20 THEN 'DEPLOYED' ELSE 'AVAILABLE' END
FROM generate_series(1, 25) AS g;

-- 7. Team Deployments (60 M:N records, leaving zone 10 without active teams)
INSERT INTO team_deployments (team_id, zone_id, assigned_by, deployed_at, status)
SELECT
    ((g - 1) % 20) + 1 AS team_id,
    ((g - 1) % 9) + 1 AS zone_id,
    ((g - 1) % 2) + 1 AS assigned_by,
    NOW() - ((g % 15) || ' days')::INTERVAL,
    CASE WHEN g <= 35 THEN 'ACTIVE' ELSE 'COMPLETED' END
FROM generate_series(1, 60) AS g;

-- 8. Aid Shipments (400 records)
INSERT INTO aid_shipments (shelter_id, item_id, dispatched_by, quantity, shipment_status, shipped_at, delivered_at)
SELECT
    ((g - 1) % 40) + 1 AS shelter_id,
    ((g - 1) % 15) + 1 AS item_id,
    3 + (g % 4) AS dispatched_by,
    20 + (g * 7) % 200 AS quantity,
    CASE
        WHEN g % 10 = 0 THEN 'IN_TRANSIT'
        WHEN g % 15 = 0 THEN 'PENDING'
        ELSE 'DELIVERED'
    END AS shipment_status,
    NOW() - ((g % 30) || ' days')::INTERVAL AS shipped_at,
    CASE
        WHEN g % 10 = 0 OR g % 15 = 0 THEN NULL
        ELSE NOW() - ((g % 30) || ' days')::INTERVAL + INTERVAL '6 hours'
    END AS delivered_at
FROM generate_series(1, 400) AS g;

-- 9. Incident Reports (500 records)
INSERT INTO incident_reports (zone_id, shelter_id, reported_by, severity, description, reported_at, is_resolved)
SELECT
    ((g - 1) % 10) + 1 AS zone_id,
    ((g - 1) % 40) + 1 AS shelter_id,
    7 + (g % 6) AS reported_by,
    (ARRAY['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'])[1 + (g % 4)] AS severity,
    'Field incident #' || g || ': ' || (ARRAY[
        'Power generator failure reported at north wing',
        'Water supply pressure drop requiring immediate inspection',
        'Medical triage overflow due to incoming evacuees',
        'Access road blocked by debris near main perimeter',
        'Heating unit malfunction in family tent sector'
    ])[1 + (g % 5)] AS description,
    NOW() - ((g % 20) || ' days')::INTERVAL - ((g % 24) || ' hours')::INTERVAL,
    (g % 3 = 0)
FROM generate_series(1, 500) AS g;