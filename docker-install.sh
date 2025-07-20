#!/bin/bash
set -e

echo "🚀 Installing Docker Engine..."

# Update and install prerequisites
sudo apt update && sudo apt upgrade -y
sudo apt install -y ca-certificates curl gnupg lsb-release systemd

# Set up Docker's GPG key and repo
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | \
  sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
  https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# Install Docker
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Add user to docker group
sudo usermod -aG docker $USER

# Enable systemd in WSL if needed
echo -e "[boot]\nsystemd=true" | sudo tee /etc/wsl.conf > /dev/null

# Enable Docker TCP socket for Windows access
sudo mkdir -p /etc/systemd/system/docker.service.d
cat <<EOF | sudo tee /etc/systemd/system/docker.service.d/override.conf
[Service]
ExecStart=
ExecStart=/usr/bin/dockerd -H unix:///var/run/docker.sock -H tcp://0.0.0.0:2375
EOF

sudo systemctl daemon-reexec
sudo systemctl daemon-reload
sudo systemctl enable docker
sudo systemctl restart docker

# Verify Docker API is responsive
if curl -s http://localhost:2375/_ping | grep -q OK; then
  echo "✅ Docker daemon is running and accessible on TCP port 2375."
else
  echo "❌ Docker failed to start or is not reachable at localhost:2375."
fi

echo ""
echo "👉 You can verify Docker from Windows with:"
echo "   \$env:DOCKER_HOST = 'tcp://localhost:2375'"
echo "   docker version"
echo "   docker ps"

echo "⚠️ Restart WSL with 'wsl --shutdown' if this is your first time enabling systemd."
