#!/bin/bash
set -euo pipefail

# ============================================================
# EC2 Setup Script for Staffing Scheduler
# Target: Amazon Linux 2023 / Ubuntu 22.04 on t3.xlarge
# ============================================================

echo "=== Updating system ==="
if command -v apt-get &> /dev/null; then
    sudo apt-get update && sudo apt-get upgrade -y
    sudo apt-get install -y git curl
elif command -v yum &> /dev/null; then
    sudo yum update -y
    sudo yum install -y git curl
fi

echo "=== Installing Docker ==="
if ! command -v docker &> /dev/null; then
    curl -fsSL https://get.docker.com | sudo sh
    sudo usermod -aG docker $USER
    sudo systemctl enable docker
    sudo systemctl start docker
    echo "Docker installed. You may need to log out and back in for group changes."
fi

echo "=== Installing Docker Compose ==="
if ! command -v docker compose &> /dev/null; then
    sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" \
        -o /usr/local/bin/docker-compose
    sudo chmod +x /usr/local/bin/docker-compose
fi

echo "=== Setup complete ==="
echo ""
echo "Next steps:"
echo "  1. Clone your repo:  git clone <your-repo-url> && cd TARP_Project"
echo "  2. Copy env file:    cp .env.production .env"
echo "  3. Edit .env:        nano .env  (set passwords, EC2 IP, secret key)"
echo "  4. Start services:   docker compose -f docker-compose.prod.yml --env-file .env up -d --build"
echo "  5. Run migrations:   docker exec staffing_backend alembic upgrade head"
echo "  6. Check status:     docker compose -f docker-compose.prod.yml ps"
echo "  7. View logs:        docker compose -f docker-compose.prod.yml logs -f"
