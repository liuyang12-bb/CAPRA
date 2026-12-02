"""Projected profile demand and proportional reservation are separate ledgers."""
from dataclasses import dataclass

CAPACITY_EPS = 1e-7


@dataclass
class ResourcePressureState:
    # The scheduler Node stores allocatable capacities after system reservations.
    node: object
    reserved_cpu: float = 0.
    reserved_ram: float = 0.
    locked_cpu: float = 0.
    locked_ram: float = 0.
    projected_cpu_demand: float = 0.
    projected_ram_demand: float = 0.
    used_gpu: int = 0
    proportional_cpu: float = 0.
    proportional_ram: float = 0.

    @property
    def free_gpu(self):
        return self.node.gpus - self.used_gpu

    def fallback(self, gpus):
        fraction = gpus / self.node.gpus
        return self.node.cpu * fraction, self.node.ram * fraction

    def fits(self, gpus, cpu, ram):
        return (gpus <= self.free_gpu
                and self.proportional_cpu + self.locked_cpu + cpu <= self.node.cpu + CAPACITY_EPS
                and self.proportional_ram + self.locked_ram + ram <= self.node.ram + CAPACITY_EPS)

    def add_lock(self, allocation):
        self.used_gpu += allocation.gpus
        self.locked_cpu += allocation.cpu
        self.locked_ram += allocation.ram
        self.projected_cpu_demand += allocation.cpu
        self.projected_ram_demand += allocation.ram

    def add(self, gpus, reference, quota=None):
        cpu, ram = self.fallback(gpus) if quota is None else (quota.cpu, quota.ram)
        assert self.fits(gpus, cpu, ram)
        self.used_gpu += gpus
        self.proportional_cpu += cpu
        self.proportional_ram += ram
        self.projected_cpu_demand += reference.cpu_reference_total
        self.projected_ram_demand += reference.ram_reference_total

    def pressures(self, reference=None):
        extra_cpu = reference.cpu_reference_total if reference else 0.
        extra_ram = reference.ram_reference_total if reference else 0.
        return ((self.projected_cpu_demand + extra_cpu) / self.node.cpu,
                (self.projected_ram_demand + extra_ram) / self.node.ram)

    def snapshot(self):
        cpu, ram = self.pressures()
        return dict(total_cpu=self.node.cpu + self.reserved_cpu,
                    total_ram=self.node.ram + self.reserved_ram,
                    available_cpu=self.node.cpu, available_ram=self.node.ram,
                    reserved_cpu=self.reserved_cpu, reserved_ram=self.reserved_ram,
                    locked_cpu=self.locked_cpu, locked_ram=self.locked_ram,
                    projected_cpu_demand=self.projected_cpu_demand,
                    projected_ram_demand=self.projected_ram_demand,
                    projected_cpu_pressure=cpu, projected_ram_pressure=ram,
                    free_gpu=self.free_gpu, proportional_cpu=self.proportional_cpu,
                    proportional_ram=self.proportional_ram)
