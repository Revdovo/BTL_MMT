from flask import Flask, request, jsonify
import socket
import sqlite3

app = Flask(__name__)

# Initialize the database
def init_db():
    conn = sqlite3.connect("tracker.db")
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS peers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip TEXT NOT NULL,
            port INTEGER NOT NULL,
            file_hashes TEXT
        )
    ''')
    conn.commit()
    conn.close()

# Helper function to get tracker's IP
def get_tracker_ip():
    hostname = socket.gethostname()
    return socket.gethostbyname(hostname)

# Endpoint to register a peer
@app.route('/register', methods=['POST'])
def register_peer():
    try:
        if not request.is_json:
            return jsonify({"error": "Request body must be JSON"}), 400
        
        data = request.get_json()  # Safely get JSON payload
        ip = data.get('ip')
        port = data.get('port')
        new_hashes = data.get('file_hashes', [])

        if not ip or not port or not isinstance(new_hashes, list):
            return jsonify({"error": "Invalid input data"}), 400

        conn = sqlite3.connect("tracker.db")
        cursor = conn.cursor()

        # Check if the peer already exists
        cursor.execute("SELECT file_hashes FROM peers WHERE ip = ? AND port = ?", (ip, port))
        row = cursor.fetchone()

        if row:
            # Peer exists, update their file_hashes
            existing_hashes = row[0].split(",") if row[0] else []
            updated_hashes = list(set(existing_hashes + new_hashes))  # Merge and remove duplicates
            updated_hashes_str = ",".join(updated_hashes)
            cursor.execute("UPDATE peers SET file_hashes = ? WHERE ip = ? AND port = ?", 
                           (updated_hashes_str, ip, port))
            conn.commit()
            message = "Peer updated successfully"
        else:
            # Peer does not exist, create a new entry
            new_hashes_str = ",".join(new_hashes)
            cursor.execute("INSERT INTO peers (ip, port, file_hashes) VALUES (?, ?, ?)", 
                           (ip, port, new_hashes_str))
            conn.commit()
            message = "Peer registered successfully"

        conn.close()
        return jsonify({"message": message})
    except Exception as e:
        print(f"Error in register_peer: {e}")
        return jsonify({"error": f"Server error: {e}"}), 500

# Endpoint to get peers for a file
@app.route('/get_peers', methods=['GET'])
def get_peers():
    file_hash = request.args.get('info_hash')  # Ensure parameter name matches

    if not file_hash:
        return jsonify({"error": "Missing 'info_hash' parameter"}), 400

    conn = sqlite3.connect("tracker.db")
    cursor = conn.cursor()
    cursor.execute("SELECT ip, port FROM peers WHERE file_hashes LIKE ?", (f"%{file_hash}%",))
    peers = cursor.fetchall()
    conn.close()

    if not peers:
        print(f"No peers found for file_hash: {file_hash}")
        return jsonify({"peers": []})

    return jsonify({"peers": [{"ip": peer[0], "port": peer[1]} for peer in peers]})


# Start the server
if __name__ == '__main__':
    init_db()
    tracker_ip = get_tracker_ip()
    print(f"Tracker running on IP: {tracker_ip}")
    app.run(host='0.0.0.0', port=5000)  # Listen on all interfaces