# ShopLocal - Dockerized Deployment

E-commerce platform for Indian artisans. Clone and deploy in minutes using Docker.

## Prerequisites
- AWS EC2 instance (Amazon Linux / Ubuntu)
- Docker installed
- Docker Compose installed
- MariaDB running with `shoplocal` database

## Installation

### 1. Install Docker
```bash
sudo yum update -y
sudo yum install docker -y
sudo service docker start
sudo usermod -aG docker $USER
newgrp docker
```

### 2. Install Docker Compose
```bash
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
docker-compose --version
```

### 3. Clone the repo
```bash
git clone -b feature/docker-deployment git@github.com:Nixace-Technologies/Shoplocal-Dockerized.git
cd Shoplocal-Dockerized
```

### 4. Setup environment variables
```bash
cp catalog-service/.env.example catalog-service/.env
cp order-service/.env.example order-service/.env
cp inventory-service/.env.example inventory-service/.env
cp recommendation-service/.env.example recommendation-service/.env
cp admin-service/.env.example admin-service/.env
cp api-gateway/.env.example api-gateway/.env
cp admin-ui-service/.env.example admin-ui-service/.env
cp storefront-ui-service/.env.example storefront-ui-service/.env
```

Edit each `.env` file and replace:
- `<your-server-private-ip>` → your EC2 private IP (e.g. 172.31.15.226)
- `<your-db-password>` → your MariaDB root password
```bash
Automatically replace placeholders:

```bash
find . -type f -name ".env" -exec sed -i 's/<your-server-private-ip>/172.31.5.188/g; s/<your-db-password>/root123/g' {} +
```
```

### 5. Import database
```bash
mysql -u root -p shoplocal < database_enhanced.sql
```

### 6. Build images
⚠️ Must build images manually before running compose (older Docker versions don't support buildx)
```bash
docker build -t shoplocal-dockerized-catalog-service ./catalog-service
docker build -t shoplocal-dockerized-order-service ./order-service
docker build -t shoplocal-dockerized-inventory-service ./inventory-service
docker build -t shoplocal-dockerized-recommendation-service ./recommendation-service
docker build -t shoplocal-dockerized-admin-service ./admin-service
docker build -t shoplocal-dockerized-api-gateway ./api-gateway
docker build -t shoplocal-dockerized-admin-ui-service ./admin-ui-service
docker build -t shoplocal-dockerized-storefront-ui-service ./storefront-ui-service
```

### 7. Start everything
```bash
docker-compose up -d
docker-compose ps
```

### 8. Verify
```bash
curl http://localhost:9000/health
curl http://localhost:5010/health
curl http://localhost:8080
```

## Access
| Service | URL |
|---|---|
| Storefront | http://YOUR-PUBLIC-IP:8080 |
| Admin Panel | http://YOUR-PUBLIC-IP:5010/admin/login |
| API Gateway | http://YOUR-PUBLIC-IP:9000/health |

## Services & Ports
| Service | Port |
|---|---|
| storefront-ui-service | 8080 |
| api-gateway | 9000 |
| catalog-service | 5001 |
| order-service | 5002 |
| inventory-service | 5003 |
| recommendation-service | 5004 |
| admin-service | 5005 |
| admin-ui-service | 5010 |

## AWS Security Group
Make sure these ports are open in your EC2 security group:
`8080, 9000, 5001, 5002, 5003, 5004, 5005, 5010, 22`

## Useful Commands
```bash
docker-compose ps           # check status
docker-compose down         # stop all
docker-compose up -d        # start all
docker-compose logs -f      # live logs
docker logs <name> --tail 20  # single service logs
```

## Troubleshooting
**Services hanging/not responding:**
Already fixed in docker-compose.yml with `--workers 4 --timeout 30`

**Admin button going to wrong IP:**
Already fixed - admin URL is now dynamic based on current server IP

**DB connection refused:**
- Make sure MariaDB allows remote connections
- Check DB_HOST is set to private IP not localhost
- Run: `mysql -u root -p -e "GRANT ALL ON *.* TO 'root'@'%' WITH GRANT OPTION; FLUSH PRIVILEGES;"`
