-- ==========================================
-- ReliefSync Database Schema (3NF)
-- ==========================================

-- 1. Users and Roles
CREATE TABLE users (
    user_id SERIAL PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(120) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(30) NOT NULL CHECK (role IN ('CRISIS_COORDINATOR', 'LOGISTICS_OFFICER', 'FIELD_TEAM_LEADER')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2. Disaster Zones
CREATE TABLE disaster_zones (
    zone_id SERIAL PRIMARY KEY,
    zone_name VARCHAR(120) NOT NULL,
    city VARCHAR(80) NOT NULL,
    disaster_type VARCHAR(30) NOT NULL CHECK (disaster_type IN ('EARTHQUAKE', 'FLOOD', 'WILDFIRE', 'LANDSLIDE', 'OTHER')),
    severity_level INT NOT NULL CHECK (severity_level BETWEEN 1 AND 5),
    declared_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. Emergency Shelters
CREATE TABLE shelters (
    shelter_id SERIAL PRIMARY KEY,
    zone_id INT NOT NULL REFERENCES disaster_zones(zone_id) ON DELETE CASCADE,
    shelter_name VARCHAR(120) NOT NULL,
    location_address VARCHAR(255) NOT NULL,
    capacity INT NOT NULL CHECK (capacity > 0),
    current_occupancy INT NOT NULL DEFAULT 0 CHECK (current_occupancy >= 0 AND current_occupancy <= capacity),
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'FULL', 'CLOSED')),
    coordinator_id INT REFERENCES users(user_id) ON DELETE SET NULL
);

-- 4. Supply Items (including Central Warehouse Stock)
CREATE TABLE supply_items (
    item_id SERIAL PRIMARY KEY,
    item_name VARCHAR(100) UNIQUE NOT NULL,
    category VARCHAR(50) NOT NULL CHECK (category IN ('FOOD', 'WATER', 'MEDICAL', 'SHELTER_GEAR', 'HYGIENE')),
    unit VARCHAR(20) NOT NULL,
    central_stock_qty INT NOT NULL DEFAULT 0 CHECK (central_stock_qty >= 0),
    critical_threshold INT NOT NULL DEFAULT 50 CHECK (critical_threshold >= 0)
);

-- 5. Shelter Inventories (M:N Junction Table - Composite Primary Key)
CREATE TABLE shelter_inventories (
    shelter_id INT NOT NULL REFERENCES shelters(shelter_id) ON DELETE CASCADE,
    item_id INT NOT NULL REFERENCES supply_items(item_id) ON DELETE RESTRICT,
    quantity INT NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    last_updated TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (shelter_id, item_id)
);

-- 6. Relief Teams
CREATE TABLE relief_teams (
    team_id SERIAL PRIMARY KEY,
    team_name VARCHAR(100) UNIQUE NOT NULL,
    specialty VARCHAR(40) NOT NULL CHECK (specialty IN ('SEARCH_RESCUE', 'MEDICAL', 'LOGISTICS', 'PSYCHOSOCIAL')),
    member_count INT NOT NULL CHECK (member_count > 0),
    leader_id INT REFERENCES users(user_id) ON DELETE SET NULL,
    availability_status VARCHAR(20) NOT NULL DEFAULT 'AVAILABLE' CHECK (availability_status IN ('AVAILABLE', 'DEPLOYED', 'OFF_DUTY'))
);

-- 7. Team Deployments (M:N Junction Table - Surrogate Primary Key)
CREATE TABLE team_deployments (
    deployment_id SERIAL PRIMARY KEY,
    team_id INT NOT NULL REFERENCES relief_teams(team_id) ON DELETE CASCADE,
    zone_id INT NOT NULL REFERENCES disaster_zones(zone_id) ON DELETE CASCADE,
    assigned_by INT REFERENCES users(user_id) ON DELETE SET NULL,
    deployed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED'))
);

-- 8. Aid Shipments (ACID Transaction Target)
CREATE TABLE aid_shipments (
    shipment_id SERIAL PRIMARY KEY,
    shelter_id INT NOT NULL REFERENCES shelters(shelter_id) ON DELETE CASCADE,
    item_id INT NOT NULL REFERENCES supply_items(item_id) ON DELETE RESTRICT,
    dispatched_by INT REFERENCES users(user_id) ON DELETE SET NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    shipment_status VARCHAR(20) NOT NULL DEFAULT 'IN_TRANSIT' CHECK (shipment_status IN ('PENDING', 'IN_TRANSIT', 'DELIVERED', 'CANCELLED')),
    shipped_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    delivered_at TIMESTAMP
);

-- 9. Incident Reports
CREATE TABLE incident_reports (
    report_id SERIAL PRIMARY KEY,
    zone_id INT NOT NULL REFERENCES disaster_zones(zone_id) ON DELETE CASCADE,
    shelter_id INT REFERENCES shelters(shelter_id) ON DELETE SET NULL,
    reported_by INT REFERENCES users(user_id) ON DELETE SET NULL,
    severity VARCHAR(20) NOT NULL CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    description TEXT NOT NULL,
    reported_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_resolved BOOLEAN NOT NULL DEFAULT FALSE
);
-- 9. Incident Reports
CREATE TABLE incident_reports (
    report_id SERIAL PRIMARY KEY,
    zone_id INT NOT NULL REFERENCES disaster_zones(zone_id) ON DELETE CASCADE,
    shelter_id INT REFERENCES shelters(shelter_id) ON DELETE SET NULL,
    reported_by INT REFERENCES users(user_id) ON DELETE SET NULL,
    severity VARCHAR(20) NOT NULL CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    description TEXT NOT NULL,
    reported_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_resolved BOOLEAN NOT NULL DEFAULT FALSE
);

-- ==========================================
-- Performance Indexes
-- ==========================================
CREATE INDEX idx_incident_reports_zone_id ON incident_reports(zone_id, severity, is_resolved);
CREATE INDEX idx_team_deployments_zone_status ON team_deployments(zone_id, status);
CREATE INDEX idx_shelters_zone_id ON shelters(zone_id);
CREATE INDEX idx_aid_shipments_shelter_item ON aid_shipments(shelter_id, item_id);