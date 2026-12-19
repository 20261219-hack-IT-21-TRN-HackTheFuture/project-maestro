"""Warehouse digital twin as MJCF + MjSpec. Metres, Z-up, X along the aisles.
Aisle 04 runs along y = 0 from x = 0 to 30. Sorting station with a KUKA cobot at x ~ 35.
Robot meshes: KUKA LBR iiwa 14 and Skydio X2 from MuJoCo Menagerie (see assets/*/LICENSE)."""
from pathlib import Path
import mujoco
import numpy as np

ASSETS = Path(__file__).parent / "assets"
AISLE_LEN, RACK_H = 30.0, 5.0
RACK_ROWS = (-7.6, -2.4, 2.4, 7.6)  # aisles 03 (y=-5), 04 (y=0), 05 (y=5)
BAY = 2.7
GAP_BAY = 3  # bay 3 left empty: cross-aisle where people walk through
WORKER_X = 1.35 + BAY * GAP_BAY
CABLE_X, DRONE_Y, DRONE_Z = 18.0, -1.2, 2.6
STATION_X = 18.0
SHUTTLE_Y = 5.0
ARM_BASE = (35.4, 0.0, 0.75)
CONVEYOR_X = 36.0
STOP_R = 1.0  # floor stop zone around the arm base


def _box(pos, size, mat, extra=""):
    return (f'<geom type="box" size="{size[0]:.3f} {size[1]:.3f} {size[2]:.3f}" '
            f'pos="{pos[0]:.3f} {pos[1]:.3f} {pos[2]:.3f}" material="{mat}" {extra}/>')


def _racks():
    g, rng = [], np.random.default_rng(4)  # fixed seed: same warehouse every run
    for y in RACK_ROWS:
        for k in range(int(AISLE_LEN // BAY)):
            if k == GAP_BAY:
                continue
            xc = 1.35 + BAY * k
            for dx in (-1.3, 1.3):
                for dy in (-0.45, 0.45):
                    g.append(_box((xc + dx, y + dy, RACK_H / 2), (0.05, 0.05, RACK_H / 2), "upright"))
            for z in (0.15, 1.35, 2.55, 3.75):
                g.append(_box((xc, y + 0.45, z), (1.3, 0.04, 0.06), "beam"))
                g.append(_box((xc, y - 0.45, z), (1.3, 0.04, 0.06), "beam"))
                g.append(_box((xc, y, z + 0.07), (1.28, 0.44, 0.012), "deck"))
                for sx in (-0.65, 0.65):
                    if rng.random() < 0.82:
                        h = rng.uniform(0.2, 0.42)
                        g.append(_box((xc + sx, y, z + 0.14), (0.56, 0.42, 0.06), "pallet"))
                        g.append(_box((xc + sx, y, z + 0.2 + h), (0.52 - rng.uniform(0, .08), 0.38, h),
                                      f"carton{rng.integers(3)}"))
    return "\n    ".join(g)


def _building():
    nc = 'contype="0" conaffinity="0"'
    g = [_box((18.5, 0, -0.15), (23.5, 16, 0.15), "slab"),        # warehouse floor slab
         _box((-5.1, 0, 3.0), (0.12, 16, 3.0), "wall")]          # left wall (cutaway: no front walls)
    for x0, x1 in ((-5.2, 30.0), (33.4, 35.6), (39.0, 42.0)):     # back wall with two dock doors
        g.append(_box(((x0 + x1) / 2, 16.1, 3.0), ((x1 - x0) / 2, 0.12, 3.0), "wall"))
    for xc in (31.7, 37.3):
        g.append(_box((xc, 16.1, 4.6), (1.7, 0.12, 1.4), "wall"))
        g.append(_box((xc, 16.15, 1.6), (1.7, 0.06, 1.6), "door"))
        g.append(_box((xc, 15.4, 0.01), (1.7, 0.6, 0.012), "hazard", nc))
    for x in range(-2, 40, 6):
        g.append(_box((x + 1.5, 15.97, 5.0), (1.3, 0.02, 0.35), "window"))
    for y in range(-14, 16, 6):
        g.append(_box((-4.97, y + 1.5, 5.0), (0.02, 1.3, 0.35), "window"))
    g += [_box((37.3, 22.2, 2.25), (1.25, 5.6, 1.35), "trailer"), _box((37.3, 29.1, 1.55), (1.2, 1.25, 1.3), "cab"),
          _box((37.3, 30.36, 2.0), (1.0, 0.02, 0.5), "glass")]
    for wy in (18.6, 19.8, 25.5, 28.6):
        for wx in (36.0, 38.6):
            g.append(f'<geom type="cylinder" size="0.48 0.18" pos="{wx} {wy} 0.18" euler="0 90 0" material="tyre"/>')
    for yc in (-5, 0, 5):                                         # walkway lines along each aisle
        for s in (-1, 1):
            g.append(_box((AISLE_LEN / 2, yc + s * 1.75, 0.003), (AISLE_LEN / 2, 0.04, 0.003), "yellow", nc))
    g.append(_box((AISLE_LEN / 2, -10.6, 0.003), (AISLE_LEN / 2 + 2, 0.6, 0.003), "walkway", nc))
    rng = np.random.default_rng(9)
    for i, (px, py) in enumerate(((27.0, 12.8), (28.5, 12.8), (30.0, 12.8), (27.0, 11.2), (28.5, 11.2))):
        g.append(_box((px, py, 0.07), (0.6, 0.5, 0.07), "pallet"))
        for lz in range(int(rng.integers(1, 4))):
            g.append(_box((px, py, 0.29 + 0.3 * lz), (0.55, 0.45, 0.15), f"carton{(i + lz) % 3}"))
    fx, fy = 23.0, 12.0
    g += [_box((fx, fy, 0.55), (0.55, 0.85, 0.35), "forklift"), _box((fx, fy + 0.3, 1.9), (0.5, 0.45, 0.04), "forklift_dark"),
          _box((fx - 0.45, fy + 0.7, 1.3), (0.03, 0.03, 0.6), "forklift_dark"), _box((fx + 0.45, fy + 0.7, 1.3), (0.03, 0.03, 0.6), "forklift_dark"),
          _box((fx, fy - 0.95, 1.2), (0.45, 0.06, 1.15), "forklift_dark"),
          _box((fx - 0.2, fy - 1.45, 0.08), (0.06, 0.5, 0.03), "forklift_dark"),
          _box((fx + 0.2, fy - 1.45, 0.08), (0.06, 0.5, 0.03), "forklift_dark")]
    for wy in (fy - 0.55, fy + 0.6):
        for wx in (fx - 0.5, fx + 0.5):
            g.append(f'<geom type="cylinder" size="0.22 0.08" pos="{wx} {wy} 0.22" euler="0 90 0" material="tyre"/>')
    g += [_box((-3.6, 0, 0.5), (0.15, 0.5, 0.5), "dock"), _box((-3.44, 0, 0.6), (0.02, 0.3, 0.12), "dock_led")]
    return "\n    ".join(g)


def _station():
    cx, nc = CONVEYOR_X, 'contype="0" conaffinity="0"'
    g = [_box((cx, 0, 0.78), (0.32, 4.5, 0.03), "belt"), _box((cx - 0.34, 0, 0.84), (0.03, 4.5, 0.06), "steel"),
         _box((cx + 0.34, 0, 0.84), (0.03, 4.5, 0.06), "steel")]
    for y in (-4.0, -1.3, 1.3, 4.0):
        g.append(_box((cx, y, 0.38), (0.3, 0.04, 0.38), "steel"))
    for y in (-3.2, -1.6, 0.32, 2.4, 3.8):                          # totes on the belt
        g.append(_box((cx, y, 0.93), (0.25, 0.3, 0.12), "tote"))
    g += [_box((ARM_BASE[0], 0, ARM_BASE[2] / 2), (0.25, 0.25, ARM_BASE[2] / 2), "pedestal"),
          _box((34.75, -0.6, 0.4), (0.4, 0.3, 0.4), "table"), _box((34.75, -0.6, 0.95), (0.22, 0.2, 0.15), "carton0"),
          _box((38.2, 1.9, 0.5), (0.5, 0.35, 0.5), "table")]
    g += [f'<geom name="zone_warn" type="cylinder" size="1.7 0.002" pos="{ARM_BASE[0]} 0 0.004" material="zone_warn" {nc}/>',
          f'<geom name="zone_stop" type="cylinder" size="{STOP_R} 0.003" pos="{ARM_BASE[0]} 0 0.006" material="zone_stop" {nc}/>']
    return "\n    ".join(g)


def _person(name, x, y, yaw, right_arm=True):
    arm_r = '<geom type="capsule" fromto="0 -0.24 1.38 0 -0.27 0.86" size="0.05" material="vest"/>' if right_arm else ""
    return f"""
    <body name="{name}" mocap="true" pos="{x} {y} 0" euler="0 0 {yaw}">
      <geom name="{name}_torso" type="capsule" fromto="0 0 0.98 0 0 1.38" size="0.2" material="vest"/>
      <geom type="box" size="0.205 0.205 0.025" pos="0 0 1.2" material="reflect"/>
      <geom type="sphere" pos="0 0 1.62" size="0.11" material="skin"/>
      <geom type="sphere" pos="0 0 1.69" size="0.115" material="helmet"/>
      <geom type="capsule" fromto="0 0.1 0.92 0 0.11 0.08" size="0.075" material="work"/>
      <geom type="capsule" fromto="0 -0.1 0.92 0 -0.11 0.08" size="0.075" material="work"/>
      <geom type="box" size="0.13 0.06 0.04" pos="0.05 0.11 0.04" material="boot"/>
      <geom type="box" size="0.13 0.06 0.04" pos="0.05 -0.11 0.04" material="boot"/>
      <geom type="capsule" fromto="0 0.24 1.38 0 0.27 0.86" size="0.05" material="vest"/>
      {arm_r}
    </body>"""


def _amr(name, x, y):
    return f"""
    <body name="{name}" pos="{x} {y} 0.16">
      <joint name="{name}_x" type="slide" axis="1 0 0" damping="2"/>
      <geom name="{name}_body" type="box" size="0.46 0.31 0.11" material="amr" mass="60"/>
      <geom type="box" size="0.47 0.32 0.03" pos="0 0 -0.1" material="amr_dark" mass="2"/>
      <geom type="box" size="0.30 0.24 0.012" pos="0 0 0.12" material="amr_dark" mass="1"/>
      <geom type="box" size="0.27 0.21 0.13" pos="-0.02 0 0.26" material="tote" mass="2"/>
      <geom type="cylinder" size="0.05 0.035" pos="0.36 0 0.15" material="lidar" mass="0.4"/>
      <geom name="{name}_led" type="box" size="0.012 0.22 0.02" pos="0.465 0 0.03" material="led" mass="0.1"/>
      <site name="{name}_lidar" pos="0.40 0 0.17"/>
    </body>"""


def _xml():
    mats = dict(slab=".80 .82 .82", wall=".55 .69 .74", window=".75 .87 .93", door=".82 .84 .86", hazard=".96 .76 .1",
                upright=".16 .30 .58", beam=".93 .45 .13", deck=".72 .74 .76", pallet=".62 .47 .30",
                carton0=".80 .62 .42", carton1=".74 .56 .37", carton2=".86 .74 .56", yellow=".97 .78 .1",
                walkway=".35 .62 .40", trailer=".96 .80 .18", cab=".80 .18 .14", glass=".25 .32 .38", tyre=".08 .08 .09",
                forklift=".97 .72 .07", forklift_dark=".18 .19 .21", dock=".30 .32 .35", dock_led=".2 .8 .4",
                belt=".14 .15 .16", steel=".62 .65 .68", tote=".18 .42 .72", pedestal=".33 .35 .38", table=".60 .62 .64",
                cable=".07 .07 .07", tape=".98 .35 .1", amr=".90 .91 .92", amr_dark=".20 .22 .25", lidar=".10 .12 .14",
                led=".58 .64 .72", vest=".86 .93 .18", reflect=".85 .86 .88", work=".16 .21 .33", skin=".86 .67 .52",
                helmet=".97 .97 .95", boot=".1 .1 .1", glove=".95 .45 .15")
    assets = "\n    ".join(f'<material name="{k}" rgba="{v} 1"/>' for k, v in mats.items())
    assets += '\n    <material name="zone_warn" rgba=".96 .70 .1 .30"/><material name="zone_stop" rgba=".86 .24 .24 .35"/>'
    return f"""
<mujoco model="maestro_warehouse">
  <compiler angle="degree"/>
  <option timestep="{1/600:.8f}" gravity="0 0 -9.81" integrator="implicitfast"><flag contact="disable"/></option>
  <visual><global offwidth="1920" offheight="1080"/><quality shadowsize="4096"/></visual>
  <asset>
    {assets}
  </asset>
  <worldbody>
    <light directional="true" pos="10 -10 30" dir="-0.3 0.4 -1" castshadow="true"/>
    <geom name="ground" type="plane" size="60 40 0.1" pos="18 4 -0.3" rgba=".52 .53 .54 1"/>
    {_building()}
    {_racks()}
    {_station()}
    <geom name="inspection_station" type="cylinder" size="0.6 0.004" pos="{STATION_X} 0 0.006" rgba=".02 .71 .83 .5" contype="0" conaffinity="0"/>
    <body name="cable_anchor" pos="{CABLE_X} 0 {DRONE_Z}">
      <geom name="cable" type="capsule" fromto="0 -1.9 0.12 0 -1.2 0" size="0.02" material="cable"/>
      <geom name="cable2" type="capsule" fromto="0 -1.2 0 0 1.9 0.3" size="0.02" material="cable"/>
      <geom type="box" size="0.03 0.12 0.06" pos="0 -1.2 0.15" material="tape"/>
    </body>
    {_amr("rover", 0.0, 0.0)}
    {_amr("shuttle", 30.0, SHUTTLE_Y)}
    <body name="drone" pos="0 {DRONE_Y} {DRONE_Z}">
      <joint name="drone_x" type="slide" axis="1 0 0" damping="0.5"/>
      <geom type="box" size="0.05 0.05 0.02" rgba="0 0 0 0" mass="2"/>
      <geom name="drone_led" type="box" size="0.03 0.06 0.012" pos="0.12 0 -0.07" material="led" mass="0.01"/>
      <site name="drone_depth" pos="0.3 0 0"/>
      <frame name="drone_mount"/>
    </body>
    {_person("worker", WORKER_X, -6.2, 90)}
    {_person("operator", 37.25, 1.3, 180, right_arm=False)}
    <body name="hand" mocap="true" pos="37.13 1.54 0.86">
      <geom name="hand_arm" type="capsule" fromto="0.3 0.1 0.5 0 0 0" size="0.05" material="vest"/>
      <geom name="hand_glove" type="sphere" size="0.06" material="glove"/>
    </body>
    <frame name="arm_mount" pos="{ARM_BASE[0]} {ARM_BASE[1]} {ARM_BASE[2]}"/>
  </worldbody>
  <actuator>
    <velocity name="rover_v" joint="rover_x" kv="900" ctrlrange="-2 2"/>
    <velocity name="shuttle_v" joint="shuttle_x" kv="900" ctrlrange="-2 2"/>
    <velocity name="drone_v" joint="drone_x" kv="60" ctrlrange="-2 2"/>
  </actuator>
</mujoco>
"""


def _frames(body):
    out, f = [], body.first_frame()
    while f is not None:
        out.append(f)
        f = body.next_frame(f)
    b = body.first_body()
    while b is not None:
        out += _frames(b)
        b = body.next_body(b)
    return out


def build_model():
    spec = mujoco.MjSpec.from_string(_xml())
    frames = {f.name: f for f in _frames(spec.worldbody)}
    arm = mujoco.MjSpec.from_file(str(ASSETS / "kuka_iiwa_14" / "iiwa14.xml"))
    arm.meshdir = str(ASSETS / "kuka_iiwa_14" / "assets")
    for k in list(arm.keys):
        arm.delete(k)
    frames["arm_mount"].attach_body(arm.body("base"), "cobot_", "")
    x2 = mujoco.MjSpec.from_file(str(ASSETS / "skydio_x2" / "x2.xml"))
    x2.meshdir = x2.texturedir = str(ASSETS / "skydio_x2" / "assets")
    for item in list(x2.keys) + list(x2.actuators):
        x2.delete(item)
    body = x2.body("x2")
    x2.delete(body.first_joint())
    body.pos = [0, 0, -0.06]
    frames["drone_mount"].attach_body(body, "x2_", "")
    return spec.compile()
