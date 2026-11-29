# Science Toolkit

A web app for scientific calculations that shows its working: exact answers, the formula
used, step-by-step solutions and plots. Ask a question on the homepage ("5 ft to m",
"speed of light", "derivative of sin(x)^2") and it goes to the right tool.

![Screenshot of the homepage](docs/screenshot.png) <!-- add a screenshot at docs/screenshot.png -->

## Features

- **Math engine**: solve, simplify, expand, factor, differentiate, integrate, limits and
  sums with SymPy. A maths editor (MathLive) with templates and a virtual keyboard,
  worked steps for derivatives and integrals, and plots.
- **Unit converter**: conversions between compatible units with Pint, showing the
  conversion formula.
- **Physical constants**: a reference table of CODATA 2022 values from `scipy.constants`,
  with uncertainties, symbols and copy buttons.

Every computation runs in a separate process with a 5-second limit, so a hard input can't
tie up the server.

## Run locally

Requires Python 3.14 (see `.python-version`).

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
DJANGO_DEBUG=1 python manage.py runserver
```

Then open <http://127.0.0.1:8000>. Without `DJANGO_DEBUG=1` the app runs in production
mode and needs the variables in `.env.example`.

## Tests

```sh
pytest
```

Browser tests run in Google Chrome through Playwright and are skipped if Chrome isn't
installed. `benchmarks/bench_math_engine.py` times the math engine on ~100 inputs (not
part of the test suite).

## Tech stack

Python, Django, HTMX, SymPy, NumPy/SciPy, Pint, KaTeX, MathLive, Plotly, Bootstrap;
gunicorn and WhiteNoise in production.

## Deploy on Railway

1. Create a Railway project from this GitHub repository.
2. Set the variables `DJANGO_SECRET_KEY` (a long random string) and, if you use a custom
   domain, `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`. The Railway domain is
   allowed automatically.
3. Generate a public domain under the service's *Networking* settings.

`railway.json` starts the app with `scripts/start.sh` (migrate, collectstatic, gunicorn)
and checks `/healthz`. Settings are in `gunicorn.conf.py` and `.env.example`.

## License

MIT, see [LICENSE](LICENSE).
