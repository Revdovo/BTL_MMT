import os
from flask import Flask, request, jsonify, send_file

# Flask Tracker Setup
app = Flask(__name__)

# Tracker Storage
file_chunks = {}  # {filename: {chunk_id: [peer_address]}}
peer_registry = {}  # {peer_address: {'files': [filename]}}
CACHE_DIR = "cache"

# Constants
HOST = '0.0.0.0'
PORT = 8080


@app.route('/announce', methods=['POST'])
def announce():
    """Register or update a peer's participation."""
    data = request.json
    peer_ip = data.get('peer_ip')
    peer_port = data.get('peer_port')
    filename = data.get('filename')
    chunk_ids = data.get('chunk_ids', [])

    if not (peer_ip and peer_port and filename):
        return jsonify({'error': 'Invalid data'}), 400

    peer_address = f"{peer_ip}:{peer_port}"
    if filename not in file_chunks:
        file_chunks[filename] = {}

    # Update file chunk data
    for chunk_id in chunk_ids:
        file_chunks[filename].setdefault(chunk_id, set()).add(peer_address)

    # Register peer's file participation
    if peer_address not in peer_registry:
        peer_registry[peer_address] = {'files': set()}
    peer_registry[peer_address]['files'].add(filename)

    return jsonify({'message': 'Announce successful', 'filename': filename}), 200

@app.route('/get_chunk', methods=['GET'])
def get_chunk():
    """Provide peer information for a specific chunk."""
    filename = request.args.get('filename')
    chunk_id = request.args.get('chunk_id')

    if not (filename and chunk_id):
        return jsonify({'error': 'Invalid request'}), 400

    chunk_peers = file_chunks.get(filename, {}).get(chunk_id, [])
    if not chunk_peers:
        return jsonify({'error': 'Chunk not available'}), 404

    return jsonify({'peers': list(chunk_peers)})

@app.route('/list_files', methods=['GET'])
def list_files():
    """List all files registered with the tracker."""
    files = list(file_chunks.keys())
    return jsonify({'files': files}), 200


@app.route('/scrape', methods=['GET'])
def scrape():
    """Provide detailed stats about registered files."""
    response = {
        filename: {
            'total_chunks': len(chunks),
            'peers': sum(len(peers) for peers in chunks.values())
        }
        for filename, chunks in file_chunks.items()
    }
    return jsonify(response), 200


def start_tracker():
    """Start the tracker."""
    if not os.path.exists(CACHE_DIR):
        os.makedirs(CACHE_DIR)
    print(f"[TRACKER] Starting tracker on {HOST}:{PORT}")
    app.run(host=HOST, port=PORT, debug=True)


if __name__ == "__main__":
    start_tracker()
