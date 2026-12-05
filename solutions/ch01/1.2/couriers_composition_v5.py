"""Exercise 1.2-3: design B after requirement B5 (electric scooter + partner cooperation). Couriers: the same two dimensions through composition and delegation."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal as D


@dataclass(frozen=True)
class Vehicle:                      # variation in DATA → instances, not subclasses
    name: str
    max_weight: D
    base_rate: D
    rate_per_km: D

    def fare(self, distance: D) -> D:
        return self.base_rate + self.rate_per_km * distance


FOOT = Vehicle("foot", D("5"), D("30"), D("12"))
BICYCLE = Vehicle("bicycle", D("10"), D("35"), D("10"))
CAR = Vehicle("car", D("40"), D("50"), D("9"))
SCOOTER = Vehicle("scooter", D("8"), D("35"), D("11"))   # B5: +1 constant


class ContractTerms(ABC):            # variation in BEHAVIOUR → polymorphism
    @abstractmethod
    def payout(self, fare: D) -> D: ...


class FullTime(ContractTerms):
    def payout(self, fare):
        return fare.quantize(D("0.01"))


class Freelance(ContractTerms):
    def payout(self, fare):
        return (fare * D("1.15")).quantize(D("0.01"))


class Partner(ContractTerms):   # B5: +1 class
    def payout(self, fare):
        return max(fare * D("0.9"), D("40")).quantize(D("0.01"))


class Courier:
    def __init__(self, name: str, vehicle: Vehicle, terms: ContractTerms):
        self.name = name
        self.vehicle = vehicle
        self.terms = terms

    def can_carry(self, weight: D) -> bool:
        return weight <= self.vehicle.max_weight

    def payout(self, distance: D) -> D:
        return self.terms.payout(self.vehicle.fare(distance))   # delegation

    def switch_vehicle(self, vehicle: Vehicle) -> None:   # a change of "kind" without a change of identity
        self.vehicle = vehicle
