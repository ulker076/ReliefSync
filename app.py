import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
import pg8000.dbapi

app = Flask(__name__)
app.secret_key = "reliefsync_dev_secret_key"

# ==========================================
# PostgreSQL Connection Settings
# ==========================================
DB_HOST = "localhost"
DB_PORT = 5432
DB_NAME = "reliefsync"
DB_USER = "postgres"
DB_PASS = os.environ.get("DB_PASSWORD", "postgres")

ROLE_MAP = {
    "CRISIS_COORDINATOR": {"user_id": 1, "name": "Elena Vance", "label": "Crisis Coordinator (Admin)"},
    "LOGISTICS_OFFICER": {"user_id": 3, "name": "Sarah Jenkins", "label": "Logistics Officer"},
    "FIELD_TEAM_LEADER": {"user_id": 7, "name": "Noah Patel", "label": "Field Team Leader"},
}


def get_db_connection():
    return pg8000.dbapi.connect(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
    )


def fetchall_dict(cur):
    cols = [desc[0] for desc in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def fetchone_dict(cur):
    row = cur.fetchone()
    if row is None:
        return None
    cols = [desc[0] for desc in cur.description]
    return dict(zip(cols, row))


def get_current_role():
    role = session.get("role", "CRISIS_COORDINATOR")
    if role not in ROLE_MAP:
        role = "CRISIS_COORDINATOR"
    return role


# ==========================================
# 1. Home & Role Switcher (RBAC)
# ==========================================
@app.route("/")
def index():
    role = get_current_role()
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM disaster_zones) AS total_zones,
            (SELECT COUNT(*) FROM shelters) AS total_shelters,
            (SELECT COUNT(*) FROM supply_items) AS total_items,
            (SELECT COUNT(*) FROM aid_shipments) AS total_shipments,
            (SELECT COUNT(*) FROM incident_reports WHERE is_resolved = FALSE) AS open_incidents
        """
    )
    stats = fetchone_dict(cur)
    cur.close()
    conn.close()
    return render_template("index.html", role=role, role_info=ROLE_MAP[role], roles=ROLE_MAP, stats=stats)


@app.route("/switch_role", methods=["POST"])
def switch_role():
    selected_role = request.form.get("role")
    if selected_role in ROLE_MAP:
        session["role"] = selected_role
        flash(f"Active role switched to: {ROLE_MAP[selected_role]['label']}", "success")
    else:
        flash("Invalid role selected.", "error")
    return redirect(request.referrer or url_for("index"))


# ==========================================
# 2. CRUD Operations (Parameterized Raw SQL)
# ==========================================
@app.route("/crud")
def crud():
    role = get_current_role()
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT zone_id, zone_name, city FROM disaster_zones ORDER BY zone_id")
    zones = fetchall_dict(cur)

    cur.execute(
        """
        SELECT s.shelter_id, s.shelter_name, s.location_address, s.capacity,
               s.current_occupancy, s.status, dz.zone_name
        FROM shelters s
        JOIN disaster_zones dz ON s.zone_id = dz.zone_id
        ORDER BY s.shelter_id DESC
        LIMIT 25
        """
    )
    shelters = fetchall_dict(cur)

    cur.execute(
        """
        SELECT item_id, item_name, category, unit, central_stock_qty, critical_threshold
        FROM supply_items
        ORDER BY item_id
        """
    )
    items = fetchall_dict(cur)

    cur.execute(
        """
        SELECT ir.report_id, dz.zone_name, s.shelter_name, ir.severity,
               ir.description, ir.is_resolved, ir.reported_at
        FROM incident_reports ir
        JOIN disaster_zones dz ON ir.zone_id = dz.zone_id
        LEFT JOIN shelters s ON ir.shelter_id = s.shelter_id
        ORDER BY ir.report_id DESC
        LIMIT 25
        """
    )
    incidents = fetchall_dict(cur)

    cur.close()
    conn.close()
    return render_template(
        "crud.html",
        role=role,
        role_info=ROLE_MAP[role],
        roles=ROLE_MAP,
        zones=zones,
        shelters=shelters,
        items=items,
        incidents=incidents,
    )


@app.route("/shelters/create", methods=["POST"])
def create_shelter():
    role = get_current_role()
    if role != "CRISIS_COORDINATOR":
        flash("Access Denied: Only Crisis Coordinator can create shelters.", "error")
        return redirect(url_for("crud"))

    zone_id = int(request.form["zone_id"])
    shelter_name = request.form["shelter_name"].strip()
    location_address = request.form["location_address"].strip()
    capacity = int(request.form["capacity"])
    current_occupancy = int(request.form["current_occupancy"])

    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO shelters (zone_id, shelter_name, location_address, capacity, current_occupancy, status, coordinator_id)
            VALUES (%s, %s, %s, %s, %s, CASE WHEN %s = %s THEN 'FULL' ELSE 'ACTIVE' END, %s)
            """,
            (zone_id, shelter_name, location_address, capacity, current_occupancy, current_occupancy, capacity, ROLE_MAP[role]["user_id"]),
        )
        conn.commit()
        flash("Shelter created successfully.", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error creating shelter: {e}", "error")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("crud"))


@app.route("/shelters/update/<int:shelter_id>", methods=["POST"])
def update_shelter(shelter_id):
    role = get_current_role()
    if role not in ("CRISIS_COORDINATOR", "LOGISTICS_OFFICER"):
        flash("Access Denied: Field Team Leader cannot update shelter capacity.", "error")
        return redirect(url_for("crud"))

    new_occupancy = int(request.form["current_occupancy"])
    new_status = request.form["status"]

    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            UPDATE shelters
            SET current_occupancy = %s, status = %s
            WHERE shelter_id = %s
            """,
            (new_occupancy, new_status, shelter_id),
        )
        conn.commit()
        flash(f"Shelter #{shelter_id} updated.", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error updating shelter: {e}", "error")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("crud"))


@app.route("/shelters/delete/<int:shelter_id>", methods=["POST"])
def delete_shelter(shelter_id):
    role = get_current_role()
    if role != "CRISIS_COORDINATOR":
        flash("Access Denied: Only Crisis Coordinator can delete shelters.", "error")
        return redirect(url_for("crud"))

    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM shelters WHERE shelter_id = %s", (shelter_id,))
        conn.commit()
        flash(f"Shelter #{shelter_id} deleted.", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error deleting shelter: {e}", "error")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("crud"))


@app.route("/incidents/create", methods=["POST"])
def create_incident():
    role = get_current_role()
    if role not in ("CRISIS_COORDINATOR", "FIELD_TEAM_LEADER"):
        flash("Access Denied: Logistics Officer cannot file field incident reports.", "error")
        return redirect(url_for("crud"))

    zone_id = int(request.form["zone_id"])
    shelter_id = request.form.get("shelter_id") or None
    if shelter_id:
        shelter_id = int(shelter_id)
    severity = request.form["severity"]
    description = request.form["description"].strip()

    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO incident_reports (zone_id, shelter_id, reported_by, severity, description)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (zone_id, shelter_id, ROLE_MAP[role]["user_id"], severity, description),
        )
        conn.commit()
        flash("Incident report submitted.", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error creating incident report: {e}", "error")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("crud"))


@app.route("/incidents/resolve/<int:report_id>", methods=["POST"])
def resolve_incident(report_id):
    role = get_current_role()
    if role not in ("CRISIS_COORDINATOR", "FIELD_TEAM_LEADER"):
        flash("Access Denied: Only Coordinator or Field Team Leader can resolve incidents.", "error")
        return redirect(url_for("crud"))

    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE incident_reports SET is_resolved = TRUE WHERE report_id = %s", (report_id,))
        conn.commit()
        flash(f"Incident #{report_id} marked as resolved.", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error resolving incident: {e}", "error")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("crud"))


# ==========================================
# 3. Multi-Step ACID Transaction Demo
# ==========================================
@app.route("/transaction", methods=["GET", "POST"])
def transaction_demo():
    role = get_current_role()
    conn = get_db_connection()

    if request.method == "POST":
        if role not in ("CRISIS_COORDINATOR", "LOGISTICS_OFFICER"):
            conn.close()
            flash("Access Denied: Field Team Leader cannot authorize aid shipments.", "error")
            return redirect(url_for("transaction_demo"))

        shelter_id = int(request.form["shelter_id"])
        item_id = int(request.form["item_id"])
        quantity = int(request.form["quantity"])

        cur = conn.cursor()
        try:
            conn.autocommit = False

            # Step 1: Lock and verify central warehouse stock
            cur.execute(
                "SELECT item_name, central_stock_qty FROM supply_items WHERE item_id = %s FOR UPDATE",
                (item_id,),
            )
            row = cur.fetchone()
            if not row:
                raise ValueError("Selected supply item not found.")
            item_name, available_qty = row

            if quantity <= 0:
                raise ValueError("Shipment quantity must be greater than zero.")
            if available_qty < quantity:
                raise ValueError(
                    f"Insufficient central stock for '{item_name}': requested {quantity}, available {available_qty}."
                )

            # Step 2: Deduct quantity from central warehouse
            cur.execute(
                "UPDATE supply_items SET central_stock_qty = central_stock_qty - %s WHERE item_id = %s",
                (quantity, item_id),
            )

            # Step 3: Insert new shipment record as IN_TRANSIT
            cur.execute(
                """
                INSERT INTO aid_shipments (shelter_id, item_id, dispatched_by, quantity, shipment_status)
                VALUES (%s, %s, %s, %s, 'IN_TRANSIT')
                RETURNING shipment_id
                """,
                (shelter_id, item_id, ROLE_MAP[role]["user_id"], quantity),
            )
            shipment_id = cur.fetchone()[0]

            # Step 4: Increase target shelter inventory (M:N upsert)
            cur.execute(
                """
                INSERT INTO shelter_inventories (shelter_id, item_id, quantity, last_updated)
                VALUES (%s, %s, %s, NOW())
                ON CONFLICT (shelter_id, item_id)
                DO UPDATE SET quantity = shelter_inventories.quantity + EXCLUDED.quantity,
                              last_updated = NOW()
                """,
                (shelter_id, item_id, quantity),
            )

            # Step 5: Seal shipment status as DELIVERED
            cur.execute(
                """
                UPDATE aid_shipments
                SET shipment_status = 'DELIVERED', delivered_at = NOW()
                WHERE shipment_id = %s
                """,
                (shipment_id,),
            )

            conn.commit()
            flash(
                f"COMMIT SUCCESS: Shipment #{shipment_id} ({quantity} x {item_name}) delivered to Shelter #{shelter_id}.",
                "success",
            )
        except Exception as e:
            conn.rollback()
            flash(f"TRANSACTION ROLLED BACK: {e} All changes were reverted safely.", "error")
        finally:
            cur.close()
            conn.close()

        return redirect(url_for("transaction_demo"))

    cur = conn.cursor()
    cur.execute("SELECT shelter_id, shelter_name FROM shelters ORDER BY shelter_id")
    shelters = fetchall_dict(cur)

    cur.execute("SELECT item_id, item_name, central_stock_qty, unit FROM supply_items ORDER BY item_id")
    items = fetchall_dict(cur)

    cur.execute(
        """
        SELECT a.shipment_id, s.shelter_name, i.item_name, a.quantity,
               a.shipment_status, u.full_name AS dispatched_by, a.shipped_at
        FROM aid_shipments a
        JOIN shelters s ON a.shelter_id = s.shelter_id
        JOIN supply_items i ON a.item_id = i.item_id
        LEFT JOIN users u ON a.dispatched_by = u.user_id
        ORDER BY a.shipment_id DESC
        LIMIT 15
        """
    )
    recent_shipments = fetchall_dict(cur)

    cur.close()
    conn.close()
    return render_template(
        "transaction.html",
        role=role,
        role_info=ROLE_MAP[role],
        roles=ROLE_MAP,
        shelters=shelters,
        items=items,
        recent_shipments=recent_shipments,
    )


# ==========================================
# 4. Analytics Page (4 Non-Trivial SQL Queries)
# ==========================================
@app.route("/analytics")
def analytics():
    role = get_current_role()
    conn = get_db_connection()
    cur = conn.cursor()

    # Query 1: Window Function - Top 3 most crowded shelters per disaster zone
    cur.execute(
        """
        SELECT zone_name, shelter_name, current_occupancy, capacity, occupancy_rate, zone_rank
        FROM (
            SELECT
                dz.zone_name,
                s.shelter_name,
                s.current_occupancy,
                s.capacity,
                ROUND((s.current_occupancy * 100.0 / s.capacity), 2) AS occupancy_rate,
                RANK() OVER (
                    PARTITION BY s.zone_id
                    ORDER BY (s.current_occupancy * 100.0 / s.capacity) DESC
                ) AS zone_rank
            FROM shelters s
            JOIN disaster_zones dz ON s.zone_id = dz.zone_id
        ) ranked
        WHERE zone_rank <= 3
        ORDER BY zone_name, zone_rank
        """
    )
    q1_window = fetchall_dict(cur)

    # Query 2: CTE (WITH) - Multi-stage regional supply & occupancy summary
    cur.execute(
        """
        WITH zone_shelter_stats AS (
            SELECT
                zone_id,
                COUNT(*) AS shelter_count,
                SUM(current_occupancy) AS total_evacuees,
                SUM(capacity) AS total_capacity
            FROM shelters
            GROUP BY zone_id
        ),
        zone_inventory_stats AS (
            SELECT
                s.zone_id,
                COALESCE(SUM(si.quantity), 0) AS total_supply_units
            FROM shelters s
            LEFT JOIN shelter_inventories si ON s.shelter_id = si.shelter_id
            GROUP BY s.zone_id
        )
        SELECT
            dz.zone_name,
            dz.disaster_type,
            zss.shelter_count,
            zss.total_evacuees,
            zss.total_capacity,
            zis.total_supply_units,
            ROUND((zis.total_supply_units * 1.0 / NULLIF(zss.total_evacuees, 0)), 2) AS units_per_evacuee
        FROM disaster_zones dz
        JOIN zone_shelter_stats zss ON dz.zone_id = zss.zone_id
        JOIN zone_inventory_stats zis ON dz.zone_id = zis.zone_id
        ORDER BY units_per_evacuee ASC
        """
    )
    q2_cte = fetchall_dict(cur)

    # Query 3: Subquery - Disaster zones with NO active relief teams assigned
    cur.execute(
        """
        SELECT zone_id, zone_name, city, disaster_type, severity_level
        FROM disaster_zones dz
        WHERE NOT EXISTS (
            SELECT 1
            FROM team_deployments td
            WHERE td.zone_id = dz.zone_id
              AND td.status = 'ACTIVE'
        )
        ORDER BY severity_level DESC
        """
    )
    q3_subquery = fetchall_dict(cur)

    # Query 4: Filtered Aggregation (GROUP BY ... HAVING) - High-Incident Zones (> 40 Reports)
    cur.execute(
        """
        SELECT
            dz.zone_name,
            dz.city,
            COUNT(ir.report_id) AS total_incidents,
            SUM(CASE WHEN ir.severity = 'CRITICAL' THEN 1 ELSE 0 END) AS critical_count,
            SUM(CASE WHEN ir.is_resolved = FALSE THEN 1 ELSE 0 END) AS unresolved_count
        FROM disaster_zones dz
        JOIN incident_reports ir ON dz.zone_id = ir.zone_id
        GROUP BY dz.zone_id, dz.zone_name, dz.city
        HAVING COUNT(ir.report_id) > 40
        ORDER BY total_incidents DESC
        """
    )
    q4_having = fetchall_dict(cur)

    cur.close()
    conn.close()
    return render_template(
        "analytics.html",
        role=role,
        role_info=ROLE_MAP[role],
        roles=ROLE_MAP,
        q1_window=q1_window,
        q2_cte=q2_cte,
        q3_subquery=q3_subquery,
        q4_having=q4_having,
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)