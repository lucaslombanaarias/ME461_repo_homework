"""Fusion script: load the HW3 lock box parts assembled in place.

Each STL is stored in its printing orientation, so every part gets a
transform that puts it where it sits on the real box. The HS-311 servo
model from Robot3DParts is added too, to check the fit.

Run from Utilities > Scripts and Add-Ins > HW3LockBox > Run.
"""

import os
import traceback

import adsk.core
import adsk.fusion

HERE = os.path.dirname(os.path.abspath(__file__))
CAD_DIR = os.path.normpath(os.path.join(HERE, '..', '..', 'stl'))   # hw3/stl
SERVO_STL = r'C:\lucas16\ME461_repo_homework\Robot3DParts\HS-311-1642818408 Servo Motor.stl'

# (name, file, 3x3 rotation rows, translation in mm). Rotations map the
# print orientation onto the assembled orientation (z up, box corner at 0).
IDENTITY = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
FLIP_X = ((1, 0, 0), (0, -1, 0), (0, 0, -1))        # 180 deg about x (lid prints upside down)
X_MINUS_90 = ((1, 0, 0), (0, 0, 1), (0, -1, 0))     # catch prints lying on its side
X_PLUS_90 = ((1, 0, 0), (0, 0, -1), (0, 1, 0))      # servo model is y-up

PARTS = [
    ('Box', os.path.join(CAD_DIR, 'lockbox_box.stl'), IDENTITY, (0, 0, 0)),
    ('Shelf', os.path.join(CAD_DIR, 'lockbox_shelf.stl'), IDENTITY, (0, 0, 37)),
    ('Lid', os.path.join(CAD_DIR, 'lockbox_lid.stl'), FLIP_X, (0, 80, 73)),
    ('Catch', os.path.join(CAD_DIR, 'lockbox_catch.stl'), X_MINUS_90, (60, 34, 70)),
    ('Arm (locked)', os.path.join(CAD_DIR, 'lockbox_arm.stl'), IDENTITY, (34, 35, 55.5)),
    ('HS-311 servo', SERVO_STL, X_PLUS_90, (32, 40, 16)),
]

SEE_THROUGH = {'Box': 0.35, 'Lid': 0.35}


def matrix(rot, move_mm):
    m = adsk.core.Matrix3D.create()
    (a, b, c), (d, e, f), (g, h, i) = rot
    tx, ty, tz = (v / 10.0 for v in move_mm)  # Fusion works in cm internally
    m.setWithArray([a, b, c, tx, d, e, f, ty, g, h, i, tz, 0, 0, 0, 1])
    return m


def run(context):
    app = adsk.core.Application.get()
    ui = app.userInterface
    try:
        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(app.activeProduct)
        design.designType = adsk.fusion.DesignTypes.DirectDesignType
        root = design.rootComponent

        missing = []
        for name, path, rot, move in PARTS:
            if not os.path.exists(path):
                missing.append(path)
                continue
            occ = root.occurrences.addNewComponent(matrix(rot, move))
            occ.component.name = name
            bodies = occ.component.meshBodies.add(path, adsk.fusion.MeshUnits.MillimeterMeshUnit)
            if name in SEE_THROUGH:
                for k in range(bodies.count):
                    try:
                        bodies.item(k).opacity = SEE_THROUGH[name]
                    except Exception:
                        pass

        app.activeViewport.fit()
        if missing:
            ui.messageBox('Could not find:\n' + '\n'.join(missing))
    except Exception:
        ui.messageBox('HW3LockBox failed:\n{}'.format(traceback.format_exc()))
