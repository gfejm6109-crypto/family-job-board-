import os
import json
import base64
from flask import Flask, render_template_string, request, jsonify

app = Flask(__name__)
DATA_FILE = 'family_system.json'

# --- DATA INITIALIZATION ---
default_db = {
    "cash": {"Lily": 30.0, "Cody": 24.0, "Logan": 24.0},
    "meds": {"Logan": {"Last Taken": "Never", "Status": "Not Taken"}},
    "photos": [] # Stores chore completions
}

def load_db():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, 'r') as f: return json.load(f)
        except: return default_db
    return default_db

def save_db(data):
    with open(DATA_FILE, 'w') as f: json.dump(data, f)

# --- THE MAIN WEB PAGE (Kids + Admin Combined) ---
html_code = r"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Family Control Center</title>
    <style>
        body { font-family: 'Segoe UI', sans-serif; background: #0b0e14; color: #e0e0e0; margin: 0; padding: 15px; }
        .tab-btn { padding: 10px 20px; border: none; background: #232a35; color: white; border-radius: 5px; cursor: pointer; }
        .tab-btn.active { background: #007bff; }
        .section { display: none; padding-top: 20px; }
        .section.active { display: block; }
        .card { background: #1a222c; border-radius: 12px; padding: 20px; margin-bottom: 15px; border: 1px solid #333; }
        .money { color: #4caf50; font-size: 1.5em; font-weight: bold; }
        .btn { display: inline-block; background: #007bff; color: white; padding: 12px; border-radius: 8px; text-decoration: none; border: none; cursor: pointer; width: 100%; text-align: center; margin-top: 10px; box-sizing: border-box;}
        .med-btn { background: #dc3545; }
        .admin-input { width: 100%; padding: 10px; margin: 5px 0; background: #0b0e14; border: 1px solid #444; color: white; }
    </style>
</head>
<body>
    <div style="text-align:center; margin-bottom: 20px;">
        <button class="tab-btn active" onclick="showTab('kids')">Kids Board</button>
        <button class="tab-btn" onclick="showTab('admin')">Admin</button>
    </div>

    <div id="kids" class="section active">
        <h1>Active Jobs</h1>
        <div id="jobs-list"></div>
        
        <h1 style="margin-top: 40px;">Medication</h1>
        <div id="meds-list"></div>
    </div>

    <div id="admin" class="section">
        <h1>Manager Dashboard</h1>
        <div id="admin-controls"></div>
        <hr>
        <h3>Proof of Jobs</h3>
        <div id="photo-feed"></div>
    </div>

    <script>
        function showTab(tabId) {
            document.querySelectorAll('.section, .tab-btn').forEach(el => el.classList.remove('active'));
            document.getElementById(tabId).classList.add('active');
            event.target.classList.add('active');
        }

        async function refreshData() {
            const res = await fetch('/get_data', { headers: { 'x-pinggy-no-screen': 'true' } });
            const db = await res.json();
            
            // Render Kids Jobs
            const kids = [{n: "Cody", j: "Living Room"}, {n: "Logan", j: "Rubbish"}, {n: "Lily", j: "Dishes"}];
            let jobH = "";
            kids.forEach(k => {
                jobH += `<div class="card"><h2>${k.n} <span class="money">£${db.cash[k.n].toFixed(2)}</span></h2>
                         <p>Task: ${k.j}</p>
                         <input type="file" id="file-${k.n}" style="display:none" onchange="uploadPhoto('${k.n}')">
                         <button class="btn" onclick="document.getElementById('file-${k.n}').click()">📸 Complete Job</button></div>`;
            });
            document.getElementById('jobs-list').innerHTML = jobH;

            // Render Medication
            let medH = "";
            for (let kid in db.meds) {
                medH += `<div class="card" style="border-left: 5px solid #dc3545;">
                         <h3>${kid}'s Meds</h3>
                         <p>Status: ${db.meds[kid].Status}</p>
                         <p>Last: ${db.meds[kid].LastTaken}</p>
                         <button class="btn med-btn" onclick="updateMeds('${kid}')">💊 I have taken my meds</button></div>`;
            }
            document.getElementById('meds-list').innerHTML = medH;

            // Render Admin Controls
            let adminH = "";
            for (let kid in db.cash) {
                adminH += `<div class="card"><h3>Update ${kid}</h3>
                           £<input type="number" step="0.5" id="amt-${kid}" class="admin-input" value="${db.cash[kid]}">
                           <button class="btn" onclick="updateCash('${kid}')">Update Balance</button></div>`;
            }
            document.getElementById('admin-controls').innerHTML = adminH;
        }

        async function updateCash(kid) {
            const val = document.getElementById(`amt-${kid}`).value;
            await fetch('/admin/update_cash', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({kid: kid, amount: parseFloat(val)})
            });
            refreshData();
        }

        async function updateMeds(kid) {
            await fetch('/update_meds', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({kid: kid})
            });
            refreshData();
        }

        async function uploadPhoto(kid) {
            const file = document.getElementById(`file-${kid}`).files[0];
            const reader = new FileReader();
            reader.onload = async function() {
                await fetch('/upload', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({kid: kid, img: reader.result})
                });
                alert("Job submitted for approval!");
            };
            reader.readAsDataURL(file);
        }

        setInterval(refreshData, 10000);
        refreshData();
    </script>
</body>
</html>
"""

# --- SERVER ROUTES ---
@app.route('/')
def index(): return render_template_string(html_code)

@app.route('/get_data')
def get_data(): return jsonify(load_db())

@app.route('/admin/update_cash', methods=['POST'])
def update_cash():
    data = request.json
    db = load_db()
    db['cash'][data['kid']] = data['amount']
    save_db(db)
    return jsonify({"status": "ok"})

@app.route('/update_meds', methods=['POST'])
def update_meds():
    from datetime import datetime
    data = request.json
    db = load_db()
    db['meds'][data['kid']] = {
        "LastTaken": datetime.now().strftime("%I:%M %p"),
        "Status": "Taken"
    }
    save_db(db)
    return jsonify({"status": "ok"})

@app.route('/upload', methods=['POST'])
def upload():
    data = request.json
    db = load_db()
    db['photos'].append({"kid": data['kid'], "img": data['img']})
    save_db(db)
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, threaded=True)