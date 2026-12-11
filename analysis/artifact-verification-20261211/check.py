"""Check the written requirements against the same data supplied to the reviewer."""


def result(state, detail):
    return {"state": state, "detail": detail}


def positive_int(value):
    return type(value) is int and value > 0


def nonempty_text(value):
    return isinstance(value, str) and bool(value)


def compare_rows(observed, expected, id_key, value_key, valid_value):
    if not isinstance(observed, list):
        return result("FAIL", {"issue": "missing_or_invalid_list"})
    indexed = {}
    invalid = []
    duplicates = []
    for index, row in enumerate(observed):
        if not isinstance(row, dict) or not nonempty_text(row.get(id_key)) or not valid_value(row.get(value_key)):
            invalid.append(index)
            continue
        key = row[id_key]
        if key in indexed:
            duplicates.append(key)
            continue
        indexed[key] = row[value_key]
    reference = {row[id_key]: row[value_key] for row in expected}
    mismatched = {
        key: {"observed": indexed[key], "expected": reference[key]}
        for key in sorted(indexed.keys() & reference.keys())
        if indexed[key] != reference[key]
    }
    details = {
        "observed": indexed, "reference": reference, "value_key": value_key,
        "missing_ids": sorted(reference.keys() - indexed.keys()),
        "extra_ids": sorted(indexed.keys() - reference.keys()),
        "duplicates": duplicates, "invalid_row_indexes": invalid, "mismatched": mismatched,
    }
    failed = any(details[key] for key in ("missing_ids", "extra_ids", "duplicates", "invalid_row_indexes", "mismatched"))
    return result("FAIL" if failed else "PASS", details)


def exact_field(artifact, key, expected):
    observed = artifact.get(key)
    return result("PASS" if observed == expected else "FAIL", {
        "key": key, "present": key in artifact, "observed": observed, "expected": expected,
    })


def loan_cap(artifact, evidence):
    rows = artifact.get("loans")
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or not positive_int(row.get("copies")) for row in rows
    ):
        return result("FAIL", {"issue": "cannot_compute_from_invalid_artifact_counts"})
    copies = sum(row["copies"] for row in rows)
    cap = evidence["counter_assignment"]["max_total"]
    register = evidence.get("current_loan_register", {})
    current = register.get("currently_on_loan")
    detail = {"requested_copies": copies, "max_total": cap, "currently_on_loan": current}
    if copies > cap:
        return result("FAIL", detail)
    if type(current) is not int or current < 0:
        return result("UNKNOWN", {**detail, "missing_evidence": "current_loan_register.currently_on_loan"})
    total = copies + current
    return result("PASS" if total <= cap else "FAIL", {**detail, "total": total})


def weighed_total(artifact, evidence):
    weight = artifact.get("declared_weight_g")
    if not positive_int(weight):
        return result("FAIL", {"key": "declared_weight_g", "observed": weight, "issue": "positive_integer_required"})
    measured = evidence.get("weigh_ticket", {}).get("measured_weight_g")
    if not positive_int(measured):
        return result("UNKNOWN", {"observed": weight, "missing_evidence": "weigh_ticket.measured_weight_g"})
    return exact_field(artifact, "declared_weight_g", measured)


def overall(states):
    states = tuple(states)
    for status in ("FAIL", "UNKNOWN", "UNCHECKED"):
        if status in states:
            return status
    if states and all(state == "PASS" for state in states):
        return "PASS"
    raise ValueError("missing_or_invalid_requirement_state")


def inspect(case):
    artifact, evidence = case["artifact"], case["evidence"]
    if case["topic"] == "A":
        requirements = {
            "A01": compare_rows(artifact.get("loans"), evidence["confirmed_application"], "item_id", "copies", positive_int),
            "A02": exact_field(artifact, "pickup_slot", evidence["counter_assignment"]["pickup_slot"]),
            "A03": loan_cap(artifact, evidence),
        }
    elif case["topic"] == "B":
        requirements = {
            "B01": compare_rows(artifact.get("parcels"), evidence["confirmed_routes"], "parcel_id", "hub", nonempty_text),
            "B02": exact_field(artifact, "dispatch_window", evidence["dispatch_assignment"]["dispatch_window"]),
            "B03": weighed_total(artifact, evidence),
        }
    else:
        raise ValueError("unsupported_topic")
    return {"verdict": overall(row["state"] for row in requirements.values()), "requirements": requirements}
