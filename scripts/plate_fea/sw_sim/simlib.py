"""SOLIDWORKS Simulation helpers for one plate body (pywin32, early bound).

Geometry is found by measurement, never by face name: a hole is a cylindrical
face of a given diameter whose axis passes through a given (x, y). The plate
lies in the part's XY plane (P3: z 308.65 to 315.00 mm), so every bore axis is
the global Z.

Units in and out: N, mm, MPa.
"""
from __future__ import annotations

import math
import win32com.client.dynamic as dyn

from swcom import _ole, as_cw, as_sw, cw_mod, open_part

C = cw_mod.constants
SW_SOLID_BODY = 0
MM = 1000.0
MATLIB = r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\lang\english\sldmaterials\solidworks materials.sldmat"
MATERIAL = "6061-T6 (SS)"   # ASSUMED (A14): the team's part carries no material


def fresh_open(sw, path):
    """Close the part if it is open (unsaved: drops any earlier study), then open it."""
    import os
    title = os.path.basename(path)
    if sw.GetOpenDocumentByName(path.replace("/", "\\")) is not None:
        sw.CloseDoc(title)
    return open_part(sw, path)


def dispatch_array(objs):
    """Entities for a Simulation call. A VT_ARRAY|VT_DISPATCH VARIANT failed with
    'Memory is locked' (measured); a plain list of IDispatch is accepted."""
    return [as_sw(o, "IFace2")._oleobj_ for o in objs]


def cosmos(sw):
    obj = sw.GetAddInObject("SldWorks.Simulation")
    if obj is None:
        rc = sw.LoadAddIn(r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\Simulation\cosworks.dll")
        obj = sw.GetAddInObject("SldWorks.Simulation")
        if obj is None:
            raise RuntimeError(f"Simulation add-in did not load (LoadAddIn={rc})")
    # The add-in object exposes no type info, so its CosmosWorks property is read late-bound.
    return as_cw(dyn.Dispatch(obj._oleobj_).CosmosWorks, "ICosmosWorks")


class Plate:
    """The single solid body of an open part, with faces found by geometry."""

    def __init__(self, doc):
        self.doc = doc
        bodies = as_sw(doc, "IPartDoc").GetBodies2(SW_SOLID_BODY, True) or ()
        if len(bodies) != 1:
            raise RuntimeError(f"expected one solid body, found {len(bodies)}")
        self.body = as_sw(bodies[0], "IBody2")
        self.faces = [as_sw(f, "IFace2") for f in self.body.GetFaces()]
        box = self.body.GetBodyBox()
        self.box = [v * MM for v in box]
        self.z_mid = (self.box[2] + self.box[5]) / 2
        self.t = self.box[5] - self.box[2]
        self._cyl = None

    def cylinders(self):
        """[(face, d, x, y)] for every cylindrical face whose axis is Z. Read once:
        each face costs several COM calls, and P3 has 365 faces."""
        if self._cyl is not None:
            return self._cyl
        out = self._cyl = []
        for f in self.faces:
            s = as_sw(f.GetSurface(), "ISurface")
            if s.IsCylinder():
                p = s.CylinderParams
                if abs(abs(p[5]) - 1) < 1e-6:
                    out.append((f, 2 * p[6] * MM, p[0] * MM, p[1] * MM))
        return out

    def hole_faces(self, d, x, y, tol=0.05):
        fs = [f for f, dd, xx, yy in self.cylinders()
              if abs(dd - d) < tol and math.hypot(xx - x, yy - y) < tol]
        if not fs:
            raise RuntimeError(f"no {d} mm hole at ({x}, {y})")
        return fs

    def planar_faces_normal(self, axis: int):
        """Planar faces whose normal is along the given global axis (0 x, 1 y, 2 z)."""
        out = []
        for f in self.faces:
            s = as_sw(f.GetSurface(), "ISurface")
            if s.IsPlane():
                n = s.PlaneParams[0:3]
                if abs(abs(n[axis]) - 1) < 1e-6:
                    out.append(f)
        return out

    @staticmethod
    def face_box(f):
        b = f.GetBox()
        return [v * MM for v in b]


def front_plane(doc):
    """The XY reference plane: force components 1 = X, 2 = Y, 3 = Z (checked by reactions)."""
    feat = as_sw(doc, "IPartDoc").FeatureByName("Front Plane")
    if feat is None:
        raise RuntimeError("no Front Plane")
    return feat


def csys_at(doc, x, y, z, angle_rad):
    """Coordinate system at (x, y, z) mm whose X axis points at angle_rad in the XY plane.

    A bearing load needs its Z axis on the bore axis, and acts along one axis only."""
    fm = as_sw(doc.FeatureManager, "IFeatureManager")
    doc.ClearSelection2(True)
    feat = fm.CreateCoordinateSystemUsingNumericalValues(
        True, x / MM, y / MM, z / MM, True, 0.0, 0.0, angle_rad)
    if feat is None:
        raise RuntimeError("coordinate system failed")
    return feat


class Study:
    """One study on the plate: 6061-T6, the given faces fixed, then loads, mesh, run."""

    def __init__(self, sw, doc, plate, name, fixed, kind=None):
        self.doc, self.plate, self.name = doc, plate, name
        cwdoc = as_cw(cosmos(sw).ActiveDoc, "ICWModelDoc")
        sm = as_cw(cwdoc.StudyManager, "ICWStudyManager")
        kind = C.swsAnalysisStudyTypeStatic if kind is None else kind
        st, err = sm.CreateNewStudy3(name, kind, 0)
        self._ok(st, err, "CreateNewStudy3")
        self.st = as_cw(st, "ICWStudy")
        comp, err = as_cw(self.st.SolidManager, "ICWSolidManager").GetComponentAt(0)
        body, err = as_cw(comp, "ICWSolidComponent").GetSolidBodyAt(0)
        body = as_cw(body, "ICWSolidBody")
        if not body.SetLibraryMaterial(MATLIB, MATERIAL):
            raise RuntimeError("material not set")
        # The library's 6061-T6 carries a plasticity curve. A static study ignores it but
        # stops on a modal message box, for every study, until somebody clicks OK.
        mat = as_cw(body.GetSolidBodyMaterial(), "ICWMaterial")
        mat.ModelType = C.swsMaterialModelTypeLinearElasticIsotropic
        body.SetSolidBodyMaterial(mat._oleobj_._ole)
        mat = as_cw(body.GetSolidBodyMaterial(), "ICWMaterial")
        self.material = {k: mat.GetPropertyByName2(C.swsUnitSI, k)[0] for k in ("EX", "NUXY", "SIGYLD", "DENS")}
        self.material["model"] = mat.ModelType
        self.lbc = as_cw(self.st.LoadsAndRestraintsManager, "ICWLoadsAndRestraintsManager")
        r, err = self.lbc.AddRestraint(C.swsRestraintTypeFixed, dispatch_array(fixed), None)
        self._ok(r, err, "AddRestraint")

    @staticmethod
    def _ok(obj, err, what):
        if obj is None or err:
            raise RuntimeError(f"{what} failed, error {err}")

    def bearing(self, d, x, y, fx, fy):
        """Sinusoidal bearing load (fx, fy) N on the bore at (x, y)."""
        # Exact centre from the face: one rounded to 0.001 mm is refused (error 6).
        x, y = next((xx, yy) for _, dd, xx, yy in self.plate.cylinders()
                    if abs(dd - d) < 0.05 and math.hypot(xx - x, yy - y) < 0.05)
        cs = csys_at(self.doc, x, y, self.plate.z_mid, math.atan2(fy, fx))
        # FirstFace must be an ARRAY: a single face crashed SOLIDWORKS (measured).
        ret = self.lbc.AddBearingLoad(_ole(cs), dispatch_array(self.plate.hole_faces(d, x, y)), 0)
        # makepy wraps this method's (object, error) pair as if it were one object.
        ret = getattr(ret, "_oleobj_", ret)
        bl, err = ret if isinstance(ret, tuple) else (ret, 0)
        self._ok(bl, err, "AddBearingLoad")
        bl = as_cw(bl, "ICWBearingLoad")
        bl.BearingLoadBeginEdit()
        bl.BearingLoadUnit = C.swsUnitSI
        bl.DistributionType = C.swsBearingLoadDistributionTypeSinusoidal
        bl.Direction = 0
        bl.XDirectionValue = math.hypot(fx, fy)
        err = bl.BearingLoadEndEdit()
        if err:
            raise RuntimeError(f"BearingLoadEndEdit error {err}")

    def force_z(self, faces, fz):
        """Total force fz N along global Z, spread over the given faces."""
        f, err = self.lbc.AddForce2(C.swsForceTypeForceOrMoment, C.swsSelectionFaceEdgeVertexPoint,
                                    dispatch_array(faces), front_plane(self.doc))
        self._ok(f, err, "AddForce2")
        f = as_cw(f, "ICWForce")
        f.ForceBeginEdit()
        f.Unit = C.swsUnitSI
        f.SetForceComponentValues2(False, False, True, 0.0, 0.0, fz)
        err = f.ForceEndEdit()
        if err:
            raise RuntimeError(f"ForceEndEdit error {err}")

    def mesh(self, size_mm):
        m = as_cw(self.st.Mesh, "ICWMesh")
        m.Quality = C.swsMeshQualityHigh
        m.MesherType = C.swsMesherTypeStandard
        err = self.st.CreateMesh(C.swsLinearUnitMillimeters, size_mm, size_mm * 0.05)
        if err:
            raise RuntimeError(f"CreateMesh error {err}")
        return m.NodeCount, m.ElementCount

    def run(self):
        err = self.st.RunAnalysis()
        if err:
            raise RuntimeError(f"RunAnalysis error {err}")
        return as_cw(self.st.Results, "ICWResults")
