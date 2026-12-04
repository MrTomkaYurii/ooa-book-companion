"""Section 1.2. Couriers: variation along two dimensions through inheritance (subclass explosion)."""
from abc import ABC, abstractmethod
from decimal import Decimal as D


class Courier(ABC):
    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def max_weight(self) -> D: ...

    @abstractmethod
    def base_rate(self) -> D: ...

    @abstractmethod
    def rate_per_km(self) -> D: ...

    def can_carry(self, weight: D) -> bool:
        return weight <= self.max_weight()

    @abstractmethod
    def payout(self, distance: D) -> D: ...


# --- dimension 1: kind of vehicle ---
class FootCourier(Courier):
    def max_weight(self): return D("5")
    def base_rate(self): return D("30")
    def rate_per_km(self): return D("12")


class BikeCourier(Courier):
    def max_weight(self): return D("10")
    def base_rate(self): return D("35")
    def rate_per_km(self): return D("10")


class CarCourier(Courier):
    def max_weight(self): return D("40")
    def base_rate(self): return D("50")
    def rate_per_km(self): return D("9")


# --- dimension 2: contract terms (duplicated for every kind of vehicle) ---
class FullTimeFootCourier(FootCourier):
    def payout(self, distance):
        return (self.base_rate() + self.rate_per_km() * distance).quantize(D("0.01"))


class FreelanceFootCourier(FootCourier):
    def payout(self, distance):
        return ((self.base_rate() + self.rate_per_km() * distance) * D("1.15")).quantize(D("0.01"))


class FullTimeBikeCourier(BikeCourier):
    def payout(self, distance):
        return (self.base_rate() + self.rate_per_km() * distance).quantize(D("0.01"))


class FreelanceBikeCourier(BikeCourier):
    def payout(self, distance):
        return ((self.base_rate() + self.rate_per_km() * distance) * D("1.15")).quantize(D("0.01"))


class FullTimeCarCourier(CarCourier):
    def payout(self, distance):
        return (self.base_rate() + self.rate_per_km() * distance).quantize(D("0.01"))


class FreelanceCarCourier(CarCourier):
    def payout(self, distance):
        return ((self.base_rate() + self.rate_per_km() * distance) * D("1.15")).quantize(D("0.01"))
