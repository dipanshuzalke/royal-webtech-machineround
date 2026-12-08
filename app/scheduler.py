ALGORITHMS = [
    {
        "id": "first_fit",
        "name": "First Fit",
        "description": "Place the VM on the first node with enough free CPU and RAM.",
    },
    {
        "id": "best_fit",
        "name": "Best Fit",
        "description": "Choose the node with the smallest leftover CPU and RAM.",
    },
    {
        "id": "least_loaded",
        "name": "Least Loaded",
        "description": "Prefer the node with the lowest current CPU/RAM utilization.",
    },
    {
        "id": "round_robin",
        "name": "Round Robin",
        "description": "Rotate across eligible nodes so load is spread over time.",
    },
]


def select_node(nodes, cpu, ram, algorithm, rotation_index=0):
    eligible = [
        node for node in nodes
        if node["free_cpu"] >= cpu
        and node["free_ram"] >= ram
    ]

    if not eligible:
        return None

    if algorithm == "first_fit":
        return eligible[0]

    if algorithm == "best_fit":
        return min(
            eligible,
            key=lambda n: (
                n["free_cpu"] - cpu
            ) + (
                n["free_ram"] - ram
            )
        )

    if algorithm == "least_loaded":
        return min(
            eligible,
            key=lambda n: max(
                n["used_cpu"] / n["total_cpu"],
                n["used_ram"] / n["total_ram"]
            )
        )

    if algorithm == "round_robin":
        return eligible[rotation_index % len(eligible)]

    raise ValueError("Invalid scheduling algorithm")
