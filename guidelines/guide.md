# MuJoCo Simulation Guidelines — MAESTRO

## 1. Objective

Build an interactive, physics-based warehouse simulation using **MuJoCo** that demonstrates how MAESTRO coordinates heterogeneous robots, detects obstacles, responds to unexpected situations and requests human intervention when necessary.

The simulation should demonstrate a complete warehouse inspection scenario involving:

- An autonomous ground rover.
- An aerial inspection drone.
- A quadruped robot.
- A human warehouse worker.
- Dynamic and static obstacles.
- Simulated LiDAR and depth cameras.
- Human supervision and mission reassignment.
- Real-time robot telemetry.
- Manual and autonomous operation.

> **Project context:** The existing MAESTRO simulation uses a custom Python engine. These guidelines describe the proposed MuJoCo implementation while preserving the existing warehouse scenario and behavior.

---

## 2. Technology Stack

| Component | Technology |
|---|---|
| Physics engine | MuJoCo |
| Programming language | Python 3.12 |
| Scene definition | MJCF XML |
| Numerical computation | NumPy |
| Interactive visualization | MuJoCo Viewer |
| Offscreen rendering | MuJoCo Renderer |
| Robot assets | MuJoCo Menagerie or custom MJCF models |
| Telemetry | JSON / JSONL |
| Communication | WebSocket |
| Operator interface | Existing MAESTRO web console |
| Video export | FFmpeg |
| Automated testing | Python unittest or pytest |

Use the official `mujoco` Python bindings for simulation, model loading, physics stepping and visualization. ([mujoco.readthedocs.io](https://mujoco.readthedocs.io/en/stable/python.html))

---

## 3. Installation

### 3.1. Create a Python virtual environment

```bash
python3.12 -m venv .venv
```

### 3.2. Activate the environment

#### macOS and Linux

```bash
source .venv/bin/activate
```

#### Windows PowerShell

```powershell
.venv\Scripts\Activate.ps1
```

### 3.3. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install mujoco==3.3.7 numpy
```

### 3.4. Verify installation

```bash
python -c "import mujoco; print(mujoco.__version__)"
```

Expected output:

```text
3.3.7
```

### 3.5. Launch the MuJoCo viewer

```bash
python -m mujoco.viewer
```

### 3.6. Load a simulation scene

```bash
python -m mujoco.viewer --mjcf=models/warehouse.xml
```

MuJoCo supports loading MJCF models directly through its standalone viewer. ([mujoco.readthedocs.io](https://mujoco.readthedocs.io/en/stable/python.html))

---

## 4. Proposed Project Structure

```text
project/maestro/mujoco/
├── main.py
├── simulation.py
├── config.json
├── requirements.txt
│
├── models/
│   ├── warehouse.xml
│   ├── scene.xml
│   ├── robots/
│   │   ├── rover.xml
│   │   ├── drone.xml
│   │   └── quadruped.xml
│   ├── humans/
│   │   └── worker.xml
│   └── obstacles/
│       ├── pallet.xml
│       ├── cable.xml
│       └── box.xml
│
├── assets/
│   ├── meshes/
│   ├── textures/
│   └── materials/
│
├── controllers/
│   ├── rover.py
│   ├── drone.py
│   ├── quadruped.py
│   ├── manual.py
│   └── mission.py
│
├── sensors/
│   ├── lidar.py
│   ├── depth.py
│   ├── camera.py
│   └── fusion.py
│
├── scenarios/
│   ├── inspection.py
│   ├── worker_crossing.py
│   ├── blocked_route.py
│   ├── sensor_failure.py
│   └── mission_handoff.py
│
├── interface/
│   ├── server.py
│   ├── telemetry.py
│   └── commands.py
│
├── rendering/
│   ├── camera.py
│   ├── recording.py
│   └── overlays.py
│
├── tests/
│   ├── test_physics.py
│   ├── test_sensors.py
│   ├── test_navigation.py
│   └── test_scenarios.py
│
└── outputs/
    ├── recordings/
    ├── screenshots/
    ├── telemetry/
    └── reports/
```

---

## 5. Simulation Configuration

### 5.1. Physics parameters

Use the following initial configuration.

| Parameter | Recommended value |
|---|---:|
| Gravity | −9.81 m/s² |
| Physics frequency | 600 Hz |
| Physics timestep | 0.00166667 s |
| Controller frequency | 30 Hz |
| Physics steps per controller update | 20 |
| Visualization frequency | 30–60 FPS |
| LiDAR frequency | 30 Hz |
| Depth camera frequency | 30 Hz |
| Browser point-cloud frequency | 6 Hz |
| Default simulation duration | 30 seconds |
| Controller updates per simulation | 900 |
| Physics steps per simulation | 18,000 |
| Real-time factor | 1.0 |
| Coordinate system | Z-up |
| Distance unit | Metres |
| Mass unit | Kilograms |
| Time unit | Seconds |

### 5.2. General physics rules

- Use a fixed physics timestep.
- Separate physics updates from rendering updates.
- Maintain deterministic simulation runs.
- Use realistic masses and dimensions.
- Configure friction, damping and collision properties.
- Prevent objects from spawning inside each other.
- Apply actuator commands through the physics engine.
- Avoid teleporting dynamically controlled robots.
- Allow the simulation to run without a graphical interface.
- Maintain consistent simulation behavior across different rendering frame rates.

---

## 6. Warehouse Environment

### 6.1. General layout

Build a realistic industrial warehouse containing:

- Concrete flooring.
- Multiple storage aisles.
- Industrial metal shelving.
- Wooden pallets.
- Cardboard boxes.
- Storage containers.
- Warehouse pillars.
- Loading areas.
- Overhead infrastructure.
- Industrial lighting.
- Floor markings.
- Pedestrian crossing zones.
- Robot charging stations.
- Clearly numbered aisles.

### 6.2. Proposed dimensions

| Element | Dimensions |
|---|---|
| Warehouse length | 40 m |
| Warehouse width | 20 m |
| Warehouse height | 8 m |
| Main aisle length | 30 m |
| Main aisle width | 11.6 m |
| Storage rack height | 5 m |
| Pedestrian crossing width | 2 m |
| Ground inspection station | X = 18 m |

### 6.3. Coordinate conventions

| Axis | Direction |
|---|---|
| X | Forward along the aisle |
| Y | Lateral movement |
| Z | Vertical movement |

### 6.4. Initial positions

Preserve the coordinates used by the existing MAESTRO scenario where applicable.

| Entity | X | Y | Z |
|---|---:|---:|---:|
| Rover | 0.0 | 0.0 | Ground |
| Drone | 0.0 | −3.8 | 2.6 |
| Quadruped | 28.0 | 3.8 | Ground |
| Worker | 10.2 | −4.8 | Ground |
| Overhead cable | 18.0 | −3.8 | 2.6 |
| Inspection station | 18.0 | 0.0 | Ground |
| Left storage racks | Variable | 5.8 | Ground |
| Right storage racks | Variable | −5.8 | Ground |

### 6.5. Warehouse layout

```text
                    WAREHOUSE — AISLE 04

   ┌──────────────────────────────────────────────────────┐
   │                  STORAGE RACKS                       │
   ├──────────────────────────────────────────────────────┤
   │                                                      │
   │                              ← QUADRUPED             │
   │                                                      │
   │                  ↑                                   │
   │  ROVER ──────── WORKER ─────── INSPECTION ────────→  │
   │                  ↑                STATION            │
   │                                                      │
   │  DRONE ─────────────────────── OVERHEAD CABLE         │
   │                                                      │
   ├──────────────────────────────────────────────────────┤
   │                  STORAGE RACKS                       │
   └──────────────────────────────────────────────────────┘

   X = 0 m          X = 10.2 m       X = 18 m      X = 30 m
```

---

## 7. Robot Models

### 7.1. Ground Rover

The rover should represent an autonomous mobile robot used for warehouse inspection.

#### Physical characteristics

- Four-wheel or differential-drive configuration.
- Industrial chassis.
- Realistic wheel-ground contact.
- Front-mounted LiDAR.
- Front-facing RGB camera.
- Depth camera.
- Status indicator lights.
- Visible wheel rotation.

#### Behavioral requirements

- Follow assigned routes.
- Maintain a configurable cruising speed.
- Detect obstacles using simulated sensors.
- Reduce speed when approaching an obstruction.
- Stop before reaching an occupied area.
- Resume movement when the route becomes clear.
- Accept mission reassignment.
- Support manual operation.
- Report its current operational state.

#### Initial configuration

| Parameter | Value |
|---|---:|
| Cruising speed | 1.15 m/s |
| Reduced speed | 0.45 m/s |
| Acceleration | 0.9 m/s² |
| Braking deceleration | 1.5 m/s² |
| LiDAR range | 9 m |
| LiDAR rays | 181 |
| LiDAR field of view | 180° |
| LiDAR mounting height | 0.42 m |
| Route preview distance | 6 m |

---

### 7.2. Inspection Drone

The drone should represent an indoor aerial inspection robot.

#### Physical characteristics

- Quadcopter configuration.
- Four visible rotors.
- Realistic body mass and inertia.
- Forward-facing depth sensor.
- Inspection camera.
- Visible orientation indicators.

#### Behavioral requirements

- Follow the assigned aerial inspection route.
- Maintain the assigned simulated altitude.
- Detect overhead obstructions.
- Hold position when the route becomes unavailable.
- Report the obstruction to MAESTRO.
- Wait for an operator decision.
- Allow the remaining inspection task to be reassigned.

#### Initial configuration

| Parameter | Value |
|---|---:|
| Nominal altitude | 2.6 m |
| Cruising speed | 1.25 m/s |
| Lateral position | −3.8 m |
| Reference sensor range | 9 m |
| Reference holding clearance | 1.925 m |
| Reference obstruction position | X = 18 m |

---

### 7.3. Quadruped Robot

The quadruped should represent an independent warehouse inspection robot.

#### Physical characteristics

- Four articulated legs.
- Realistic joint constraints.
- Visible feet and ground contact.
- Industrial inspection body.
- Simulated onboard camera.

#### Behavioral requirements

- Walk along its assigned inspection route.
- Maintain a stable gait.
- Continue independent operations while other robots encounter obstacles.
- Report position and operational status.
- Remain within its assigned inspection area.

#### Initial configuration

| Parameter | Value |
|---|---:|
| Initial X position | 28 m |
| Initial Y position | 3.8 m |
| Walking speed | 0.8 m/s |
| Direction | Negative X |

Clearly distinguish scripted locomotion from physics-based locomotion in the demonstration.

---

## 8. Human Worker

The warehouse worker should behave as an independent moving actor.

### 8.1. Visual requirements

- Human-scale proportions.
- High-visibility safety vest.
- Industrial work clothing.
- Natural walking animation.
- Articulated arms and legs.
- Realistic contact with the floor.

### 8.2. Behavioral requirements

- Walk across the rover’s planned route.
- Enter and leave the simulated sensor field.
- Follow a configurable crossing trajectory.
- Support different crossing times.
- Allow the scenario to run without a worker.
- Remain independent of the rover controller.

### 8.3. Default crossing configuration

| Parameter | Value |
|---|---:|
| Crossing position | X = 10.2 m |
| Initial lateral position | Y = −4.8 m |
| Final lateral position | Y = 4.8 m |
| Walking speed | 0.8 m/s |
| Centreline crossing | 9 seconds |

### 8.4. Available scenarios

- Worker crossing at 9 seconds.
- Worker crossing at 9.5 seconds.
- Worker crossing at a randomized time.
- Worker standing in the aisle.
- Multiple workers crossing.
- Empty aisle.

---

## 9. Sensor Simulation

### 9.1. LiDAR

Implement a simulated planar LiDAR attached to the rover.

#### Requirements

- Generate 181 measurement rays.
- Cover a 180° forward field of view.
- Measure distances up to 9 metres.
- Update at 30 Hz.
- Detect warehouse geometry and moving obstacles.
- Return valid measurements in the robot coordinate frame.
- Transform measurements into world coordinates when required.
- Visualize detected points.
- Support configurable measurement noise.
- Support simulated sensor interruptions.

### 9.2. Depth cameras

Implement three simulated depth cameras.

| Camera | Position |
|---|---|
| Camera 01 | Fixed warehouse viewpoint |
| Camera 02 | Opposite warehouse viewpoint |
| Camera 03 | Rover-mounted camera |

Each camera should provide:

- RGB image.
- Depth image.
- Camera position.
- Camera orientation.
- Camera intrinsic parameters.
- Timestamp.
- Validity mask.

Use a starting resolution of **176 × 104 pixels** per depth camera to preserve the performance characteristics of the existing MAESTRO prototype.

### 9.3. Point-cloud fusion

The perception pipeline should:

1. Capture depth measurements.
2. Remove invalid measurements.
3. Convert depth pixels into 3D coordinates.
4. Transform points into the warehouse coordinate system.
5. Combine measurements from all cameras.
6. Remove redundant points when necessary.
7. Publish the resulting point cloud.
8. Update the operator visualization.

### 9.4. Sensor integrity

- Keep simulated ground truth separate from sensor measurements.
- Use sensor measurements for autonomous decisions.
- Use ground truth for evaluation and debugging.
- Clearly label simulated object classifications.
- Record missing or invalid measurements.
- Include sensor timestamps in telemetry.

---

## 10. Robot State Machine

Every robot must expose a clearly defined operational state.

| State | Description |
|---|---|
| `IDLE` | Waiting for a mission |
| `READY` | Prepared to execute a mission |
| `GO` | Following the assigned route |
| `SLOW` | Moving at reduced speed |
| `STOP` | Executing a stop |
| `HOLD` | Maintaining position |
| `BLOCKED` | Assigned route is unavailable |
| `WAITING_APPROVAL` | Waiting for an operator decision |
| `REASSIGNED` | Receiving an updated mission |
| `INSPECTING` | Performing an inspection |
| `MANUAL` | Under operator control |
| `COMPLETED` | Mission completed |
| `SENSOR_FAILURE` | Required sensor data is unavailable |
| `ERROR` | Unexpected simulation condition |

### State transition diagram

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> READY
    READY --> GO

    GO --> SLOW
    SLOW --> STOP
    STOP --> SLOW
    SLOW --> GO

    GO --> BLOCKED
    BLOCKED --> HOLD
    HOLD --> WAITING_APPROVAL

    WAITING_APPROVAL --> REASSIGNED
    REASSIGNED --> INSPECTING
    INSPECTING --> COMPLETED

    GO --> SENSOR_FAILURE
    SENSOR_FAILURE --> STOP

    GO --> MANUAL
    MANUAL --> IDLE

    GO --> COMPLETED
    COMPLETED --> IDLE
```

---

## 11. Autonomous Navigation

### 11.1. General requirements

- Assign every robot a route.
- Represent routes using configurable waypoints.
- Continuously evaluate simulated sensor measurements.
- Update the planned path when conditions change.
- Apply acceleration and braking limits.
- Prevent abrupt changes in velocity.
- Distinguish temporary obstacles from persistent obstructions.
- Maintain independent robot states.
- Record navigation decisions.

### 11.2. Temporary obstacle behavior

When the rover encounters the crossing worker:

1. Detect the approaching obstacle.
2. Reduce the requested velocity.
3. Shorten the displayed planned path.
4. Bring the rover to a controlled stop.
5. Continue receiving sensor measurements.
6. Wait until the route is clear.
7. Resume movement gradually.
8. Record the event.

### 11.3. Persistent obstruction behavior

When the drone encounters the overhead cable:

1. Detect the obstruction.
2. Reduce forward movement.
3. Hold the simulated position.
4. Mark the aerial route as blocked.
5. Notify the operator.
6. Propose an alternative ground inspection.
7. Wait for an explicit operator decision.

---

## 12. Manual Control

Provide a manual control mode through the operator interface.

### 12.1. Proposed keyboard controls

| Key | Action |
|---|---|
| `W` | Move forward |
| `S` | Move backward |
| `A` | Turn left |
| `D` | Turn right |
| `Space` | Stop selected robot |
| `1` | Select rover |
| `2` | Select drone |
| `3` | Select quadruped |
| `M` | Toggle manual mode |
| `P` | Pause simulation |
| `R` | Reset simulation |
| `C` | Change camera |
| `L` | Toggle LiDAR visualization |
| `V` | Toggle 3D depth visualization |
| `T` | Toggle telemetry |
| `Esc` | Exit manual mode |

These are proposed MAESTRO application controls and should be implemented separately from the native MuJoCo viewer shortcuts.

### 12.2. Manual control rules

- Display the currently selected robot.
- Clearly indicate manual mode.
- Apply movement through simulated actuators.
- Stop continuous movement when movement keys are released.
- Stop manual movement when the interface loses focus.
- Keep obstacle constraints active.
- Prevent simultaneous manual and autonomous commands.
- Require an explicit action to resume autonomous operation.
- Record every manual intervention.

---

## 13. Human-in-the-Loop Mission Reassignment

The central MAESTRO demonstration should show how a single human supervises multiple robots.

### 13.1. Default operator request

> Maestro, check aisle four.

### 13.2. Mission workflow

```mermaid
flowchart TD
    A[Operator requests aisle inspection]
    B[MAESTRO creates inspection mission]
    C[Rover starts inspection]
    D[Drone starts inspection]
    E[Quadruped continues patrol]
    F[Worker crosses rover route]
    G[Rover stops and waits]
    H[Rover resumes]
    I[Drone detects overhead cable]
    J[Drone holds position]
    K[MAESTRO requests operator decision]
    L{Send rover?}
    M[Rover receives ground inspection task]
    N[Original mission continues]
    O[Ground inspection completed]

    A --> B
    B --> C
    B --> D
    B --> E
    C --> F
    F --> G
    G --> H
    D --> I
    I --> J
    J --> K
    K --> L
    L -->|Approve| M
    L -->|Decline| N
    M --> O
```

### 13.3. Operator notification

```text
DRONE 02 — ROUTE BLOCKED

Location       Aisle 04
Obstacle       Overhead obstruction
Status         Holding position
Ground route   Available

Suggested action
Assign Rover 01 to inspect the ground station.

[ SEND ROVER ]    [ DECLINE ]
```

### 13.4. Approval behavior

When the operator approves:

- Assign the inspection station to the rover.
- Update the rover’s planned route.
- Maintain the drone’s holding state.
- Navigate the rover to the 18 m inspection station.
- Stop the rover.
- Collect 30 stationary LiDAR scans.
- Report the ground inspection result.
- Keep the unresolved aerial obstruction visible.

### 13.5. Decline behavior

When the operator declines:

- Preserve the rover’s original mission.
- Maintain the drone’s holding state.
- Record the operator decision.
- Keep the incomplete aerial inspection visible.
- Avoid reporting the entire inspection as complete.

---

## 14. Default 30-Second Demonstration

Use the existing MAESTRO telemetry as the reference for the MuJoCo scenario.

| Time | Expected event |
|---:|---|
| 0.00 s | Simulation begins |
| 0.00–3.00 s | Establish warehouse environment and robot positions |
| 3.70 s | Display perception interface |
| 3.92 s | Introduce inspection request |
| 4.90 s | Worker enters the forward measurement region |
| 6.03 s | Rover requests reduced speed |
| 7.40 s | Rover requests a stop |
| 7.67 s | Rover reaches zero velocity |
| 9.00 s | Worker crosses the rover centreline |
| 11.30 s | Rover begins moving again |
| 12.00 s | Rover requests cruising speed |
| 12.83 s | Drone holds before the overhead obstruction |
| 16.40 s | MAESTRO requests operator intervention |
| 18.00–21.00 s | Show mission reassignment |
| 21.33 s | Rover reaches the inspection station if approved promptly |
| 22.30 s | Ground inspection completes in the reference approval run |
| 23.00–27.00 s | Display inspection results and remaining issues |
| 27.00–30.00 s | Final warehouse overview and mission summary |

The timing values are reference targets from the existing simulation. Physics-based behavior may produce small timing differences.

---

## 15. Camera System

### 15.1. Required camera views

| Camera | Purpose |
|---|---|
| Warehouse overview | Show the complete environment |
| Top-down | Display routes and robot positions |
| Rover follow | Follow the ground robot |
| Rover first-person | Show onboard perception |
| Drone follow | Follow the aerial robot |
| Drone first-person | Show the aerial inspection |
| Quadruped follow | Show independent movement |
| Worker perspective | Show the crossing event |
| Obstacle close-up | Explain the blocked route |
| Free camera | Allow manual inspection |

### 15.2. Camera guidelines

- Use smooth camera transitions.
- Maintain consistent viewing angles.
- Keep the selected robot visible.
- Avoid clipping through warehouse geometry.
- Avoid excessive camera shake.
- Support orbit, zoom and pan.
- Maintain a readable field of view.
- Keep important interactions visible.
- Allow the operator to return to the overview camera.

### 15.3. Proposed cinematic sequence

| Time | Camera |
|---:|---|
| 0–4 s | Wide warehouse overview |
| 4–7 s | Rover tracking shot |
| 7–10 s | Worker crossing |
| 10–12 s | Rover sensor view |
| 12–16 s | Drone tracking shot |
| 16–19 s | Overhead obstruction close-up |
| 19–23 s | Mission reassignment view |
| 23–27 s | Rover inspection |
| 27–30 s | Wide warehouse overview |

---

## 16. Visual Design

### 16.1. Art direction

The environment should feel like a real European industrial warehouse.

- Realistic industrial materials.
- Neutral concrete flooring.
- Metallic storage racks.
- High-visibility yellow markings.
- Natural proportions.
- Consistent scale.
- Soft industrial lighting.
- Realistic contact shadows.
- Clean and readable robot designs.
- Distinct identities for each robot.

### 16.2. Status colors

| Status | Color | HEX |
|---|---|---|
| Normal operation | Green | `#22C55E` |
| Reduced speed | Amber | `#F59E0B` |
| Stopped | Red | `#EF4444` |
| Waiting for approval | Orange | `#F97316` |
| Manual operation | Blue | `#3B82F6` |
| Inspection | Cyan | `#06B6D4` |
| Completed | Emerald | `#10B981` |
| Inactive | Gray | `#94A3B8` |

### 16.3. Visualization overlays

Provide independently configurable overlays for:

- Robot identifiers.
- Robot speed.
- Current mission.
- Planned routes.
- LiDAR measurements.
- Point clouds.
- Sensor coverage.
- Camera frustums.
- Robot orientation.
- Obstacle locations.
- Inspection stations.
- Operational states.
- Simulation time.
- Event notifications.

---

## 17. Operator Dashboard

The dashboard should provide a complete overview of the simulation.

### 17.1. Main panels

```text
┌─────────────────────────────────────────────────────────────┐
│ MAESTRO       AISLE 04       LIVE       00:12.83     30 Hz  │
├───────────────────────────────────────┬─────────────────────┤
│                                       │ FLEET STATUS        │
│                                       │                     │
│                                       │ Rover 01    GO      │
│                                       │ Drone 02    HOLD    │
│          3D WAREHOUSE VIEW            │ Dog 03      GO      │
│                                       │                     │
│                                       ├─────────────────────┤
│                                       │ ACTIVE ALERTS       │
│                                       │                     │
│                                       │ Overhead obstacle   │
│                                       │ Aisle 04            │
├───────────────────────────────────────┼─────────────────────┤
│                                       │ OPERATOR ACTION     │
│       LIDAR / DEPTH / MAP             │                     │
│                                       │ [ SEND ROVER ]      │
│                                       │ [ DECLINE ]         │
├───────────────────────────────────────┴─────────────────────┤
│ EVENT LOG                                                   │
│ 07.67  Rover stopped                                        │
│ 11.30  Rover resumed                                        │
│ 12.83  Drone holding                                        │
└─────────────────────────────────────────────────────────────┘
```

### 17.2. Dashboard controls

- Start simulation.
- Pause simulation.
- Resume simulation.
- Reset simulation.
- Select scenario.
- Select robot.
- Enable manual mode.
- Switch cameras.
- Display LiDAR.
- Display depth measurements.
- Display planned paths.
- Simulate sensor interruption.
- Approve mission reassignment.
- Decline mission reassignment.
- Export telemetry.
- Record video.

---

## 18. Telemetry

Every simulation update should produce structured telemetry.

### 18.1. Example telemetry format

```json
{
  "simulation_time": 12.833,
  "scenario": "aisle_four",
  "physics_hz": 600,
  "controller_hz": 30,
  "robots": [
    {
      "id": "rover_01",
      "type": "rover",
      "position": [8.673, 0.0, 0.0],
      "speed": 1.15,
      "state": "GO",
      "mission": "inspect_aisle_04",
      "sensor_status": "OK"
    },
    {
      "id": "drone_02",
      "type": "drone",
      "position": [15.6, -3.8, 2.6],
      "speed": 0.0,
      "state": "HOLD",
      "obstacle_distance": 1.925,
      "sensor_status": "OK"
    },
    {
      "id": "quadruped_03",
      "type": "quadruped",
      "position": [17.733, 3.8, 0.0],
      "speed": 0.8,
      "state": "GO",
      "mission": "patrol"
    }
  ],
  "operator_action_required": true
}
```

### 18.2. Required telemetry fields

- Simulation timestamp.
- Physics step.
- Robot identifier.
- Robot type.
- Position.
- Orientation.
- Linear velocity.
- Angular velocity.
- Operational state.
- Active mission.
- Planned route.
- Sensor measurements.
- Sensor availability.
- Detected obstacles.
- Contact events.
- Operator commands.
- Mission completion status.

### 18.3. Export formats

| Format | Purpose |
|---|---|
| JSON | Simulation configuration and summaries |
| JSONL | Continuous telemetry |
| CSV | Performance analysis |
| PNG | Screenshots |
| MP4 | Simulation recording |
| PLY | Point-cloud export |

---

## 19. Simulation Loop

The simulation should use a fixed-step execution loop.

```text
Initialize simulation
    |
Load warehouse model
    |
Load robot models
    |
Initialize sensors
    |
Initialize controllers
    |
Initialize operator interface
    |
Start simulation
    |
    ├── Read operator commands
    ├── Update scenario actors
    ├── Capture sensor measurements
    ├── Update perception
    ├── Evaluate robot states
    ├── Calculate actuator commands
    ├── Execute physics steps
    ├── Collect telemetry
    ├── Publish dashboard updates
    ├── Render visualization
    └── Record simulation results
    |
End simulation
    |
Export results
```

### 19.1. Minimal Python simulation loop

```python
import mujoco as mj

model = mj.MjModel.from_xml_path("models/scene.xml")
data = mj.MjData(model)

physics_hz = 600
controller_hz = 30
duration = 30

model.opt.timestep = 1 / physics_hz

steps_per_update = physics_hz // controller_hz
total_updates = duration * controller_hz

for tick in range(total_updates):
    # Read sensor measurements.

    # Update robot controllers.

    # Apply actuator commands.

    mj.mj_step(
        model,
        data,
        nstep=steps_per_update,
    )

    # Publish telemetry.

print(f"Simulation completed in {data.time:.2f} simulated seconds")
```

MuJoCo supports executing multiple physics steps through the `nstep` argument. ([mujoco.readthedocs.io](https://mujoco.readthedocs.io/en/stable/python.html))

### 19.2. Interactive viewer

```python
import time

import mujoco as mj
import mujoco.viewer

model = mj.MjModel.from_xml_path("models/scene.xml")
data = mj.MjData(model)

model.opt.timestep = 1 / 600

with mujoco.viewer.launch_passive(model, data) as viewer:
    start = time.monotonic()

    for tick in range(900):
        if not viewer.is_running():
            break

        # Update sensors and controllers here.

        mj.mj_step(model, data, nstep=20)

        viewer.sync()

        deadline = start + (tick + 1) / 30
        remaining = deadline - time.monotonic()

        if remaining > 0:
            time.sleep(remaining)
```

On macOS, use `mjpython` when running scripts that use `launch_passive`. ([mujoco.readthedocs.io](https://mujoco.readthedocs.io/en/stable/python.html))

```bash
mjpython main.py
```

On Linux and Windows:

```bash
python main.py
```

---

## 20. Simulation Scenarios

### Scenario 01 — Normal inspection

**Objective:** Verify that all robots can complete their assigned routes.

- Empty warehouse aisle.
- No worker crossing.
- No overhead obstruction.
- All sensors operational.

**Expected result**

- All robots complete their missions.
- No unexpected collisions.
- No unnecessary operator intervention.

### Scenario 02 — Worker crossing

**Objective:** Demonstrate autonomous obstacle response.

- Worker crosses at 9 seconds.
- Rover approaches the crossing.
- Rover slows down and stops.
- Worker clears the route.
- Rover resumes movement.

**Expected result**

- No contact between rover and worker.
- Correct stop and resume behavior.
- Complete event history.

### Scenario 03 — Delayed worker crossing

**Objective:** Verify that robot behavior responds to changing sensor measurements.

- Change crossing time to 9.5 seconds.
- Repeat the inspection.

**Expected result**

- Rover braking behavior changes.
- The worker remains clear of the rover.
- Event timestamps differ from the default scenario.

### Scenario 04 — Blocked aerial route

**Objective:** Demonstrate an unresolved inspection problem.

- Add the overhead cable.
- Start the drone inspection.
- Detect the obstruction.
- Hold the drone position.
- Request an operator decision.

**Expected result**

- Drone remains stationary before the obstruction.
- Dashboard displays the blocked route.
- Operator receives a reassignment proposal.

### Scenario 05 — Approved reassignment

**Objective:** Demonstrate human-supervised coordination.

- Drone route becomes blocked.
- Operator selects **Send rover**.
- Rover receives the inspection task.
- Rover reaches the inspection station.
- Rover performs 30 stationary scans.

**Expected result**

- Ground inspection completes.
- Drone remains in its holding state.
- Operator decision is recorded.

### Scenario 06 — Declined reassignment

**Objective:** Verify operator authority.

- Drone route becomes blocked.
- Operator selects **Decline**.

**Expected result**

- Rover continues its original mission.
- Drone remains stationary.
- Unresolved aerial inspection remains visible.

### Scenario 07 — LiDAR interruption

**Objective:** Verify behavior when sensor data becomes unavailable.

- Interrupt simulated LiDAR measurements for two seconds.
- Observe rover behavior.
- Restore measurements.

**Expected result**

- Rover enters a controlled stop.
- Dashboard reports sensor interruption.
- Movement resumes only after valid measurements and route clearance.

### Scenario 08 — Manual operation

**Objective:** Demonstrate operator intervention.

- Select the rover.
- Enable manual mode.
- Issue movement commands.
- Stop the rover.
- Return to autonomous mode.

**Expected result**

- Manual commands are reflected in simulated movement.
- Current control mode remains visible.
- Autonomous commands cannot conflict with manual commands.

---

## 21. Performance Requirements

| Metric | Target |
|---|---:|
| Physics frequency | 600 Hz |
| Controller frequency | 30 Hz |
| Interactive rendering | ≥ 30 FPS |
| Real-time factor | Approximately 1.0 |
| Simulation duration | 30 s |
| Telemetry samples | 900 |
| Physics steps | 18,000 |
| Sensor processing budget | < 33.33 ms per controller update |
| Dashboard update rate | 30 Hz |
| Browser point-cloud rate | 6 Hz |
| Unexpected collisions | 0 |
| Invalid numerical states | 0 |
| Missing telemetry samples | 0 |

Measure these independently:

- Physics execution time.
- Sensor processing time.
- Controller execution time.
- Rendering time.
- Network communication time.
- Browser rendering time.
- Total execution time.
- Missed controller deadlines.
- CPU utilization.
- GPU utilization.
- Memory consumption.

---

## 22. Testing and Validation

### 22.1. Physics tests

- [ ] All models load successfully.
- [ ] All initial positions are valid.
- [ ] Gravity behaves consistently.
- [ ] Floor contacts are stable.
- [ ] Robot joints remain within their limits.
- [ ] Objects maintain realistic mass and inertia.
- [ ] No unexpected object penetration occurs.
- [ ] No numerical instability occurs.
- [ ] Robot movement is consistent across repeated runs.

### 22.2. Sensor tests

- [ ] LiDAR detects known obstacles.
- [ ] LiDAR returns expected distances.
- [ ] Depth cameras produce valid measurements.
- [ ] Camera coordinate transformations are correct.
- [ ] Point-cloud fusion is consistent.
- [ ] Sensor interruptions are detected.
- [ ] Missing measurements are handled correctly.
- [ ] Sensor timestamps remain synchronized.

### 22.3. Navigation tests

- [ ] Rover follows its assigned route.
- [ ] Rover reduces speed when required.
- [ ] Rover stops during worker crossing.
- [ ] Rover resumes after clearance.
- [ ] Drone holds before the obstruction.
- [ ] Quadruped continues its independent patrol.
- [ ] Routes update after mission reassignment.
- [ ] Manual and autonomous commands remain mutually exclusive.

### 22.4. Operator interaction tests

- [ ] Inspection requests are accepted.
- [ ] Operator confirmation is required for reassignment.
- [ ] Approval updates the rover mission.
- [ ] Decline preserves the original mission.
- [ ] Expired proposals are handled correctly.
- [ ] Every operator action is logged.
- [ ] Manual operation can be enabled and disabled.
- [ ] The simulation can be paused and reset.

### 22.5. Performance tests

- [ ] Complete 18,000 physics steps.
- [ ] Produce 900 controller updates.
- [ ] Maintain the requested real-time factor.
- [ ] Record missed deadlines.
- [ ] Run without a graphical interface.
- [ ] Export complete telemetry.
- [ ] Repeat the simulation with consistent results.

---

## 23. Video Recording and Presentation

### 23.1. Recording configuration

| Parameter | Value |
|---|---|
| Standard resolution | 1920 × 1080 |
| Optional high resolution | 5120 × 2880 |
| Frame rate | 30 FPS |
| Duration | 30 seconds |
| Total frames | 900 |
| Aspect ratio | 16:9 |
| Video codec | H.264 |
| Container | MP4 |
| Audio | AAC |
| Subtitles | SRT |

### 23.2. Presentation requirements

- Show the warehouse environment immediately.
- Introduce all three robots.
- Display live sensor measurements.
- Show the worker crossing.
- Show the rover stopping.
- Show the rover resuming.
- Show the blocked drone.
- Display the operator decision.
- Show the approved mission reassignment.
- Display the inspection result.
- Clearly label the demonstration as a simulation.

### 23.3. Suggested narration

> One operator. Multiple robots. One coordinated warehouse.
>
> MAESTRO monitors the inspection in real time.
>
> When a worker crosses the aisle, the rover stops and resumes once the path is clear.
>
> An overhead cable blocks the drone.
>
> MAESTRO asks the supervisor whether to send the rover.
>
> The operator approves. The ground inspection continues.
>
> MAESTRO brings human supervision and robotic coordination together.

---

## 24. Implementation Phases

### Phase 1 — Foundation

- [ ] Install MuJoCo.
- [ ] Create the simulation environment.
- [ ] Configure the physics timestep.
- [ ] Build the warehouse.
- [ ] Create the base lighting system.
- [ ] Implement camera controls.
- [ ] Verify headless execution.

### Phase 2 — Robot models

- [ ] Add the rover.
- [ ] Add the drone.
- [ ] Add the quadruped.
- [ ] Configure robot joints.
- [ ] Configure actuators.
- [ ] Validate robot movement.
- [ ] Implement individual robot controllers.

### Phase 3 — Perception

- [ ] Implement simulated LiDAR.
- [ ] Implement RGB cameras.
- [ ] Implement depth cameras.
- [ ] Implement point-cloud reconstruction.
- [ ] Implement sensor fusion.
- [ ] Visualize sensor measurements.

### Phase 4 — Dynamic environment

- [ ] Add the warehouse worker.
- [ ] Implement walking movement.
- [ ] Add the overhead cable.
- [ ] Add configurable obstacles.
- [ ] Implement crossing scenarios.
- [ ] Validate collision behavior.

### Phase 5 — Autonomous behavior

- [ ] Implement waypoint navigation.
- [ ] Implement robot state machines.
- [ ] Implement obstacle response.
- [ ] Implement controlled stopping.
- [ ] Implement route recovery.
- [ ] Implement mission reassignment.

### Phase 6 — Human supervision

- [ ] Integrate the MAESTRO dashboard.
- [ ] Implement telemetry streaming.
- [ ] Implement manual controls.
- [ ] Implement operator approval.
- [ ] Implement operator rejection.
- [ ] Integrate existing voice recognition where available.
- [ ] Implement the event history.

### Phase 7 — Validation and presentation

- [ ] Run all scenarios.
- [ ] Execute automated tests.
- [ ] Measure performance.
- [ ] Validate the 30-second reference scenario.
- [ ] Record demonstration footage.
- [ ] Export telemetry and reports.
- [ ] Prepare the hackathon presentation.

---

## 25. Mandatory Simulation Principles

1. **Physics consistency**  
   Every dynamically simulated robot must obey its configured physical constraints.

2. **Sensor-driven decisions**  
   Autonomous behavior must use simulated sensor measurements.

3. **Reproducibility**  
   Every scenario must support repeatable execution with a configurable random seed.

4. **Human authority**  
   Mission reassignment must respect the operator’s decision.

5. **Transparency**  
   Every autonomous decision must have a visible reason.

6. **Independent robot behavior**  
   One robot encountering an obstruction should allow unaffected robots to continue their assigned tasks.

7. **Observable failures**  
   Sensor interruptions, blocked routes and incomplete missions must remain visible.

8. **Real-time operation**  
   The simulation must report whether it meets its timing targets.

9. **Simulation isolation**  
   All movement commands must remain inside the simulated environment.

10. **Honest demonstration**  
    Clearly identify scripted behavior, simulated measurements, autonomous decisions and operator interventions.

11. **Modularity**  
    Warehouse geometry, robot models, sensors, controllers and visualization must remain independently replaceable.

12. **Validation**  
    Demonstrated behavior must be supported by recorded telemetry and repeatable tests.

---

## 26. Definition of Done

The MuJoCo simulation is complete when:

- [ ] A realistic 3D warehouse is available.
- [ ] Three heterogeneous robots operate simultaneously.
- [ ] A human worker crosses the warehouse aisle.
- [ ] The rover detects the crossing and stops.
- [ ] The rover resumes after the route clears.
- [ ] The drone detects the overhead obstruction.
- [ ] The drone enters a holding state.
- [ ] MAESTRO requests an operator decision.
- [ ] The operator can approve or decline reassignment.
- [ ] The rover can complete the ground inspection.
- [ ] Manual operation is functional.
- [ ] LiDAR visualization is functional.
- [ ] Depth camera visualization is functional.
- [ ] The 3D point cloud is available.
- [ ] Telemetry is displayed in real time.
- [ ] All scenarios can be reset and repeated.
- [ ] The default simulation runs for 30 seconds.
- [ ] All 900 telemetry samples are recorded.
- [ ] Performance metrics are available.
- [ ] Simulation footage can be exported.
- [ ] Automated validation passes.
- [ ] Simulation limitations are documented.

> **Final objective:** Demonstrate that a single human supervisor can understand, monitor and coordinate multiple simulated robots while responding to exceptional situations through a unified MAESTRO interface.

---

## 27. Validation Status

| Component | Status |
|---|---|
| Python 3.12 compatibility | Verified locally |
| MuJoCo 3.3.7 installation | Verified locally |
| Apple Silicon compatibility | Verified locally |
| Minimal physics simulation | Verified locally |
| 600 Hz physics stepping | Verified locally |
| 18,000 physics steps over 30 simulated seconds | Verified locally |
| Existing MAESTRO reference telemetry | Reviewed |
| Complete MuJoCo warehouse implementation | Proposed |
| Full robot models and controllers | Pending implementation |
| Interactive warehouse visualization | Pending implementation |
| Real-time performance of the complete scene | Pending validation |

The installation and a minimal headless physics example were tested successfully. The complete warehouse described above remains an implementation specification. No project files were created or modified for these guidelines.