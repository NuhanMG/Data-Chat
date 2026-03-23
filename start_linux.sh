#!/bin/bash
# Chat-with-DB Linux Startup Script

echo "========================================="
echo "Starting Chat-with-DB on Linux..."
echo "========================================="

# Helper function to stop background services when script exits
cleanup() {
    echo ""
    echo "Stopping services..."
    kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
    exit
}

trap cleanup SIGINT SIGTERM EXIT

# 1. Start Backend
echo "[1/2] Starting FastAPI Backend on 0.0.0.0:8000..."
cd backend || exit

# Attempt to use virtual environment if exists (common Linux paths)
if [ -d "../.venv" ]; then
    source ../.venv/bin/activate
elif [ -d "venv" ]; then
    source venv/bin/activate
fi

# Run Uvicorn in background binding to all interfaces
python3 -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!
cd ..

# 2. Start Frontend
echo "[2/2] Starting React Frontend on 0.0.0.0:5173..."
echo "      (Make sure VITE_API_URL is set in frontend/.env if accessing from another machine)"
cd frontend || exit

# Ensure dependencies are installed
if [ ! -d "node_modules" ]; then
    echo "      Installing Node dependencies..."
    npm install
fi

# Start Vite in background (package.json has --host 0.0.0.0)
npm run dev &
FRONTEND_PID=$!
cd ..

echo "========================================="
echo "System is running!"
echo "Backend PID: $BACKEND_PID"
echo "Frontend PID: $FRONTEND_PID"
echo "Press Ctrl+C to stop."
echo "========================================="

wait
