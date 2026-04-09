#!/bin/bash
# Build and start Docker Compose services

set -e

echo "================================"
echo "Docker Compose Build & Start"
echo "================================"
echo

# Check if .env.docker exists
if [ ! -f .env.docker ]; then
    echo "⚠️  .env.docker not found, copying from example..."
    cp .env.docker.example .env.docker
    echo "📝 Please edit .env.docker with your OpenAI API key"
    exit 1
fi

# Build images
echo "🏗️  Building Docker images..."
docker-compose build

# Start services
echo "🚀 Starting services..."
docker-compose up -d

# Wait for services to be healthy
echo "⏳ Waiting for services to be ready..."
sleep 5

# Check health
echo "🔍 Checking service health..."
docker-compose ps

echo
echo "✅ Services started!"
echo
echo "📝 Useful commands:"
echo "   View logs:    docker-compose logs -f"
echo "   Stop:         docker-compose down"
echo "   Restart:      docker-compose restart"
echo "   Shell (API):  docker-compose exec api bash"
echo "   Shell (DB):   docker-compose exec mongo mongosh"
echo
echo "🌐 API available at: http://localhost:8000"
echo "📖 API docs at: http://localhost:8000/docs"
