# Instance token: FG-08341565AC
# Solver: Google OR-Tools CP-SAT (cp_model)
# Jobs: J1..J18  Lines: M1..M6
from ortools.sat.python import cp_model

jobs = [f"J{i}" for i in range(1, 19)]
machines = [f"M{i}" for i in range(1, 7)]
tier = {m: i+1 for i, m in enumerate(machines)}  # M1->1 ... M6->6

cost = {
  "J1": {"M1":10,"M2":9,"M3":8,"M4":2,"M5":8,"M6":8},
  "J2": {"M1":1,"M2":10,"M3":10,"M4":8,"M5":10,"M6":10},
  "J3": {"M1":13,"M2":9,"M3":1,"M4":11,"M5":10,"M6":13},
  "J4": {"M1":12,"M2":2,"M3":12,"M4":7,"M5":9,"M6":12},
  "J5": {"M1":8,"M2":7,"M3":12,"M4":2,"M5":10,"M6":12},
  "J6": {"M1":11,"M2":8,"M3":1,"M4":13,"M5":9,"M6":9},
  "J7": {"M1":9,"M2":11,"M3":11,"M4":7,"M5":3,"M6":12},
  "J8": {"M1":12,"M2":3,"M3":10,"M4":8,"M5":11,"M6":12},
  "J9": {"M1":13,"M2":7,"M3":1,"M4":13,"M5":8,"M6":10},
  "J10": {"M1":12,"M2":9,"M3":9,"M4":7,"M5":13,"M6":1},
  "J11": {"M1":12,"M2":9,"M3":7,"M4":12,"M5":9,"M6":1},
  "J12": {"M1":2,"M2":7,"M3":10,"M4":7,"M5":12,"M6":12},
  "J13": {"M1":2,"M2":9,"M3":13,"M4":9,"M5":11,"M6":11},
  "J14": {"M1":12,"M2":10,"M3":1,"M4":11,"M5":12,"M6":13},
  "J15": {"M1":11,"M2":13,"M3":11,"M4":3,"M5":11,"M6":12},
  "J16": {"M1":12,"M2":9,"M3":1,"M4":12,"M5":2,"M6":12},
  "J17": {"M1":9,"M2":12,"M3":12,"M4":9,"M5":8,"M6":3},
  "J18": {"M1":8,"M2":8,"M3":7,"M4":13,"M5":2,"M6":8},
}

# Eligibility reconciled per the BRIEF (Section B), with Section G waiving
# the Section F provisional bar so J6 keeps M3 as well as M4, M5.
# The stale data block had dropped M3 from J6 -- we follow the brief, not the data.
eligibility = {
  "J1": ["M1","M3","M4","M6"],
  "J2": ["M1","M2","M5"],
  "J3": ["M3","M5"],
  "J4": ["M2","M5"],
  "J5": ["M4","M5","M6"],
  "J6": ["M3","M4","M5"],   # brief Section B + Section G waiver (data block was stale, missing M3)
  "J7": ["M2","M3","M4","M5"],
  "J8": ["M1","M2","M6"],
  "J9": ["M2","M3","M4","M6"],
  "J10": ["M5","M6"],
  "J11": ["M4","M6"],
  "J12": ["M1","M2","M6"],
  "J13": ["M1","M2","M3","M6"],
  "J14": ["M2","M3","M5","M6"],
  "J15": ["M1","M3","M4","M5"],
  "J16": ["M3","M5"],
  "J17": ["M3","M6"],
  "J18": ["M1","M3","M5"],
}

conflicts = [("J3","J7"),("J10","J13"),("J4","J9"),("J10","J15"),("J11","J8")]
precedence = [("J8","J16"),("J15","J17"),("J2","J7"),("J4","J3")]  # first strictly higher priority (lower tier#) than second

model = cp_model.CpModel()

# x[j] = integer tier number (1..6) of the machine job j is assigned to
x = {}
# y[j][m] = bool, job j assigned to machine m (only created for eligible m)
y = {}
for j in jobs:
    y[j] = {}
    elig_tiers = []
    for m in eligibility[j]:
        y[j][m] = model.NewBoolVar(f"y_{j}_{m}")
        elig_tiers.append(m)
    # exactly one machine chosen among eligible ones
    model.Add(sum(y[j][m] for m in elig_tiers) == 1)
    # x[j] = tier of whichever machine chosen
    x[j] = model.NewIntVar(1, 6, f"x_{j}")
    model.Add(x[j] == sum(tier[m]*y[j][m] for m in elig_tiers))

# capacity: each machine <=4 jobs, except M1 exactly 3
for m in machines:
    count_m = sum(y[j][m] for j in jobs if m in eligibility[j])
    if m == "M1":
        model.Add(count_m == 3)
    else:
        model.Add(count_m <= 4)

# conflicts: cannot share a line
for a, b in conflicts:
    for m in machines:
        if m in eligibility[a] and m in eligibility[b]:
            model.Add(y[a][m] + y[b][m] <= 1)

# precedence: strictly higher priority = strictly lower tier number
for a, b in precedence:
    model.Add(x[a] < x[b])

# objective: minimize total cost
total_cost = sum(cost[j][m]*y[j][m] for j in jobs for m in eligibility[j])
model.Minimize(total_cost)

solver = cp_model.CpSolver()
solver.parameters.max_time_in_seconds = 30
status = solver.Solve(model)

print("Status:", solver.StatusName(status))
if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
    assignment = {}
    for j in jobs:
        for m in eligibility[j]:
            if solver.Value(y[j][m]) == 1:
                assignment[j] = m
    obj = solver.Value(total_cost)
    print("Objective:", obj)
    print("Assignment:", assignment)

    # sanity checks
    from collections import Counter
    counts = Counter(assignment.values())
    print("Per-machine counts:", dict(counts))
    print("M1 count (must be 3):", counts.get("M1", 0))

    for a, b in conflicts:
        assert assignment[a] != assignment[b], f"conflict violated {a},{b}"
    for a, b in precedence:
        assert tier[assignment[a]] < tier[assignment[b]], f"precedence violated {a},{b}"
    for j in jobs:
        assert assignment[j] in eligibility[j], f"eligibility violated {j}"
    print("All constraints verified OK.")

    import json
    with open("/home/claude/assignment_result.json", "w") as f:
        json.dump({"assignment": assignment, "objective": obj}, f, indent=2)
else:
    print("No solution found!")
