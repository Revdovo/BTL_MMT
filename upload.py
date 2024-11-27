import os
import hashlib
import json
import requests

# Ensure the required directories exist
CACHE_DIR = "cache"
TORRENT_DIR = "torrent"
os.makedirs(CACHE_DIR, exist_ok=True)
os.makedirs(TORRENT_DIR, exist_ok=True)

def calculate_hash(info):
    """
    Calculate the SHA-1 hash of the 'info' dictionary to create the info_hash.
    """
    info_bencoded = json.dumps(info, sort_keys=True).encode("utf-8")
    return hashlib.sha1(info_bencoded).hexdigest()

def split_file(file_path):
    """
    Split the given file into chunks of 1024 KB (1 MB).
    """
    chunk_size = 1024 * 1024  # 1 MB
    file_name = os.path.basename(file_path)
    chunks = []
    with open(file_path, "rb") as f:
        chunk_index = 0
        while chunk := f.read(chunk_size):
            chunk_file = f"{CACHE_DIR}/{file_name}.part{chunk_index}"
            with open(chunk_file, "wb") as chunk_out:
                chunk_out.write(chunk)
            chunks.append(chunk_file)
            chunk_index += 1
    return len(chunks)

def create_torrent(file_path, tracker_url, client_ip, client_port):
    """
    Create a torrent file for the given file and register it with the tracker.
    """
    try:
        if not os.path.isfile(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        file_name = os.path.basename(file_path)
        file_length = os.path.getsize(file_path)

        # Split the file into chunks
        num_chunks = split_file(file_path)

        # Prepare the 'info' dictionary
        info = {
            "name": file_name,
            "length": file_length,
            "num_chunks": num_chunks
        }

        # Calculate the hash
        info_hash = calculate_hash(info)

        # Create the torrent dictionary
        torrent = {
            "info": info,
            "announce": f"{tracker_url}/announce",
            "info_hash": info_hash
        }

        # Save the torrent file
        torrent_path = f"{TORRENT_DIR}/{file_name}.torrent"
        with open(torrent_path, "w", encoding="utf-8") as torrent_file:
            json.dump(torrent, torrent_file, indent=4)
        print(f"Torrent created: {torrent_path}")

        # Register with the tracker
        register_with_tracker(tracker_url, info_hash, client_ip, client_port)
    except FileNotFoundError as e:
        print(f"Error: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")
    
def register_with_tracker(tracker_url, info_hash, client_ip, client_port):
    """
    Register the torrent with the tracker.
    """
    payload = {
        "ip": client_ip,
        "port": client_port,
        "file_hashes": [info_hash]  # Tracker expects a list of hashes
    }

    try:
        response = requests.post(f"{tracker_url}/register", json=payload)
        if response.status_code == 200:
            print("Successfully registered with the tracker.")
        else:
            print(f"Tracker registration failed: {response.text}")
    except requests.RequestException as e:
        print(f"Error communicating with tracker: {e}")
