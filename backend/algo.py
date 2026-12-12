from collections import defaultdict
import math
from typing import Callable, TypeVar

T = TypeVar("T")

def merge_sorted(a: list[T], b: list[T], key: Callable[[T], object] = lambda x: x) -> list[T]:
    result: list[T] = []
    i = j = 0
    while i < len(a) and j < len(b):
        if key(a[i]) <= key(b[j]):
            result.append(a[i])
            i += 1
        else:
            result.append(b[j])
            j += 1
    result.extend(a[i:])
    result.extend(b[j:])
    return result

def second_highest_fare(fares: list[int]) -> int | None:
    largest = second = None
    for fare in fares:
        if largest is None or fare > largest:
            second, largest = largest, fare
        elif fare < largest and (second is None or fare > second):
            second = fare
    return second

def duplicate_bookings(bookings: list[dict]) -> list[tuple[int, int]]:
    counts = defaultdict(int)
    for booking in bookings:
        counts[(booking["passenger_id"], booking["trip_id"])] += 1
    return sorted(pair for pair, count in counts.items() if count > 1)

def pairs_for_budget_nested(fares: list[int], budget: int) -> tuple[list[tuple[int, int]], int]:
    pairs, comparisons = [], 0
    for i in range(len(fares)):
        for j in range(i + 1, len(fares)):
            comparisons += 1
            if fares[i] + fares[j] == budget:
                pairs.append((i, j))
    return pairs, comparisons

def pairs_for_budget_hashed(fares: list[int], budget: int) -> tuple[list[tuple[int, int]], int]:
    pairs, seen, lookups = [], defaultdict(list), 0
    for j, fare in enumerate(fares):
        lookups += 1
        for i in seen[budget - fare]:
            pairs.append((i, j))
        seen[fare].append(j)
    pairs.sort()
    return pairs, lookups

def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(left * right for left, right in zip(a, b))
    magnitude_a = math.sqrt(sum(value * value for value in a))
    magnitude_b = math.sqrt(sum(value * value for value in b))
    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0
    return dot / (magnitude_a * magnitude_b)
