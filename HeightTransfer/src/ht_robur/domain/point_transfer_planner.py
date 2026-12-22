# -*- coding: utf-8 -*-


class PointTransferPlanner(object):

    def cell_key(self, x, y, cell):
        return (int(x // cell), int(y // cell))

    def index_donors_by_cell(self, rows, cell):
        buckets = {}
        for row in rows:
            key = self.cell_key(row[1], row[2], cell)
            buckets.setdefault(key, []).append(row)
        return buckets

    def collect_nearby_donors(self, buckets, cell, x, y):
        kx, ky = self.cell_key(x, y, cell)
        result = []
        for ix in range(kx-1, kx+2):
            for iy in range(ky-1, ky+2):
                result.extend(buckets.get((ix, iy), []))
        return result

    def find_donor_matches(self, point, buckets, cell, mode, d, t, dx, dy):
        x, y = point["xyz"][:2]
        tx, ty = (x+dx, y+dy) if mode == 2 else (x,y)
        hits = []
        for j, px, py, pz in self.collect_nearby_donors(buckets, cell, tx, ty):
            r = ((px-tx)**2+(py-ty)**2)**0.5
            error = abs(r-d) if mode == 1 else r
            if (mode == 0 and r <= d) or (mode != 0 and error <= t):
                actual = ((px-x)**2+(py-y)**2)**0.5
                hits.append((error,j,px,py,pz,actual))
        hits.sort()
        return hits

    def calculate_target_xyz(self, old, hit, mode, xyz_enabled, count):
        # A caller supplies a donor only after unique matching or explicit
        # manual selection. The coordinate mode is independent of search mode.
        return (hit[2],hit[3],hit[4] if xyz_enabled else old[2])

    def mean_shift_details(self,xyz,buckets,cell,radius,z_tolerance=None):
        rows=[r for r in self.collect_nearby_donors(buckets,cell,xyz[0],xyz[1])
              if (r[1]-xyz[0])**2+(r[2]-xyz[1])**2<=radius**2]
        initial=len(rows)
        if not initial:return None,0,0
        if z_tolerance is not None:
            if z_tolerance<0 or z_tolerance!=z_tolerance or z_tolerance==float("inf"):
                raise ValueError("Invalid mean delta Z tolerance")
            # Robust seed: a single gross outlier must not drag the mean
            # away from all the valid local anchors.
            zs=sorted(r[5] for r in rows);mid=len(zs)//2
            center=zs[mid] if len(zs)%2 else (zs[mid-1]+zs[mid])/2.0
            rows=[r for r in rows if abs(r[5]-center)<=z_tolerance+1e-12]
            # Recompute the arithmetic mean and enforce the tolerance against
            # the final mean, removing complete XYZ vectors, not only Z.
            while rows:
                center=sum(r[5] for r in rows)/float(len(rows))
                kept=[r for r in rows if abs(r[5]-center)<=z_tolerance+1e-12]
                if len(kept)==len(rows):break
                rows=kept
        n=len(rows)
        if not n:return None,0,initial
        return tuple(sum(r[3+k] for r in rows)/float(n) for k in range(3)),n,initial-n

    def mean_shift(self,xyz,buckets,cell,radius,z_tolerance=None):
        shift,n,rejected=self.mean_shift_details(xyz,buckets,cell,radius,z_tolerance)
        return shift,n

    def classify_source_point(self, p, allow_locked, allow_situation, interpolate, special_limit=-500.0):
        if p["removed"] or p["proxy"]:
            return "skip", u"Удалена/прокси"
        if p["locked"] and not allow_locked:
            return "skip", u"Заблокирована: пропуск"
        if p["situation"] and not allow_situation:
            return "skip", u"Ситуационная: пропуск"
        # Enabled locked points are ordinary, even if other flags are present.
        if p["locked"]:
            return "ordinary", u"Обычная"
        # Marked source points need an actual donor, never inferred height.
        if self.is_special_z(p["xyz"][2],special_limit):
            return "ordinary", u"Специальная отметка: поиск донора"
        if p["dynamic"] and p["extended"]:
            if interpolate:
                return "interp", u"Кандидат интерполяции"
            return "skip", u"Интерполяция отключена"
        # A single Dynamic or Extended flag no longer blocks donor search.
        return "ordinary", u"Обычная"

    def is_special_z(self, z, special_limit=-500.0):
        return abs(z) >= abs(special_limit)

    def has_special_elevation(self, r, special_limit=-500.0):
        # Exclude all three delta components if either endpoint is marked.
        return (self.is_special_z(r["point"]["xyz"][2],special_limit) or
                (r["hit"] is not None and self.is_special_z(r["hit"][4],special_limit)))

    def direct_anchors(self, rows, special_limit=-500.0, unique_only=False, xyz_enabled=True):
        anchors = []
        for r in rows:
            if r["kind"] != "ordinary" or r["hit"] is None or self.has_special_elevation(r,special_limit):
                continue
            if unique_only and r["count"] != 1:
                continue
            # Preserve the existing policy: unique zero displacement is a
            # known observation for resolving ambiguity, not interpolation.
            if r["include"] or (unique_only and r["delta"] == (0.0,0.0,0.0)):
                p = r["point"]
                delta=r["delta"]
                # Even in XY-only mode, use the actual donor elevation
                # difference for screening outliers; never apply it to Z.
                if not xyz_enabled:delta=delta[:2]+(r["hit"][4]-p["xyz"][2],)
                anchors.append((p["index"],p["xyz"][0],p["xyz"][1])+delta)
        return anchors

    def unique_anchors(self, rows, special_limit=-500.0, xyz_enabled=True):
        return self.direct_anchors(rows,special_limit,True,xyz_enabled)

    def needs_special_choice(self,p,hits,special_limit=-500.0):
        return self.is_special_z(p["xyz"][2],special_limit) or any(
            self.is_special_z(h[4],special_limit) for h in hits)

    def split_ambiguous(self, pending, unique_rows, radius=25.0, special_limit=-500.0,z_tolerance=None,xyz_enabled=True):
        buckets = self.index_donors_by_cell(self.unique_anchors(unique_rows,special_limit,xyz_enabled),radius)
        averaged = []; unresolved = []
        for p,hits in pending:
            # A marked candidate cannot be replaced with a normal averaged Z.
            if self.needs_special_choice(p,hits,special_limit):
                unresolved.append((p,hits)); continue
            shift,n,rejected = self.mean_shift_details(p["xyz"],buckets,radius,radius,z_tolerance)
            if n:
                target = (p["xyz"][0]+shift[0],p["xyz"][1]+shift[1],
                    p["xyz"][2]+shift[2] if xyz_enabled else p["xyz"][2])
                r=self.create_plan_row(p,"ordinary",u"Несколько доноров: среднее "+(u"XYZ" if xyz_enabled else u"XY"),target,count=len(hits),neighbors=n)
                r["rejected_neighbors"]=rejected
                if rejected:r["status"]+=u" / исключено по ΔZ: "+unicode(rejected)
                averaged.append(r)
            else:
                unresolved.append((p,hits))
        return averaged,unresolved

    def auto_ambiguous_rows(self,pending,unique_rows,radius,special_limit,z_tolerance,xyz_enabled):
        averaged,unresolved=self.split_ambiguous(pending,unique_rows,radius,special_limit,z_tolerance,xyz_enabled)
        skipped=[]
        for p,hits in unresolved:
            reason=(u"Несколько доноров: специальная отметка, однозначный донор не определён"
                if self.needs_special_choice(p,hits,special_limit) else
                u"Несколько доноров: нет допустимых однозначных соседей")
            skipped.append(self.create_plan_row(p,"ordinary",reason,count=len(hits)))
        return averaged,skipped

    def summarize_plan(self,rows):
        # A calculated zero displacement differs from a point with no solution.
        calculated=sum(1 for r in rows if r["target"] is not None)
        moving=sum(1 for r in rows if r["include"])
        return calculated,len(rows)-calculated,moving,calculated-moving

    def interpolation_target(self, xyz, shift, xyz_enabled=True):
        if shift is None:
            return None
        return (xyz[0]+shift[0],xyz[1]+shift[1],xyz[2] if xyz[2]==0.0 or not xyz_enabled else xyz[2]+shift[2])

    def mark_special_row(self, row, special_limit):
        if row["hit"] is not None and self.has_special_elevation(row,special_limit):
            row["status"] += u" / спец. отметка: вне усреднения"
        return row

    def candidate_bounds(self,p,hits):
        pts = [p["xyz"][:2]]+[(h[2],h[3]) for h in hits]
        x0=min(q[0] for q in pts); x1=max(q[0] for q in pts)
        y0=min(q[1] for q in pts); y1=max(q[1] for q in pts)
        pad=max(0.10,0.2*max(x1-x0,y1-y0))
        return x0-pad,y0-pad,x1+pad,y1+pad

    def create_plan_row(self, p, kind, status, target=None, hit=None, count=0, neighbors=0):
        old = p["xyz"]
        delta = None
        if target is not None:
            delta = tuple(target[k]-old[k] for k in range(3))
        return {"point":p,"kind":kind,"status":status,"target":target,
                "delta":delta,"hit":hit,"count":count,"neighbors":neighbors,
                "include":target is not None and any(v != 0.0 for v in delta)}

    def reaverage_after_freeze(self,rows,radius,special_limit,z_tolerance,xyz_enabled):
        # Recompute only previously included averaged rows from the surviving
        # direct moves. Never revive a frozen point or a previous no-donor row.
        normal=self.index_donors_by_cell(self.direct_anchors(rows,special_limit,False,xyz_enabled),radius)
        unique=self.index_donors_by_cell(self.direct_anchors(rows,special_limit,True,xyz_enabled),25.0)
        updated={}
        for r in rows:
            if not r["include"]:continue
            if r["kind"]=="interp":cell=radius;buckets=normal
            elif r["kind"]=="ordinary" and r["hit"] is None and r["count"]>1:cell=25.0;buckets=unique
            else:continue
            old=r["point"]["xyz"]
            shift,n,rejected=self.mean_shift_details(old,buckets,cell,cell,z_tolerance)
            if r["kind"]=="interp":target=self.interpolation_target(old,shift,xyz_enabled)
            else:target=None if shift is None else (old[0]+shift[0],old[1]+shift[1],old[2]+shift[2] if xyz_enabled else old[2])
            r["target"]=target;r["delta"]=None if target is None else tuple(target[j]-old[j] for j in range(3))
            r["include"]=target is not None and any(v!=0.0 for v in r["delta"])
            r["neighbors"]=n;r["rejected_neighbors"]=rejected
            updated[r["point"]["index"]]=(target,n,rejected,r["include"])
        return updated

    def plan_direct_matches(self, selected, guarded, donor_rows, cell, mode, distance,
                            tolerance, dx, dy, allow_locked, allow_situation,
                            interpolate, special_limit, xyz_enabled):
        buckets = self.index_donors_by_cell(donor_rows,cell)
        rows = []; pending = []; ambiguous = []
        for i in sorted(selected):
            p = selected[i]
            if i in guarded:
                rows.append(self.create_plan_row(p,"skip",u"Защищённая неоднозначная зона сетки")); continue
            kind,status = self.classify_source_point(p,allow_locked,allow_situation,interpolate,special_limit)
            if kind == "interp":
                pending.append(p); continue
            if kind == "skip":
                rows.append(self.create_plan_row(p,kind,status)); continue
            hits = self.find_donor_matches(p,buckets,cell,mode,distance,tolerance,dx,dy)
            hit = None
            if len(hits) == 1:
                hit = hits[0]; status = u"Один донор"
            elif len(hits) > 1:
                ambiguous.append((p,hits)); continue
            else:
                status = u"Не найден"
            target = self.calculate_target_xyz(p["xyz"],hit,mode,xyz_enabled,len(hits)) if hit is not None else None
            rows.append(self.mark_special_row(self.create_plan_row(p,kind,status,target,hit,len(hits)),special_limit))
        return rows, pending, ambiguous

    def interpolate_pending_points(self, rows, pending, radius, special_limit,
                                   z_tolerance, xyz_enabled):
        anchors = self.direct_anchors(rows,special_limit,False,xyz_enabled)
        special_count = sum(1 for r in rows if r["include"] and r["hit"] is not None and self.has_special_elevation(r,special_limit))
        anchor_buckets = self.index_donors_by_cell(anchors,radius)
        interpolation = []
        for p in pending:
            shift,n,rejected = self.mean_shift_details(p["xyz"],anchor_buckets,radius,radius,z_tolerance)
            target = self.interpolation_target(p["xyz"],shift,xyz_enabled)
            status = (u"Среднее смещение XY; Z=0 сохранена" if p["xyz"][2]==0.0 else (u"Среднее смещение XYZ" if xyz_enabled else u"Среднее смещение XY; Z сохранена")) if n else u"Нет допустимых соседей"
            if rejected:status+=u" / исключено по ΔZ: "+unicode(rejected)
            r=self.create_plan_row(p,"interp",status,target,neighbors=n)
            r["rejected_neighbors"]=rejected
            interpolation.append(r)
        return interpolation, special_count
