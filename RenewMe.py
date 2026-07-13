import pandas as pd
import mysql.connector
from mysql.connector import Error
from datetime import datetime
import requests
import ctypes
import socket
from tkinter import Tk, Label, Entry, Button, messagebox, Listbox, Scrollbar, END, PhotoImage

# === Utility Functions ===

def format_phone_number(phone_number):
    phone = str(phone_number).strip()
    if phone.startswith("+233") and len(phone) == 13:
        return phone
    elif phone.startswith("0") and len(phone) == 10:
        return "+233" + phone[1:]
    elif len(phone) == 9 and phone.isdigit():
        return "+233" + phone
    else:
        return None


def check_internet_connection():
    """Return True if device is connected to the internet."""
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=2)
        return True
    except OSError:
        return False


def update_live_status():
    global glow_intensity, glow_direction

    # Ensure glow intensity stays within valid RGB range
    glow_intensity = max(0, min(glow_intensity, 255))

    if check_internet_connection():
        color = f"#00{glow_intensity:02x}00"
        live_label.config(text="🟢 LIVE", fg=color)
        glow_intensity += glow_direction
        if glow_intensity >= 255 or glow_intensity <= 80:
            glow_direction *= -1
    else:
        live_label.config(text="🔴 OFFLINE", fg="red")
        glow_intensity = 100  # reset glow

    window.after(30, update_live_status)


def send_sms_via_mnotify(api_key, recipient, message, sender=" renew alert"):
    """Send SMS using mNotify API."""
    endpoint = "https://api.mnotify.com/api/sms/quick"
    url = f"{endpoint}?key={api_key}"
    payload = {
        "recipient": [recipient],
        "sender": sender,
        "message": message,
        "is_schedule": False,
        "schedule_date": ""
    }

    try:
        response = requests.post(url, json=payload)
        result = response.json()
        print(f"SMS sent to {recipient}: {result}")
    except Exception as e:
        print(f"Error sending SMS to {recipient}: {e}")


def connect_database():
    """Connect to DB and fetch expiring users."""
    global soon_expiring, api_key_global
    host = host_entry.get()
    user = user_entry.get()
    password = pass_entry.get()
    database = db_entry.get()
    port = port_entry.get()
    api_key_global = api_entry.get()

    if not all([host, user, database, port, api_key_global]):
        messagebox.showerror("Missing Input", "Please fill in all required fields.")
        return

    try:
        connection = mysql.connector.connect(
            host=host, user=user, password=password,
            database=database, port=int(port)
        )

        if connection.is_connected():
            print("Database connection successful")

            query = "SELECT name, telephone, end_date FROM members"
            df = pd.read_sql(query, connection)

    except Error as e:
        messagebox.showerror("Database Error", f"Failed to connect: {e}")
        return
    finally:
        if 'connection' in locals() and connection.is_connected():
            connection.close()
            print("Database connection closed")

    if df.empty:
        messagebox.showinfo("No Data", "No records found in the database.")
        return

    df['end_date'] = pd.to_datetime(df['end_date'])
    today = datetime.today()
    df['days_left'] = (df['end_date'] - today).dt.days
    soon_expiring = df[df['days_left'] < 30]

    if soon_expiring.empty:
        messagebox.showinfo("No Expiring Policies", "No users have policies expiring within 30 days.")
        return

    listbox.delete(0, END)
    for _, row in soon_expiring.iterrows():
        listbox.insert(END, f"{row['name']} ({row['telephone']}) - {row['days_left']} days left")

    send_btn.config(state="normal")
    messagebox.showinfo("Connected", "Connection successful. Expiring users loaded!")


def send_notifications():
    """Send messages to all soon-expiring users."""
    if soon_expiring.empty:
        messagebox.showinfo("No Users", "No users to send notifications to.")
        return

    for _, row in soon_expiring.iterrows():
        phone = format_phone_number(row['telephone'])
        if not phone:
            print(f"Skipping invalid phone number: {row['telephone']}")
            continue

        msg = (
            f"Dear {row['name']}, your National Health Insurance Membership "
            f"will expire in {row['days_left']} days. Please renew to "
            f"avoid service interruptions. Dial *929# to renew or call 054XXXXXXX for assistance."
        )
        send_sms_via_mnotify(api_key_global, phone, msg)

    messagebox.showinfo("Completed", "All notifications have been sent successfully!")


# === GUI SETUP ===
window = Tk()
window.title("Renew Me")
window.geometry("460x540")
window.resizable(False, False)

# 🪟 App Icon + Taskbar Fix
try:
    window.iconbitmap("RenewMe.ico")
    myappid = 'ben.alert.renewme'
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
except Exception as e:
    print("Icon setup skipped:", e)

# === LIVE Label with Glow Animation ===
glow_intensity = 100
glow_direction = 10
live_label = Label(window, text="Checking...", font=("Arial", 11, "bold"))
live_label.pack(pady=(5, 0))
update_live_status()

# === Input Fields ===
Label(window, text="Database Host:").pack(pady=(5, 0))
host_entry = Entry(window, width=40)
host_entry.insert(0, "localhost")
host_entry.pack()

Label(window, text="Database User:").pack(pady=(5, 0))
user_entry = Entry(window, width=40)
user_entry.insert(0, "root")
user_entry.pack()

Label(window, text="Database Password:").pack(pady=(5, 0))
pass_entry = Entry(window, width=40, show="*")
pass_entry.pack()

Label(window, text="Database Name:").pack(pady=(5, 0))
db_entry = Entry(window, width=40)
db_entry.insert(0, "members-db")
db_entry.pack()

Label(window, text="Database Port:").pack(pady=(5, 0))
port_entry = Entry(window, width=40)
port_entry.insert(0, "3306")
port_entry.pack()

Label(window, text="mNotify API Key:").pack(pady=(5, 0))
api_entry = Entry(window, width=40, show="*")
api_entry.pack()

# === Buttons ===
Button(window, text="Connect", font=("Arial", 13, "bold"), bg="blue", fg="white",
       width=25, command=connect_database).pack(pady=15)

send_btn = Button(window, text="Send Notifications", font=("Arial", 13, "bold"),
                  bg="green", fg="white", width=25, command=send_notifications, state="disabled")
send_btn.pack(pady=5)

# === Listbox for affected users ===
Label(window, text="Expiring Users:").pack(pady=(10, 0))
scroll = Scrollbar(window)
scroll.pack(side="right", fill="y")

listbox = Listbox(window, width=55, height=10, yscrollcommand=scroll.set)
listbox.pack()
scroll.config(command=listbox.yview)

window.mainloop()
