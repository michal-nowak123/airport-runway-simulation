# Airport Runway & Taxiway Discrete-Event Simulation

Discrete-event simulation in Python modeling 24-hour aircraft departures across a taxiway with limited capacity (`simpy.Resource`) and a single runway with minimum separation times.

## What It Does
- Generates 24-hour departure schedules with bounded normal distributions for readiness deviation and takeoff procedure duration.
- Compares a **FIFO** queue policy against a **delay-threshold priority** policy across multiple parameter combinations and replications.
- Computes average maximum total delay and maximum queue waiting time.

## Tech Stack
- Python 3
- SimPy
- NumPy

## How to Run
```bash
pip install -r requirements.txt
python simulation.py