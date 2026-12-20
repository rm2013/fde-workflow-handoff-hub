# Building IoT and Network Specification

**Site:** North Harbor Logistics Center · **Building:** B · **Version:** 7.4

## Network Segmentation

Building management systems must remain on VLAN 140.

The tenant analytics gateway is isolated on VLAN 150 and has no route to the BMS controller.

## Sensor Calibration

Cold-aisle sensors are calibrated for a 4°C to 25°C operating range.

Dock-door sensors are calibrated for -20°C to 40°C.

## Telemetry Retention

Telemetry is retained for 30 days in the building gateway and 13 months in the regional data lake.

## Change Window

BMS firmware changes require a facilities engineering ticket and a rollback plan.
