# Fabrix Shop Manager Deployment & Hostinger Live Guide

This guide details how to make the Fabrix Shop Manager system live on **Hostinger**, explaining data storage locations, backup/recovery, and production server setup.

---

## 1. Where is the Data Stored?

Fabrix operates with a **dual database strategy** designed for high availability and zero data loss:

1. **Production Mode (MySQL Database)**:
   - When deployed live, all data (Products, Invoices, Invoice Items, Users, and Dealer Purchases) is stored in a centralized **MySQL database**.
   - The connection credentials are read from your environment variables (`MYSQLHOST`, `MYSQLUSER`, `MYSQLPASSWORD`, etc.).

2. **Local/Offline Failover Mode (SQLite Database)**:
   - If the remote MySQL host is unreachable, the system automatically falls back to an offline-first **SQLite file** located at `fabrix_shop_manager/fabrix.db`.
   - This ensures you can continue creating invoices and registering stocks locally even if your server has internet connectivity issues.

---

## 2. Backup & Recovery Operations

To ensure you never lose data when upgrading, moving servers, or working offline:

1. **Manual Backup via UI**:
   - Go to the **Reports** page.
   - Scroll to the bottom to the **Database Backup & Recovery** section.
   - Click **Download Backup (JSON)**. This downloads a single portable `.json` file containing all data from all tables (SQLite or MySQL).
   
2. **Restoring/Importing Backup**:
   - In the same section on the **Reports** page, click the file input to select your exported `.json` backup file.
   - Click **Restore Database**.
   - *Note:* This wipes the active database (MySQL or SQLite) and replaces it entirely with the data from the backup.

3. **Database Migration (SQLite ➔ MySQL)**:
   - While running locally on SQLite, generate a backup via the UI.
   - Switch your environment variables to point to your live Hostinger MySQL instance.
   - Log into the live web page, navigate to **Reports**, and upload the backup JSON file. All data will be migrated to MySQL.

---

## 3. Detailed Steps to Deploy Live on Hostinger VPS

Hostinger provides standard Linux-based Virtual Private Servers (VPS). Follow these steps to host your application securely:

### Step A: Set Up the Hostinger VPS (Ubuntu)
1. Log in to your Hostinger Account, navigate to **VPS**, and install **Ubuntu 22.04 LTS** (or 24.04).
2. Connect to your VPS via SSH:
   ```bash
   ssh root@your_vps_ip
   ```

### Step B: Install Required Packages
Update system repositories and install Git, Python 3, pip, virtualenv, and Nginx:
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y git python3 python3-pip python3-venv nginx mysql-server
```

### Step C: Configure MySQL Server
1. Create a MySQL database and user on the Hostinger VPS:
   ```bash
   sudo mysql -u root
   ```
2. Run the SQL commands:
   ```sql
   CREATE DATABASE fabrix_shop_manager;
   CREATE USER 'fabrix_user'@'localhost' IDENTIFIED BY 'YourStrongPassword123!';
   GRANT ALL PRIVILEGES ON fabrix_shop_manager.* TO 'fabrix_user'@'localhost';
   FLUSH PRIVILEGES;
   EXIT;
   ```

### Step D: Clone & Configure the Project
1. Clone your project repository into `/var/www/fabrix`:
   ```bash
   git clone <your-repo-url> /var/www/fabrix
   cd /var/www/fabrix
   ```
2. Create a virtual environment and install dependencies:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
3. Create a `.env` file in the root folder (`/var/www/fabrix/.env`):
   ```ini
   MYSQLHOST=127.0.0.1
   MYSQLPORT=3306
   MYSQLUSER=fabrix_user
   MYSQLPASSWORD=YourStrongPassword123!
   MYSQLDATABASE=fabrix_shop_manager
   
   DATABASE_URL=mysql+pymysql://fabrix_user:YourStrongPassword123!@127.0.0.1:3306/fabrix_shop_manager
   SECRET_KEY=yoursecretkeyhere
   SOCKETIO_CORS_ALLOWED_ORIGINS=*
   APP_HOST=127.0.0.1
   APP_PORT=5000
   FLASK_APP=app.py
   FLASK_DEBUG=0
   ```

### Step E: Configure systemd (Gunicorn Background Service)
1. Create a service unit file to ensure the Flask/Socket.io server runs automatically in the background:
   ```bash
   sudo nano /etc/systemd/system/fabrix.service
   ```
2. Paste the following configuration:
   ```ini
   [Unit]
   Description=Gunicorn instance to serve Fabrix Shop Manager
   After=network.target

   [Service]
   User=root
   WorkingDirectory=/var/www/fabrix
   Environment="PATH=/var/www/fabrix/venv/bin"
   ExecStart=/var/www/fabrix/venv/bin/gunicorn --worker-class eventlet -w 1 -b 127.0.0.1:5000 app:app

   [Install]
   WantedBy=multi-user.target
   ```
3. Enable and start the service:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable fabrix
   sudo systemctl start fabrix
   ```

### Step F: Configure Nginx as Reverse Proxy
Nginx will route incoming internet requests (HTTP & WebSocket) from your domain to your Gunicorn process.

1. Open a new Nginx block:
   ```bash
   sudo nano /etc/nginx/sites-available/fabrix
   ```
2. Paste the configuration (replace `yourdomain.com` with your actual domain):
   ```nginx
   server {
       listen 80;
       server_name yourdomain.com www.yourdomain.com;

       location / {
           proxy_pass http://127.0.0.1:5000;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded-for;
           proxy_set_header X-Forwarded-Proto $scheme;
       }

       location /socket.io {
           proxy_pass http://127.0.0.1:5000/socket.io;
           proxy_http_version 1.1;
           proxy_set_header Upgrade $http_upgrade;
           proxy_set_header Connection "Upgrade";
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded-for;
       }
   }
   ```
3. Enable Nginx configuration and reload Nginx:
   ```bash
   sudo ln -s /etc/nginx/sites-available/fabrix /etc/nginx/sites-enabled/
   sudo nginx -t
   sudo systemctl restart nginx
   ```

### Step G: Secure with SSL (HTTPS)
Install Let's Encrypt Certbot to make your website use secure `https://`:
```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com
```
Follow the prompts to finalize the installation. Your server is now live and fully protected!
