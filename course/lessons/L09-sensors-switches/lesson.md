Title: Lesson 09: Sensors and switches
Doc-ID: IMC-26
Revision: A
Status: draft
Hazard-Class: low-voltage-dc
Reviewed-By: none
Reviewed-Date: none
---

# Lesson 09: Sensors and switches

Hours: 2

## Learning objectives

- LO-09-1: Identify a limit switch, a proximity sensor, a photoelectric sensor, and a push button
- LO-09-2: Describe how each device detects its target
- LO-09-3: Explain the difference between a normally open and a normally closed contact
- LO-09-4: Test a device on the trainer and record its output state

## Safety

WARNING: Wire the trainer only with the supply switched off. Keep the supply at 24 V DC or less.
- Keep fingers out of the path of the limit switch lever.
- Do not look into a sensor beam from close range.

## Key ideas

- A switch needs a person or a part to move it. A sensor detects a target with no touch.
- A limit switch has a lever. A part pushes the lever and the contact changes state.
- An inductive proximity sensor detects metal at a short range.
- A photoelectric sensor detects a target that blocks or reflects a light beam.
- A normally open contact is open at rest and closes when it acts. A normally closed contact is closed at rest and opens when it acts.
- A sensor output is on or off. A controller input sees the same on or off signal.
- A PLC input reads that on or off signal. This course covers it in general terms only. See plc-trainer-kit for PLC labs.
- Sensing range is the distance at which the sensor switches. Mount a sensor within its range.

## Worked example

Example only. A proximity sensor has a sensing range of 4 mm.

A metal target at 3 mm switches the output on. The meter reads about 24 V.

The target at 5 mm is out of range. The output is off. The meter reads about 0 V.

A normally open contact reads open at rest. When the lever moves, it reads closed.

A normally closed contact does the reverse. If a wire breaks, a normally closed circuit looks the same as an acted sensor, so the break is easy to see as a fault.

## Practice

1. Name the four devices from photos and say what each detects.
2. Draw a normally open and a normally closed contact.
3. Say why a broken wire is easier to spot with a normally closed circuit.
4. List the steps to test a sensor on the trainer.

## References

- Course glossary: 02-glossary.md.
- Lab 09 in this folder.
- PLC labs: see the plc-trainer-kit repository.
