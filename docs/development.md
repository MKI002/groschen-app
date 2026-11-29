# Development

```bash
# Backend (Python 3.12)
cd backend
python -m venv .venv && . .venv/bin/activate
pip install --require-hashes --only-binary=:all: --no-deps -r requirements.txt
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
python -m pytest -q
GROSCHEN_DATA=./data python -m groschen.demo   # optional: fill with demo data
GROSCHEN_DATA=./data python -m groschen        # http://127.0.0.1:8420

# Web app (Node 22), with the backend running
cd frontend
npm ci
npm run dev                                      # http://127.0.0.1:5173
npm run build                                    # writes into backend/groschen/static
npm run build:demo                               # the web demo, into dist-demo
node scripts/readme-media.cjs                    # the README's pictures and clips, from that demo
```

`requirements.txt` is generated from `requirements.in` (the command is at the top of that file).
`overrides.txt` keeps the Hugging Face download client out of the image, since the model is
already inside it. `model.lock.json` pins the model revision and file hashes, and the build
stops if a download doesn't match. To move to a newer model revision, empty the three values;
the next build prints the new ones as a note on the run.

## Layout

```
backend/groschen/
  bank/         bank list, FinTS client, CSV import for any bank, storing transactions, sync
  categorize/   rules, merchant list, model, learning
  analytics/    cash flow, net worth, portfolio statistics, subscriptions, savings plans
  api/          HTTP endpoints
  netguard.py   allowlist for outgoing connections, and the connection log
  selftest.py   checks run inside the finished image before it's published
frontend/src/   React web app (no router or chart libraries)
android/        native Android app (see android/README.md)
docs/readme/    the README's pictures; src/ holds the layouts they are made from
unraid/         Unraid container template
docker-compose.yml  example for Docker Compose
Dockerfile      web app, packages, model and app in one image
```
