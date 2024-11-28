import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
import datetime
import time
import os
import threading
import socket
from http.server import HTTPServer, BaseHTTPRequestHandler
import upload
import download

# Globals
tracker_ip = "192.168.1.6"  # Default tracker IP
tracker_port = "5000"  # Default tracker port
client_ip = None  # Auto-detected client IP
client_port = 8080  # Default client port
log_file = None
peer_status = "inactive"  # Default status
peer_server = None  # Reference to the HTTP server
active_downloads = {}
active_area = None

# Auto-detect client IP address
def detect_client_ip():
    global client_ip
    try:
        # Open a socket to detect the external-facing IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # Google DNS (non-blocking)
        client_ip = s.getsockname()[0]
        s.close()
    except Exception as e:
        client_ip = "127.0.0.1"  # Fallback to localhost
        write_log(f"Error detecting client IP: {e}")

# Create log directory if it doesn't exist
def ensure_log_directory():
    os.makedirs("log", exist_ok=True)

# Initialize logging
def start_logging():
    global log_file
    ensure_log_directory()
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log_file = f"log/{timestamp}.txt"

# Write logs to both GUI and file
def write_log(message):
    global log_file
    log_area.insert(tk.END, f"{message}\n")
    log_area.yview(tk.END)  # Auto-scroll
    if log_file:
        with open(log_file, "a") as f:
            f.write(message + "\n")

# Update tracker IP and port in the upload and download modules
def set_tracker_details():
    global tracker_ip, tracker_port
    tracker_ip = tracker_ip_entry.get().strip()
    tracker_port = tracker_port_entry.get().strip()

    if not tracker_ip or not tracker_port:
        messagebox.showerror("Error", "Tracker IP and Port cannot be empty.")
        return

    tracker_url = f"http://{tracker_ip}:{tracker_port}"
    upload.TRACKER_URL = tracker_url
    download.TRACKER_URL = tracker_url
    write_log(f"Tracker URL updated to: {tracker_url}")

# Upload file
def upload_file():
    file_path = filedialog.askopenfilename(title="Select File to Upload")
    if not file_path:
        return
    try:
        write_log(f"Uploading file: {file_path}")
        upload.create_torrent(file_path, f"http://{tracker_ip}:{tracker_port}", client_ip, client_port)
        write_log("Upload successful.")
    except Exception as e:
        write_log(f"Error during upload: {e}")

# Download file
def download_file():
    torrent_path = filedialog.askopenfilename(
        title="Select Torrent File", filetypes=[("Torrent Files", "*.torrent")]
    )
    if not torrent_path:
        return

    try:
        write_log(f"Starting download for torrent: {torrent_path}")
        thread = threading.Thread(
            target=start_download,
            args=(torrent_path, client_ip, client_port, f"http://{tracker_ip}:{tracker_port}"),
            daemon=True
        )
        thread.start()
    except Exception as e:
        write_log(f"Error starting download: {e}")

def start_download(torrent_path, client_ip, client_port, tracker_url):
    try:
        file_name = os.path.basename(torrent_path)
        active_downloads[file_name] = "In Progress"
        download.download_file(torrent_path, client_ip, client_port, tracker_url)
        active_downloads[file_name] = "Completed"
        write_log(f"Download completed: {torrent_path}")
    except Exception as e:
        active_downloads[file_name] = "Failed"
        write_log(f"Error during download: {e}")

# Peer server to handle chunk requests
class PeerRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            if peer_status == "inactive":
                self.send_response(403)
                self.end_headers()
                self.wfile.write(b"Peer is inactive")
                return

            path = self.path
            if path.startswith("/download"):
                query = self.parse_query(path)
                file_name = query.get("file_name")
                chunk_index = query.get("chunk_index")

                if file_name and chunk_index:
                    chunk_path = f"cache/{file_name}.part{chunk_index}"
                    if os.path.exists(chunk_path):
                        self.send_response(200)
                        self.send_header("Content-Type", "application/octet-stream")
                        self.end_headers()
                        with open(chunk_path, "rb") as chunk_file:
                            self.wfile.write(chunk_file.read())
                        return
            self.send_response(404)
            self.end_headers()
        except Exception as e:
            write_log(f"Error handling peer request: {e}")
            self.send_response(500)
            self.end_headers()

    def parse_query(self, path):
        query = {}
        if "?" in path:
            query_string = path.split("?", 1)[1]
            for pair in query_string.split("&"):
                if "=" in pair:
                    key, value = pair.split("=", 1)
                    query[key] = value
        return query

def start_peer_server():
    global peer_server
    server_address = ("", client_port)  # Listening on the detected client port
    peer_server = HTTPServer(server_address, PeerRequestHandler)
    write_log("Peer server started (active).")
    peer_server.serve_forever()

def stop_peer_server():
    global peer_server
    if peer_server:
        peer_server.shutdown()
        peer_server.server_close()
        write_log("Peer server stopped (inactive).")
        peer_server = None

# Toggle peer status
def toggle_status():
    global peer_status
    if peer_status == "inactive":
        peer_status = "active"
        threading.Thread(target=start_peer_server, daemon=True).start()
        status_button.config(text="Set Inactive")
        write_log("Status changed to active.")
    else:
        peer_status = "inactive"
        stop_peer_server()
        status_button.config(text="Set Active")
        write_log("Status changed to inactive.")

def update_active_downloads():
    while True:
        active_area.delete(1.0, tk.END)
        for file_name, status in active_downloads.items():
            active_area.insert(tk.END, f"{file_name}: {status}\n")
        time.sleep(1)

# Create GUI
def create_interface():
    global tracker_ip_entry, tracker_port_entry, log_area, status_button
    global active_area

    # Main window
    window = tk.Tk()
    window.title("Torrent Client")
    window.geometry("650x500")

    # Tracker IP and Port Section
    tk.Label(window, text="Tracker IP:").grid(row=0, column=0, padx=10, pady=10, sticky="w")
    tracker_ip_entry = tk.Entry(window, width=25)
    tracker_ip_entry.grid(row=0, column=1, padx=5, pady=10)
    tracker_ip_entry.insert(0, tracker_ip)

    tk.Label(window, text="Tracker Port:").grid(row=0, column=2, padx=10, pady=10, sticky="w")
    tracker_port_entry = tk.Entry(window, width=10)
    tracker_port_entry.grid(row=0, column=3, padx=5, pady=10)
    tracker_port_entry.insert(0, tracker_port)

    tk.Button(window, text="Set Tracker Details", command=set_tracker_details).grid(row=0, column=4, padx=10, pady=10)

    # Upload and Download Buttons
    tk.Button(window, text="Upload File", command=upload_file, width=15).grid(row=1, column=0, padx=10, pady=10)
    tk.Button(window, text="Download File", command=download_file, width=15).grid(row=1, column=1, padx=10, pady=10)

    # Status Toggle Button
    status_button = tk.Button(window, text="Set Active", command=toggle_status, width=15)
    status_button.grid(row=1, column=2, padx=10, pady=10)

    # Log Area
    tk.Label(window, text="Logs:").grid(row=2, column=0, padx=10, pady=10, sticky="nw")
    log_area = scrolledtext.ScrolledText(window, width=80, height=20, wrap=tk.WORD, state="normal")
    log_area.grid(row=2, column=0, columnspan=5, padx=10, pady=10)

    # Active Downloads Section
    tk.Label(window, text="Active Downloads:").grid(row=3, column=0, padx=10, pady=10, sticky="nw")
    active_area = scrolledtext.ScrolledText(window, width=80, height=8, wrap=tk.WORD, state="normal")
    active_area.grid(row=3, column=0, columnspan=5, padx=10, pady=10)

    # Start the main loop
    start_logging()
    threading.Thread(target=update_active_downloads, daemon=True).start()
    window.mainloop()

# Run the interface
if __name__ == "__main__":
    detect_client_ip()  # Detect client IP at startup
    create_interface()
