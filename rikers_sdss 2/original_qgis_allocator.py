"""
Renewable Rikers: cell-based land allocation for QGIS 3.
Use the model's Available Land Grid as input.
This is a deterministic, greedy planning heuristic, not an optimizer.
"""
import math
from qgis.PyQt.QtCore import QVariant
from qgis.core import (
    QgsProcessing, QgsProcessingAlgorithm, QgsProcessingException,
    QgsProcessingParameterFeatureSource, QgsProcessingParameterNumber,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterFeatureSink, QgsFeature, QgsFeatureSink,
    QgsField, QgsFields, QgsWkbTypes, QgsCoordinateReferenceSystem
)


class RenewableRikersAllocator(QgsProcessingAlgorithm):
    def name(self):
        return "renewable_rikers_allocator"

    def displayName(self):
        return "Allocate Renewable Rikers Land Uses"

    def group(self):
        return "Renewable Rikers"

    def groupId(self):
        return "renewable_rikers"

    def createInstance(self):
        return RenewableRikersAllocator()

    def shortHelpString(self):
        return (
            "Allocates whole grid cells using existing suitability scores. "
            "Zero and NULL scores are excluded. An acreage tolerance of 0.001 "
            "acres applies only to target/minimum comparisons. Measured acres "
            "are unchanged. WRRF and wetlands are binary; "
            "BESS and offshore wind use complete contiguous modules. The four-acre "
            "BESS baseline is attempted before user-ranked land uses; additional BESS "
            "modules compete according to the user's rank. Solar, meadow and community "
            "space can co-locate in any combination. Rank 1 is the highest priority; "
            "active discretionary uses need distinct ranks. The results include "
            "a map and a summary of requested versus allocated acreage. "
            "This greedy heuristic may report shortfalls even when a different "
            "arrangement could fit more land uses."
        )

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFeatureSource(
            "GRID", "Available Land Grid",
            [QgsProcessing.TypeVectorPolygon]))
        integer = QgsProcessingParameterNumber.Integer
        decimal = QgsProcessingParameterNumber.Double
        self.addParameter(QgsProcessingParameterNumber(
            "OSW_MW", "OSW Capacity MW", integer, 2000,
            minValue=0, maxValue=4000))
        self.addParameter(QgsProcessingParameterNumber(
            "BESS_ACRES", "BESS Acres (4-acre increments)", decimal, 4,
            minValue=4, maxValue=412))
        for key, label, default in [
            ("SOLAR_ACRES", "Solar Acres", 30),
            ("MEADOW_ACRES", "Meadow Acres", 10),
            ("COMMUNITY_ACRES", "Community Acres", 5)
        ]:
            self.addParameter(QgsProcessingParameterNumber(
                key, label, decimal, default, minValue=0, maxValue=413))
        self.addParameter(QgsProcessingParameterBoolean(
            "VISITOR", "Activate Visitor Center", True))
        self.addParameter(QgsProcessingParameterBoolean(
            "WETLAND", "Activate Wetland Restoration", True))
        # Rank 1 means allocate first, after mandatory/binary reservations.
        # Distinct defaults preserve the original infrastructure-first example.
        for key, label, default in [
            ("RANK_OSW", "OSW priority (1 = highest)", 2),
            ("RANK_BESS", "Additional BESS priority (1 = highest)", 1),
            ("RANK_SOLAR", "Solar priority (1 = highest)", 4),
            ("RANK_MEADOW", "Meadow priority (1 = highest)", 6),
            ("RANK_COMMUNITY", "Community space priority (1 = highest)", 5),
            ("RANK_VISITOR", "Visitor center priority (1 = highest)", 3)
        ]:
            self.addParameter(QgsProcessingParameterNumber(
                key, label, integer, default, minValue=1, maxValue=6))
        self.addParameter(QgsProcessingParameterFeatureSink(
            "MAP", "Land Allocation Map"))
        self.addParameter(QgsProcessingParameterFeatureSink(
            "SUMMARY", "Allocation Summary", QgsProcessing.TypeVector))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, "GRID", context)
        if source is None:
            raise QgsProcessingException("Select the Available Land Grid.")

        uses = ["wrrf", "wetland", "bess", "osw", "visitor",
                "solar_pv", "community", "meadow"]
        required = ["cell_id", "row_index", "col_index", "area_acres",
                    "wrrf_allocated", "available_acres"] + uses[1:]
        missing = [name for name in required if name not in source.fields().names()]
        if missing:
            raise QgsProcessingException("Missing fields: " + ", ".join(missing))

        osw_mw = self.parameterAsInt(parameters, "OSW_MW", context)
        bess_acres = self.parameterAsDouble(parameters, "BESS_ACRES", context)
        solar = self.parameterAsDouble(parameters, "SOLAR_ACRES", context)
        meadow = self.parameterAsDouble(parameters, "MEADOW_ACRES", context)
        community = self.parameterAsDouble(parameters, "COMMUNITY_ACRES", context)
        visitor = self.parameterAsBool(parameters, "VISITOR", context)
        wetland = self.parameterAsBool(parameters, "WETLAND", context)
        priority_fields = {
            "osw": "RANK_OSW", "bess": "RANK_BESS",
            "solar_pv": "RANK_SOLAR", "meadow": "RANK_MEADOW",
            "community": "RANK_COMMUNITY", "visitor": "RANK_VISITOR"
        }
        priorities = {use: self.parameterAsInt(parameters, key, context)
                      for use, key in priority_fields.items()}
        eps = 0.000001
        # Nominal half-acre cells can be slightly smaller than 0.5 due to
        # coordinate/area precision. Keep their real acreage; only relax
        # acreage threshold comparisons by the accepted 0.001-acre tolerance.
        acreage_tolerance = 0.001

        if osw_mw not in (0, 2000, 4000):
            raise QgsProcessingException("Choose OSW capacity: 0, 2000 or 4000 MW.")
        if abs(bess_acres / 4 - round(bess_acres / 4)) > eps:
            raise QgsProcessingException("BESS acreage must be a multiple of 4.")
        for label, target, minimum in [
            ("Solar", solar, 3), ("Meadow", meadow, 0.5),
            ("Community", community, 1)
        ]:
            if 0 < target < minimum:
                raise QgsProcessingException(
                    f"{label} must be 0 or at least {minimum} acres.")

        # Only requested discretionary uses need unique priority ranks.
        requested_uses = {"osw": osw_mw > 0, "bess": bess_acres > 4,
                          "solar_pv": solar > 0, "meadow": meadow > 0,
                          "community": community > 0, "visitor": visitor}
        active_uses = [use for use, active in requested_uses.items() if active]
        active_ranks = [priorities[use] for use in active_uses]
        if len(active_ranks) != len(set(active_ranks)):
            raise QgsProcessingException(
                "Choose a different priority rank for each requested "
                "discretionary land use. Unrequested uses can have any rank.")
        order = sorted(active_uses, key=lambda use: priorities[use])
        feedback.pushInfo("Ranked allocation order: " + " -> ".join(order))

        # Read the spatial grid; keep original attributes and geometry.
        cells, positions, grid_pos, area, scores, allocated = {}, {}, {}, {}, {}, {}
        for f in source.getFeatures():
            if feedback.isCanceled():
                return {}
            i = int(f["cell_id"])
            p = (int(f["row_index"]), int(f["col_index"]))
            if i in cells or p in positions:
                raise QgsProcessingException(
                    "Duplicate cell_id or row/column position in input grid.")
            cells[i] = f
            positions[p] = i
            grid_pos[i] = p
            area[i] = float(f["area_acres"])
            if not math.isfinite(area[i]) or area[i] <= 0:
                raise QgsProcessingException(f"Invalid area for cell {i}.")
            try:
                w = int(f["wrrf_allocated"])
                available = float(f["available_acres"])
            except (TypeError, ValueError):
                raise QgsProcessingException(
                    f"Cell {i} has a NULL or invalid WRRF/available acreage value.")
            if w not in (0, 1) or not math.isclose(
                available, 0 if w else area[i], abs_tol=0.00001
            ):
                raise QgsProcessingException(
                    f"Inconsistent WRRF reservation/available acreage at cell {i}.")
            allocated[i] = {"wrrf"} if w else set()
            scores[i] = {}
            for use in uses[1:]:
                try:
                    value = float(f[use])
                    scores[i][use] = value if math.isfinite(value) else 0
                except (TypeError, ValueError):
                    scores[i][use] = 0  # NULL = no usable suitability information.

        if not cells:
            raise QgsProcessingException("The input grid is empty.")
        feedback.pushInfo(f"Input: {len(cells)} cells; {sum(area.values()):.2f} acres.")

        # Four-neighbor adjacency: require a shared edge, not just a corner.
        neighbors = {i: set() for i in cells}
        for i, (r, c) in grid_pos.items():
            for p in [(r + 1, c), (r, c + 1)]:
                j = positions.get(p)
                if j is None:
                    continue
                common = cells[i].geometry().intersection(cells[j].geometry())
                if not common.isEmpty() and common.length() > eps:
                    neighbors[i].add(j)
                    neighbors[j].add(i)

        # Any subset of these three uses may share space, including all three.
        # Every other use is exclusive.
        compatible_uses = {"solar_pv", "meadow", "community"}

        def eligible(i, use):
            if scores[i][use] <= 0 or "wrrf" in allocated[i]:
                return False
            existing = allocated[i]
            if not existing:
                return True
            return use not in existing and (existing | {use}) <= compatible_uses

        def rank(i, use):
            # Better scores first; on ties prefer permitted co-location.
            return (-scores[i][use], -int(bool(allocated[i])), i)

        def connected_block(use, target, minimum, partial=False):
            """Pick one contiguous block, using whole cells."""
            candidates = {i for i in cells if eligible(i, use)}
            remaining = set(candidates)
            components = []
            while remaining:
                seed = min(remaining)
                component = {seed}
                remaining.remove(seed)
                stack = [seed]
                while stack:
                    for j in neighbors[stack.pop()] & remaining:
                        remaining.remove(j)
                        component.add(j)
                        stack.append(j)
                size = sum(area[j] for j in component)
                if size + acreage_tolerance >= minimum:
                    components.append((component, size))

            full = [(group, size) for group, size in components
                    if size + acreage_tolerance >= target]
            if full:
                group, size = min(
                    full, key=lambda pair: min(rank(i, use) for i in pair[0]))
                goal = target
            elif partial and components:
                group, size = max(components, key=lambda pair: pair[1])
                goal = min(target, size)
            else:
                return set()

            seed = min(group, key=lambda i: rank(i, use))
            block = {seed}
            total = area[seed]
            frontier = neighbors[seed] & group
            while total + acreage_tolerance < goal and frontier:
                i = min(frontier, key=lambda j: rank(j, use))
                frontier.remove(i)
                block.add(i)
                total += area[i]
                frontier |= (neighbors[i] & group) - block
            if total + acreage_tolerance < minimum:
                return set()
            return block

        def commit(use, block):
            for i in block:
                allocated[i].add(use)

        def count_acres(use):
            return sum(area[i] for i in cells if use in allocated[i])

        def modules(use, count, module_size):
            complete = 0
            for _ in range(count):
                if feedback.isCanceled():
                    break
                block = connected_block(use, module_size, module_size)
                if not block:
                    break
                commit(use, block)
                complete += 1
            return complete

        # Binary allocations first. WRRF has already been reserved by the model.
        # Wetlands are eligible only where the existing wetland binary equals 1.
        if wetland:
            commit("wetland", {i for i in cells
                              if abs(scores[i]["wetland"] - 1) <= eps
                              and eligible(i, "wetland")})

        # Attempt the required four-acre baseline before discretionary uses.
        n_bess = modules("bess", 1, 4)
        n_osw = 0
        targets = {
            "solar_pv": (solar, 3), "community": (community, 1),
            "meadow": (meadow, 0.5)
        }

        # Stakeholder rank, not a fixed order in the code, determines which
        # discretionary use gets the first opportunity to claim suitable cells.
        for use in order:
            if use == "osw":
                n_osw = modules("osw", osw_mw // 2000, 13.6)
            elif use == "bess":
                # The baseline has already been attempted. Only the requested
                # additional four-acre modules compete with discretionary uses.
                if n_bess == 1:
                    n_bess += modules("bess", int(round(bess_acres / 4)) - 1, 4)
            elif use == "visitor":
                commit("visitor", connected_block("visitor", 0.5, 0.5))
            else:
                target, minimum = targets[use]
                commit(use, connected_block(use, target, minimum, partial=True))

        if feedback.isCanceled():
            return {}

        # Map output: preserve every input cell and add allocation flags.
        fields = QgsFields(source.fields())
        new_fields = [QgsField("allocated_use", QVariant.String, len=100)]
        new_fields.extend(QgsField("a_" + use, QVariant.Int) for use in uses)
        for field in new_fields:
            if field.name() in fields.names():
                raise QgsProcessingException(
                    f"Field {field.name()} already exists; use the Available Land Grid.")
            fields.append(field)
        sink, map_id = self.parameterAsSink(
            parameters, "MAP", context, fields, source.wkbType(), source.sourceCrs())
        if sink is None:
            raise QgsProcessingException("Could not create the allocation map.")

        for i, original in cells.items():
            if feedback.isCanceled():
                return {}
            active = allocated[i]
            label = " + ".join(use for use in uses if use in active) or "unallocated"
            out = QgsFeature(fields)
            out.setGeometry(original.geometry())
            out.setAttributes(original.attributes() + [label] +
                              [int(use in active) for use in uses])
            if not sink.addFeature(out, QgsFeatureSink.FastInsert):
                raise QgsProcessingException("Could not write an allocated cell.")

        # Nonspatial output for scenario comparison.
        summary_fields = QgsFields()
        for name, kind in [
            ("land_use", QVariant.String), ("user_rank", QVariant.Int),
            ("requested_acres", QVariant.Double),
            ("allocated_acres", QVariant.Double), ("shortfall_acres", QVariant.Double),
            ("capacity_mw", QVariant.Double), ("storage_mwh", QVariant.Double)
        ]:
            summary_fields.append(QgsField(name, kind))
        summary, summary_id = self.parameterAsSink(
            parameters, "SUMMARY", context, summary_fields,
            QgsWkbTypes.NoGeometry, QgsCoordinateReferenceSystem())
        if summary is None:
            raise QgsProcessingException("Could not create the allocation summary.")

        actual = {use: count_acres(use) for use in uses}
        request = {"wrrf": 275 if actual["wrrf"] > 0 else 0,
                   "wetland": None, "bess": bess_acres,
                   "osw": (osw_mw // 2000) * 13.6,
                   "visitor": 0.5 if visitor else 0,
                   "solar_pv": solar, "community": community, "meadow": meadow}
        for use in uses:
            wanted = request[use]
            gap = None if wanted is None else max(0, wanted - actual[use])
            if use == "bess":
                gap = max(0, bess_acres - n_bess * 4)
            if use == "osw":
                gap = max(0, request["osw"] - n_osw * 13.6)
            # Do not label rounding-scale deviations as unmet planning targets.
            if gap is not None and gap <= acreage_tolerance:
                gap = 0
            mw = {"bess": n_bess * 120, "osw": n_osw * 2000,
                  "solar_pv": actual["solar_pv"] / 3}.get(use)
            mwh = n_bess * 480 if use == "bess" else None
            record = QgsFeature(summary_fields)
            # user_rank is NULL for binary reservations and an unranked baseline.
            user_rank = priorities.get(use) if use in active_uses else None
            record.setAttributes([use, user_rank, wanted, actual[use], gap, mw, mwh])
            if not summary.addFeature(record, QgsFeatureSink.FastInsert):
                raise QgsProcessingException("Could not write a summary record.")
            feedback.pushInfo(f"{use}: {actual[use]:.2f} acres allocated.")
            if gap is not None and gap > eps:
                feedback.reportError(
                    f"{use}: {gap:.2f} requested acres unmet under this allocation order.",
                    fatalError=False)

        footprint = sum(area[i] for i in cells if allocated[i])
        shared = sum(area[i] for i in cells if len(allocated[i]) > 1)
        feedback.pushInfo(f"Unique occupied footprint: {footprint:.2f} acres.")
        feedback.pushInfo(f"Co-located footprint: {shared:.2f} acres (counted once).")
        feedback.pushInfo(f"Unallocated land: {sum(area.values()) - footprint:.2f} acres.")
        feedback.pushInfo("Solar/BESS capacities are planning estimates; OSW capacity "
                          "counts complete 2000 MW modules. Co-located land uses share acres.")
        return {"MAP": map_id, "SUMMARY": summary_id}
