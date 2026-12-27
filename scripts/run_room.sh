#!/bin/sh
# Start the interview room (if it is not running yet) and open it in Chrome.
#   scripts/run_room.sh
# The room is free: the interviewer is a Copilot helper in your terminal (say "start google interview" or
# "start system design interview" in the Copilot CLI). No API key is needed.
cd "$(dirname "$0")/../interview_room"
PORT=${INTERVIEW_PORT:-8777}
if ! curl -s -o /dev/null "http://127.0.0.1:$PORT/api/problems"; then
  nohup python3 server.py >> server.log 2>&1 &
  for i in 1 2 3 4 5 6 7 8 9 10; do
    curl -s -o /dev/null "http://127.0.0.1:$PORT/api/problems" && break
    sleep 0.5
  done
  echo "Room server started on http://127.0.0.1:$PORT (log: interview_room/server.log)"
else
  echo "Room server already running on http://127.0.0.1:$PORT"
fi
open -a "Google Chrome" "http://127.0.0.1:$PORT/"
