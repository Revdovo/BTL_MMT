from tkinter import *
from tkinter import filedialog 
from tkinter import messagebox 
from tkinter import scrolledtext 
from tkinter import ttk
import os
import threading
import _thread
import socket
from functools import partial
import time

FILESIZE = 40960000
WINDOWSIZESTRING = "450x530+500+200"
root = Tk()
root.title("FILE TRANSFER TRACKER")
root.geometry(WINDOWSIZESTRING)
root.configure(bg= "#FFFFF0")
root.resizable(False, False)

# Load app icon with cross-platform compatibility
try:
    image_icon = PhotoImage(file=os.path.join("Image", "app_icon.png"))
    root.iconphoto(False, image_icon)
except:
    pass

Frame(root, width=400, height=2, bg="#f3f5f6").place(x=20, y=200)
box_width = int(root.winfo_width())
box = scrolledtext.ScrolledText(root, width=box_width, height=26)
box.place(x=0, y=170)

IP = socket.gethostbyname(socket.gethostname())
PORT = 4456
ADDR = (IP, PORT)
SIZE = 40960000
FORMAT = "utf-8"
SERVER_DATA_PATH = "server_data"

server = None
connlist = []
addrlist = []
lock = threading.Lock()
uploaded_files_global = set()

def handle_client(conn, addr):
    with lock:
        connlist.append((conn, []))
        addrlist.append(addr)
    
    box.insert(INSERT, f"[NEW CONNECTION] {addr} connected.\n")
    conn.send("OK@Welcome to the File Server!".encode(FORMAT))

    try:
        while True:
            data = conn.recv(SIZE).decode(FORMAT)
            if not data:
                break
            data = data.split("@")
            cmd = data[0]

            if cmd == "MESSAGE":
                message = f"[MESSAGE] {addr} says: {data[1]}"
                box.insert(INSERT, message + "\n")

            elif cmd == "UPLOAD":
                filename = data[1]
                if filename:
                    for c in connlist:
                        if c[0] == conn:
                            c[1].append(filename)

            elif cmd == "DOWNLOAD":
                filename = data[1]
                peer = conn.getpeername()[0]
                port = conn.getpeername()[1]
                for c in connlist:
                    if c[0] != conn:
                        send_msg = f"DOWNLOAD@{filename};{peer};{port}"
                        c[0].send(send_msg.encode(FORMAT))

            elif cmd == "LOGOUT":
                break

    except Exception:
        pass
    finally:
        with lock:
            connlist[:] = [c for c in connlist if c[0] != conn]
            addrlist.remove(addr)
        conn.close()
        box.insert(INSERT, f"[DISCONNECTED] {addr} disconnected.\n")

def ListUploadedFiles():
    """Display the list of all uploaded files available on the tracker."""
    window = Toplevel(root)
    window.title("Uploaded Files")
    window.geometry("450x400+500+200")
    window.configure(bg="#FFFFF0")
    window.resizable(False, False)

    Label(window, text="Uploaded Files", font=('Segoe UI', 20, 'bold'), fg="#800020", bg="#FFFFF0").pack(pady=10)

    file_list = Listbox(window, width=68, height=18)
    file_list.pack(pady=10)

    with lock:
        uploaded_files = []
        for conn, files in connlist:
            uploaded_files.extend(files)
        for file in set(uploaded_files):  # Remove duplicates
            file_list.insert(END, file)

    Button(window, text="Close", font=('Segoe UI', 14), fg="#800020", bg="#FFFFF0", 
           command=window.destroy).pack(pady=10)

def refresh_client_list():
    """Refresh the client list displayed in the box."""
    box.delete('1.0', END)
    box.insert(INSERT, "[CLIENT LIST]\n")
    with lock:
        for addr in addrlist:
            box.insert(END, f"Client: {addr}\n")

def Ping(ip_var):
    input = ip_var.get()
    if input == "":
        messagebox.showinfo("Warning", "Fields cannot be empty")
    else:
        try:
            ip, port = input.split(':')
            result = False
            with lock:
                for addr in addrlist:
                    if ip == addr[0] and port == str(addr[1]):
                        result = True
                        messagebox.showinfo("ACTIVED", "This client is currently connected")
                        return
            if not result:
                messagebox.showinfo("DEACTIVATED", "This client is currently NOT connected")
        except ValueError:
            messagebox.showerror("ERROR", "Syntax error")

def ClientList():
    window = Toplevel(root)
    window.title("CLIENT STATUS")
    window.geometry("450x480+500+200")
    window.configure(bg="#FFFFF0")
    window.resizable(False, False)
    
    Frame(window, width=400, height=2, bg="#f3f5f6").place(x=20, y=200)
    
    tree = ttk.Treeview(window, columns=("IP", "Port", "Status"), show="headings", height=15)
    tree.place(x=0, y=170)
    
    tree.heading("IP", text="IP Address")
    tree.heading("Port", text="Port")
    tree.heading("Status", text="Status")
    
    tree.column("IP", width=250)
    tree.column("Port", width=100)
    tree.column("Status", width=100)
    
    def update_client_list():
        with lock:
            for item in tree.get_children():
                tree.delete(item)
            for addr in addrlist:
                status = "Active"
                tree.insert("", "end", values=(addr[0], addr[1], status))
    
    update_client_list()
    
    button_width = int(window.winfo_width() * 0.8)

    refresh_button = Button(window, text="Refresh", font=('Segoe UI', 14), fg="#800020", bg="#FFFFF0",
                            width=10, height=1, command=update_client_list)
    refresh_button.place(x=(window.winfo_width() - button_width) // 2, y=10, width=button_width)
    
    dis_ip_var = StringVar()

    def Discover(ip_var):
        input = ip_var.get()
        if input == "":
            messagebox.showinfo("Warning", "Fields cannot be empty")
        else:
            try:
                ip, port = input.split(':')
                with lock:
                    for c in connlist:
                        pe = c[0].getpeername()[0]
                        po = c[0].getpeername()[1]
                        if ip == pe and port == str(po):
                            wd = Toplevel(window)
                            wd.title("DISCOVER")
                            wd.geometry("450x410+500+200")
                            wd.configure(bg="#FFFFF0")
                            wd.resizable(False, False)
                            Label(wd, text="Shared files", font=('Segoe UI', 20, 'bold'), fg="#800020", bg="#FFFFF0").place(x=155, y=30)
                            show_fileList = Listbox(wd, width=68, height=18)
                            show_fileList.place(x=20, y=100)
                            for f in c[1]:
                                show_fileList.insert(END, f)
                            return
                messagebox.showinfo("Warning", "Address is not valid")
            except ValueError:
                messagebox.showerror("ERROR", "Syntax error")

    discover_ip = Entry(window, textvariable=dis_ip_var, width=15, bd=4, font=('Arial', 14)).place(x=240, y=102)
    discover = Button(window, text="Detail", font=('Segoe UI', 17), fg="#800020", bg="#FFFFF0",
                      width=10, height=1, command=lambda: Discover(dis_ip_var))
    discover.place(x=50, y=90)
    
    
    
    window.mainloop()


def Server():
    global server
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(ADDR)
    server.listen()
    box.insert(INSERT, f"[STARTING] Server has run\n[LISTENING] Server is on {IP}:{PORT}.\n")

    while True:
        conn, addr = server.accept()
        thread = threading.Thread(target=handle_client, args=(conn, addr))
        thread.start()
        box.insert(INSERT, f"[ACTIVE CONNECTIONS] {threading.active_count() - 2}\n")

def ServerThread():
    _thread.start_new_thread(Server, ())
    start_button.place_forget()
    stop_button.place(x=147, y=20)

def StopServer():
    global server
    with lock:
        if server:
            box.insert(INSERT, "[STOPPING] Server is shutting down...\n")
            for conn, _ in connlist:
                try:
                    conn.send("LOGOUT@Server shutting down.".encode(FORMAT))
                    conn.close()
                except Exception:
                    pass
            server.close()
            server = None
            connlist.clear()
            addrlist.clear()
            box.insert(INSERT, "[STOPPED] Server has stopped.\n")
    stop_button.place_forget()
    start_button.place(x=140, y=20)

def startClientList():
    _thread.start_new_thread(ClientList, ())

start_button = Button(root, text="START SERVER", font=('Segoe UI', 17),
                      bg="#FFFFF0", fg="#800020", command=ServerThread)
start_button.place(x=140, y=20)

stop_button = Button(root, text="STOP SERVER", font=('Segoe UI', 17),
                     bg="#FFFFF0", fg="#cc0000", command=StopServer)

clist_button = Button(root, text="CLIENT LIST", font=('Segoe UI', 17),
                      bg="#FFFFF0", fg="#800020", command=startClientList)
clist_button.place(x=40, y=90)

filelist_button = Button(root, text="UPLOADED FILES", font=('Segoe UI', 17),
                         bg="#FFFFF0", fg="#800020", command=ListUploadedFiles)
filelist_button.place(x=230, y=90)


root.mainloop()


