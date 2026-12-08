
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
