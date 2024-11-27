import os
import json
import hashlib
import requests
import threading
from queue import Queue
import time

# Ensure the /cache folder exists
def ensure_cache_directory():
    os.makedirs("cache", exist_ok=True)

def ensure_download_directory():
    os.makedirs("downloads", exist_ok=True)

# Calculate the SHA-1 hash for validation
def calculate_hash(info):
    """
    Calculate the SHA-1 hash of the 'info' dictionary to create the info_hash.
    """
    info_bencoded = json.dumps(info, sort_keys=True).encode("utf-8")
    return hashlib.sha1(info_bencoded).hexdigest()

# Download a single chunk from a peer
def download_chunk(peer_ip, peer_port, file_name, chunk_index, retries=2):
    url = f"http://{peer_ip}:{peer_port}/download"
    params = {"file_name": file_name, "chunk_index": chunk_index}
    for attempt in range(retries + 1):
        try:
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                chunk_data = response.content
                chunk_path = f"cache/{file_name}.part{chunk_index}"
                with open(chunk_path, "wb") as f:
                    f.write(chunk_data)
                return True
        except Exception as e:
            print(f"Attempt {attempt + 1} failed for chunk {chunk_index} from {peer_ip}:{peer_port} - {e}")
    return False

# Worker function for downloading chunks
def worker(queue, peers, file_name, results):
    while not queue.empty():
        chunk_index = queue.get()
        for peer in peers:
            peer_ip, peer_port = peer["ip"], peer["port"]
            if download_chunk(peer_ip, peer_port, file_name, chunk_index):
                results[chunk_index] = True
                break
        else:
            results[chunk_index] = False
        queue.task_done()

# Reassemble chunks into a complete file
def reassemble_file(file_name, num_chunks, output_path):
    try:
        with open(output_path, "wb") as output_file:
            for i in range(num_chunks):
                chunk_path = f"cache/{file_name}.part{i}"
                if not os.path.exists(chunk_path):
                    print(f"Missing chunk: {chunk_path}")
                    return False
                with open(chunk_path, "rb") as chunk_file:
                    output_file.write(chunk_file.read())
        return True
    except Exception as e:
        print(f"Error during reassembly: {e}")
        return False

# Notify tracker that this user now has the file
def notify_tracker(info_hash, client_ip, client_port, tracker_url):
    peer_data = {
        "ip": client_ip,
        "port": client_port,
        "file_hashes": [info_hash],
    }
    try:
        response = requests.post(f"{tracker_url}/register", json=peer_data)
        if response.status_code == 200:
            print("Tracker updated: This user is now a peer for the file.")
        else:
            print(f"Failed to update tracker: {response.json()}")
    except Exception as e:
        print(f"Error notifying tracker: {e}")

# Main download function
def download_file(torrent_path, client_ip, client_port, tracker_url):
    ensure_cache_directory()
    ensure_download_directory()

    # Load torrent file
    with open(torrent_path, "r") as f:
        torrent = json.load(f)

    info = torrent["info"]
    file_name = info["name"]
    file_length = info["length"]
    num_chunks = info["num_chunks"]
    info_hash = torrent["info_hash"]
    announce_url = f"{tracker_url}/get_peers"

    # Request peers from tracker
    try:
        response = requests.get(announce_url, params={"info_hash": info_hash})
        if response.status_code == 200:
            peers = response.json()["peers"]
        else:
            print("Error: Tracker returned an error:", response.json())
            return
    except Exception as e:
        print(f"Error contacting tracker: {e}")
        return

    if not peers:
        print("No peers found for the file.")
        return

    print(f"Peers found: {len(peers)}")

    # Prepare for multithreaded download
    queue = Queue()
    for i in range(num_chunks):
        queue.put(i)

    results = {}
    threads = []
    max_threads = 4

    # Create and start worker threads
    for _ in range(min(max_threads, len(peers))):
        thread = threading.Thread(target=worker, args=(queue, peers, file_name, results))
        thread.start()
        threads.append(thread)

    # Wait for all threads to complete
    for thread in threads:
        thread.join()

    # Check if all chunks were downloaded successfully
    if all(results.get(i, False) for i in range(num_chunks)):
        output_path = f"downloads/{file_name}"
        if reassemble_file(file_name, num_chunks, output_path):
            

            # Validate hash
            with open(output_path, "wb") as output_file:
                for i in range(num_chunks):
                    chunk_path = f"cache/{file_name}.part{i}"
                    with open(chunk_path, "rb") as chunk_file:
                        output_file.write(chunk_file.read())

            # Recreate the 'info' dictionary
            info = {
                "name": file_name,
                "length": file_length,
                "num_chunks": num_chunks,
            }

            # Calculate the hash of the info dictionary
            calculated_hash = calculate_hash(info)
            if calculated_hash == info_hash:
                print("Download successful and hash validated.")
                print(f"File reassembled and saved to: {output_path}")
                # Notify tracker
                notify_tracker(info_hash, client_ip, client_port, tracker_url)
            else:
                print("Hash mismatch: Downloaded file is corrupted.")
        else:
            print("Error during file reassembly.")
    else:
        print("Download failed: Some chunks could not be retrieved.")

# Main script
if __name__ == "__main__":
    torrent_file = input("Enter the path to the torrent file: ")
    tracker_url = input("Enter the tracker URL: ")
    client_ip = input("Enter the client IP: ")
    client_port = int(input("Enter the client Port: "))

    if os.path.isfile(torrent_file):
        download_file(torrent_file, client_ip, client_port, tracker_url)
    else:
        if not torrent_file or not os.path.isfile(torrent_file):
            print("Error: Invalid torrent file path.")
        elif not tracker_url:
            print("Error: Tracker URL is required.")
        elif not client_ip:
            print("Error: Client IP is required.")
        elif not client_port or not str(client_port).isdigit():
            print("Error: Client Port must be a valid number.")
        else:
            download_file(torrent_file, client_ip, client_port, tracker_url)

