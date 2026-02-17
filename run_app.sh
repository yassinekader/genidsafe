#!/bin/bash

# ANSI Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}Initializing GenID Environment (mlgpu)...${NC}"

# Initialize Conda
eval "$(conda shell.bash hook)"
conda activate mlgpu

# Trap to kill all subprocesses on exit
trap 'kill 0' SIGINT SIGTERM EXIT

# Start Backend
echo -e "${GREEN}Starting Backend Server...${NC}"
cd backend
# Using uvicorn directly. Assuming uvicorn is installed in mlgpu env.
uvicorn main:app --reload --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!

# Wait a bit for backend to start
sleep 2

# Start Frontend
echo -e "${GREEN}Starting Frontend Client...${NC}"
cd ../frontend
npm run dev -- --host &
FRONTEND_PID=$!

echo -e "${BLUE}Services dependancies installed & running!${NC}"
echo "Backend: http://localhost:8000"
echo "Frontend: http://localhost:5173"
echo "Press Ctrl+C to stop both servers."

wait
