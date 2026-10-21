"""Generate the STL files for the HW3 joystick lock box.

All dimensions are in millimeters. Every part is built from boxes and
45-degree wedges, and each part is already laid out in its printing
orientation, so none of them need supports.

Run with:  python make_lockbox.py
It writes lockbox_*.stl into the hw3/stl folder.

Parts
  box    open-top box with ledges that hold the servo shelf and a hole in
         the back wall for the servo cable
  shelf  plate with a cutout for the HS-311 servo body; the servo hangs
         from it by its mounting tabs, shaft pointing up
  lid    lid with a rim that keeps it centered on the box
  catch  hook that gets glued under the lid; its foot sits under the arm
         when locked, so the lid can't be lifted
  arm    flat bar that gets glued on top of the servo's plastic horn
"""

import os
import struct

# ---------------------------------------------------------------- sizes ---

BOX_X, BOX_Y, BOX_Z = 110.0, 80.0, 70.0    # outside of the box
WALL = 3.0                                 # wall and floor thickness

# HS-311 servo, measured from Robot3DParts/HS-311 Servo Motor.stl
SERVO_BODY_X, SERVO_BODY_Y = 40.0, 20.0    # body footprint
SERVO_TAB_SPAN = 53.0                      # tip to tip of the mounting tabs
SERVO_SHAFT_OFFSET = 10.0                  # shaft is this far from the body center
CLEAR = 0.5                                # gap around the servo body in the cutout

# Where the servo sits in the box (center of its body, box coordinates)
SERVO_CX, SERVO_CY = 32.0, 40.0
SHAFT_X = SERVO_CX + SERVO_SHAFT_OFFSET    # shaft is on the side toward the box center
SHAFT_Y = SERVO_CY

SHELF_T = 4.0                              # shelf thickness
SHELF_BOTTOM_Z = 37.0                      # ledges stop here, shelf rests on them
SHELF_RIGHT_X = 62.0                       # how far the shelf reaches into the box
LEDGE = 4.0                                # ledge width (45 degree wedge)

CABLE_HOLE = (20.0, 34.0, 8.0, 18.0)       # x0, x1, z0, z1 in the back wall

LID_T = 3.0
RIM_H = 8.0                                # rim hangs this far into the box
RIM_T = 2.0
RIM_GAP = 0.4                              # gap between rim and inside of the walls

ARM_LEN = 30.0                             # shaft center to arm tip
ARM_TAIL = 8.0                             # arm extends this far behind the shaft
ARM_W = 10.0
ARM_T = 4.0

# Catch: a [ shape. Flange glued to the lid, post going down, foot under the arm tip.
CATCH_W = 12.0                             # width (along y in the box)
CATCH_POST_T = 4.0
CATCH_FOOT_T = 4.0
CATCH_FLANGE_T = 3.0
CATCH_DROP = 24.0                          # lid underside to bottom of the foot
CATCH_POST_GAP = 4.0                       # gap between arm tip and post
CATCH_FOOT_REACH = 14.0                    # how far the foot reaches in under the arm
CATCH_FLANGE_LEN = 20.0                    # glue pad length

# ------------------------------------------------------------ geometry ---

def cuboid(x0, y0, z0, x1, y1, z1):
    """Triangles of an axis-aligned box, outward facing."""
    p = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [(0, 2, 1), (0, 3, 2),   # bottom
             (4, 5, 6), (4, 6, 7),   # top
             (0, 1, 5), (0, 5, 4),   # y0 side
             (2, 3, 7), (2, 7, 6),   # y1 side
             (1, 2, 6), (1, 6, 5),   # x1 side
             (3, 0, 4), (3, 4, 7)]   # x0 side
    return [(p[a], p[b], p[c]) for a, b, c in faces]


def prism(tri, axis, a0, a1):
    """Extrude a 2D triangle along x or y from a0 to a1.

    For axis 'x' the triangle is given as (y, z) points,
    for axis 'y' it is given as (x, z) points.
    """
    def pt(u, v, a):
        return (a, u, v) if axis == 'x' else (u, a, v)

    (u0, v0), (u1, v1), (u2, v2) = tri
    # make the triangle counter-clockwise in its own plane
    cross = (u1 - u0) * (v2 - v0) - (v1 - v0) * (u2 - u0)
    if cross < 0:
        tri = [tri[0], tri[2], tri[1]]
    A = [pt(u, v, a0) for u, v in tri]
    B = [pt(u, v, a1) for u, v in tri]
    tris = []
    # end caps: the a0 end faces -axis, the a1 end faces +axis.
    # For axis 'y' the (x, z) plane flips handedness, so swap the cap order.
    if axis == 'x':
        tris += [(A[0], A[2], A[1]), (B[0], B[1], B[2])]
    else:
        tris += [(A[0], A[1], A[2]), (B[0], B[2], B[1])]
    for i in range(3):
        j = (i + 1) % 3
        if axis == 'x':
            tris += [(A[i], A[j], B[j]), (A[i], B[j], B[i])]
        else:
            tris += [(A[i], B[j], A[j]), (A[i], B[i], B[j])]
    return tris


def write_stl(path, tris):
    def sub(a, b):
        return (a[0] - b[0], a[1] - b[1], a[2] - b[2])

    with open(path, 'wb') as f:
        f.write(b'HW3 lock box'.ljust(80, b' '))
        f.write(struct.pack('<I', len(tris)))
        for a, b, c in tris:
            u, v = sub(b, a), sub(c, a)
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            length = (n[0] ** 2 + n[1] ** 2 + n[2] ** 2) ** 0.5 or 1.0
            f.write(struct.pack('<3f', *(x / length for x in n)))
            for p in (a, b, c):
                f.write(struct.pack('<3f', *p))
            f.write(b'\0\0')

# --------------------------------------------------------------- parts ---

def box_part():
    t = []
    t += cuboid(0, 0, 0, BOX_X, BOX_Y, WALL)                          # floor
    t += cuboid(0, 0, WALL, BOX_X, WALL, BOX_Z)                       # front wall
    # back wall, built around the cable hole
    hx0, hx1, hz0, hz1 = CABLE_HOLE
    by0 = BOX_Y - WALL
    t += cuboid(0, by0, WALL, hx0, BOX_Y, BOX_Z)
    t += cuboid(hx1, by0, WALL, BOX_X, BOX_Y, BOX_Z)
    t += cuboid(hx0, by0, WALL, hx1, BOX_Y, hz0)
    t += cuboid(hx0, by0, hz1, hx1, BOX_Y, BOX_Z)
    t += cuboid(0, WALL, WALL, WALL, BOX_Y - WALL, BOX_Z)             # left wall
    t += cuboid(BOX_X - WALL, WALL, WALL, BOX_X, BOX_Y - WALL, BOX_Z) # right wall
    # 45 degree ledges under the shelf (front, back, left)
    z1, z0 = SHELF_BOTTOM_Z, SHELF_BOTTOM_Z - LEDGE
    t += prism([(WALL, z0), (WALL, z1), (WALL + LEDGE, z1)], 'x', WALL, SHELF_RIGHT_X)
    t += prism([(BOX_Y - WALL, z0), (BOX_Y - WALL, z1), (BOX_Y - WALL - LEDGE, z1)], 'x', WALL, SHELF_RIGHT_X)
    t += prism([(WALL, z0), (WALL, z1), (WALL + LEDGE, z1)], 'y', WALL + LEDGE, BOX_Y - WALL - LEDGE)
    return t


def shelf_part():
    g = 0.3  # fit gap against the walls
    x0, x1 = WALL + g, SHELF_RIGHT_X
    y0, y1 = WALL + g, BOX_Y - WALL - g
    cx0 = SERVO_CX - SERVO_BODY_X / 2 - CLEAR
    cx1 = SERVO_CX + SERVO_BODY_X / 2 + CLEAR
    cy0 = SERVO_CY - SERVO_BODY_Y / 2 - CLEAR
    cy1 = SERVO_CY + SERVO_BODY_Y / 2 + CLEAR
    t = []
    t += cuboid(x0, y0, 0, x1, cy0, SHELF_T)      # front strip
    t += cuboid(x0, cy1, 0, x1, y1, SHELF_T)      # back strip
    t += cuboid(x0, cy0, 0, cx0, cy1, SHELF_T)    # left of cutout
    t += cuboid(cx1, cy0, 0, x1, cy1, SHELF_T)    # right of cutout
    return t


def lid_part():
    # printed upside down: top face on the bed, rim pointing up
    t = cuboid(0, 0, 0, BOX_X, BOX_Y, LID_T)
    a = WALL + RIM_GAP
    bx, by = BOX_X - a, BOX_Y - a
    z0, z1 = LID_T, LID_T + RIM_H
    t += cuboid(a, a, z0, bx, a + RIM_T, z1)
    t += cuboid(a, by - RIM_T, z0, bx, by, z1)
    t += cuboid(a, a + RIM_T, z0, a + RIM_T, by - RIM_T, z1)
    t += cuboid(bx - RIM_T, a + RIM_T, z0, bx, by - RIM_T, z1)
    return t


def catch_part():
    # profile drawn in the print bed plane, extruded up by CATCH_W:
    #   print x = box x (distance from the shaft), print y = height below the lid
    post_x0 = ARM_LEN + CATCH_POST_GAP
    post_x1 = post_x0 + CATCH_POST_T
    t = []
    t += cuboid(post_x1 - CATCH_FLANGE_LEN, 0, 0, post_x1, CATCH_FLANGE_T, CATCH_W)           # glue flange
    t += cuboid(post_x0, CATCH_FLANGE_T, 0, post_x1, CATCH_DROP - CATCH_FOOT_T, CATCH_W)      # post
    t += cuboid(post_x1 - CATCH_FOOT_REACH, CATCH_DROP - CATCH_FOOT_T, 0, post_x1, CATCH_DROP, CATCH_W)  # foot
    # shift so the part starts at x = 0
    shift = post_x1 - max(CATCH_FLANGE_LEN, CATCH_FOOT_REACH)
    return [tuple((p[0] - shift, p[1], p[2]) for p in tri) for tri in t]


def arm_part():
    return cuboid(0, 0, 0, ARM_TAIL + ARM_LEN, ARM_W, ARM_T)


def main():
    here = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'stl'))
    parts = {'box': box_part(), 'shelf': shelf_part(), 'lid': lid_part(),
             'catch': catch_part(), 'arm': arm_part()}
    for name, tris in parts.items():
        path = os.path.join(here, f'lockbox_{name}.stl')
        write_stl(path, tris)
        xs = [p[0] for tri in tris for p in tri]
        ys = [p[1] for tri in tris for p in tri]
        zs = [p[2] for tri in tris for p in tri]
        print(f'{name:6s} {max(xs) - min(xs):6.1f} x {max(ys) - min(ys):6.1f} x {max(zs) - min(zs):6.1f} mm'
              f'  ({len(tris)} triangles)  {path}')


if __name__ == '__main__':
    main()
