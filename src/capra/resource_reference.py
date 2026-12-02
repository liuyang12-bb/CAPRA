"""Joint Synergy demand and finite differences for physical placement."""
from bisect import bisect_right
from dataclasses import dataclass

from .response_v2 import V2Responses


@dataclass(frozen=True)
class ResourceReference:
    cpu_reference_per_gpu: float
    ram_reference_per_gpu: float
    cpu_reference_total: float
    ram_reference_total: float
    cpu_marginal_gain: float
    ram_marginal_gain: float
    dual_resource_gain: float
    profile_source: str | None
    profile_mapping_mode: str
    profile_confidence: str
    fallback_reason: str | None = None

    @property
    def sensitivity(self):
        if self.fallback_reason:
            return "unknown"
        if self.dual_resource_gain > 0 or (self.cpu_marginal_gain > 0 and self.ram_marginal_gain > 0):
            return "dual"
        if self.cpu_marginal_gain > 0:
            return "cpu"
        if self.ram_marginal_gain > 0:
            return "ram"
        return "insensitive"


class ReferenceResponses(V2Responses):
    """Supply a neutral execution multiplier for an unknown proportional profile."""

    def rhos(self, app, g, points):
        if app not in self.tables:
            return [1.0 for _ in points]
        return super().rhos(app, g, points)


class ResourceReferences:
    def __init__(self, response, nodes):
        self.response = response
        self.nodes = {n.id: n for n in nodes}
        self.cache = {}

    def get_resource_reference(self, job, sia_decision, *, node=None, gpus_on_node=None):
        """Use the supplied shard's GPU count once for its own joint point."""
        app = job if isinstance(job, str) else job.app_name
        node = node or self.nodes[sia_decision.node]
        if gpus_on_node is None and sia_decision.nodes != 1:
            raise ValueError("Multi-node demand needs an explicit GPU count on this node")
        gpus = sia_decision.gpus if gpus_on_node is None else gpus_on_node
        if not 0 < gpus <= min(sia_decision.gpus, node.gpus) or node.gpu_type != sia_decision.gpu_type:
            raise ValueError("GPU contract and reference node are incompatible")
        key = (app, node.id, gpus)
        if key not in self.cache:
            self.cache[key] = self._reference(app, gpus, node)
        return self.cache[key]

    def _reference(self, app, gpus, node):
        response = self.response
        cpu = node.cpu / node.gpus
        ram = node.ram / node.gpus
        profile = response.data["profiles"].get(app)
        if profile is None:
            return ResourceReference(cpu, ram, cpu * gpus, ram * gpus, 0., 0., 0.,
                                     None, "proportional", "unknown", "UNKNOWN_PROFILE")
        total_c, total_m = response.preferred(app, gpus, node)

        def next_point(axis, value, limit):
            idx = bisect_right(axis, value + 1e-10)
            return min(axis[idx], limit) if idx < len(axis) and limit > value else value

        next_c = next_point(response.ca, cpu, node.cpu / gpus)
        next_m = next_point(response.ma, ram, node.ram / gpus)
        points = [(c * gpus, m * gpus) for c, m in
                  ((cpu, ram), (next_c, ram), (cpu, next_m), (next_c, next_m))]
        base, only_c, only_m, joint = response.rhos(app, gpus, points)
        scale = max(base, only_c, only_m, joint, 1e-12)

        def positive(value):
            return round(max(0., value / scale), 12)

        return ResourceReference(
            total_c / gpus, total_m / gpus, total_c, total_m,
            positive(only_c - base), positive(only_m - base),
            positive(joint - only_c - only_m + base),
            profile.get("source"), "public_synergy_normalized_gpu_and_batch_shared", "mapped_public",
        )
