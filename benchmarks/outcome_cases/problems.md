# Problem 1

**Wanted result.** A thin flat plate receives a sudden burst of heat on a small patch. Nobody knows in advance where the patch will be. Keep the centre of the patch as cool as possible during the first seconds.

**Conditions**
- Plate: 100 mm x 100 mm x 0.5 mm, horizontal. Conductivity 35 W/(m K), heat capacity per volume 3.0 MJ/(m3 K). The lower face and the edges lose no heat.
- Burst: 86 W, uniform over a square of 30 mm x 30 mm, constant for 60 s. The patch can be anywhere at least 20 mm from the edge, and the design must be the same for every position.
- At the start everything is at 25 C. The pressure is 1 atm.
- Available: 100 mL of clean water, at rest, that covers the plate with 10 mm. The water may be used, changed or left out.
- You may add at most 3 g of any other material that can be bought today, and at most 1 W of electrical power (mean over the 60 s). Everything must fit in 40 mm above the plate.
- Not allowed: outside supply of cold fluid, starting temperatures under 25 C, a mass of more than 3 g apart from the water, permanent damage to the plate.
- The design must work for at least 10 bursts, with 10 min between them. Material that is used up may be replaced between bursts within the same 3 g for each burst.

**Number to improve.** Temperature of the plate at the centre of the patch, in C, as a mean over the time from 10 s to 20 s after the start of the burst, for the worst position of the patch. Less is better.

**Data**
- Reference with only the still water: 107 C. It was calculated in two dimensions with the heat flux to the water h dT, h = 1240 (dT/50)^(1/3) W/(m2 K), a layer of water of 10 mm that heats up locally, and 10 000 W/(m2 K) more for the part of the plate temperature above 105 C.
- Water: density 990 kg/m3, 4180 J/(kg K), 0.64 W/(m K), viscosity 5.5e-7 m2/s, expansion 4.6e-4 1/K, latent heat 2.26 MJ/kg.

# Problem 2

**Wanted result.** Take mechanical power from a stream of sea water whose speed changes all the time, so that the force along the stream on the supporting structure changes as little as possible, without losing mean power.

**Conditions**
- The machine works on a circle of 20 m in diameter, in water 40 m deep, density 1025 kg/m3, 4 to 14 C.
- Speed of the stream, in m/s, with t in s, from 0 to 600 s, equal over the whole circle: u(t) = 2.5 + sum of a sin(2 pi f t + p), with (a, f, p) = (0.20, 0.01, 0), (0.17, 0.023, 1.1), (0.14, 0.05, 2.3), (0.12, 0.11, 3.9), (0.10, 0.23, 5.0), (0.08, 0.47, 0.7).
- Life: 20 years. A visit for maintenance is possible once every 5 years.
- Not allowed: electronics, motors or lubricated joints in the parts that the stream moves, apart from one main shaft; knowledge of the future speed; a mean power taken from the grid of more than 1 % of the mean power produced.
- Mean power of at least 1050 kW over the 600 s. Mean force not above 815 kN.

**Number to improve.** Standard deviation of the force along the stream divided by its mean, in %, over the 600 s. Less is better.

**Data**
- Reference: a machine of fixed shape that always works at its best point, with force 0.5 rho A 0.8 u^2 and power 0.5 rho A 0.42 u^3. It gives a mean force of 812 kN, a mean power of 1085 kW and a number of 19.3 %.
- Limit for the power coefficient in an open stream: 0.593. For an ideal machine with induction a: power coefficient 4a(1-a)^2, force coefficient 4a(1-a).

# Problem 3

**Wanted result.** A soft pad touches an object at an unknown point. Report the normal force with the least error, for very light contacts.

**Conditions**
- Pad: contact face of 20 mm x 20 mm. The whole unit fits in 40 mm x 40 mm x 60 mm. The object is a rigid ball of 10 mm in diameter.
- Softness: at 100 mN the pad must yield at least 0.5 mm, and the first 2 mm under its surface must be of a material with a Young's modulus under 1 MPa.
- Forces from 5 to 100 mN. The point of contact can be anywhere in the central square of 15 mm x 15 mm and is not known.
- Room temperature from 15 to 35 C, with a drift of 1 K between the last zero and the reading. At least 20 readings per second.
- At most 3 W and 100 USD in parts. No part may be fixed to the object. One calibration of the unit is allowed, at 25 C.
- Not allowed: weighing of the object by another instrument, means over more than 0.2 s.

**Number to improve.** Mean absolute error of the reported force, in mN, over 20 forces evenly spaced from 5 to 100 mN at each of 25 points on a 5 x 5 grid over the central square, with reading noise, hysteresis and the drift of 1 K included. Less is better.

**Data**
- Soft silicone rubber: modulus 0.05 to 1 MPa, Poisson's ratio 0.49, change of modulus 0.2 % per K, expansion 3e-4 1/K, hysteresis 2 % of the reading for a good grade.
- Typical noise of cheap readings (one standard deviation, 20 readings per second): capacitance 0.1 fF; resistance 1e-5 of the value; magnetic field 0.3 uT; air pressure 0.5 Pa; position of a mark in a picture 0.05 picture elements; frequency of a tone 1e-5 of the value; light power on a photodiode 1e-4 of the value.

# Problem 4

**Wanted result.** Pass a message of 56 bits from one closed room to another, with nothing that goes through the wall between them, although the wall was built to stop messages.

**Conditions**
- The closest distance between any part of the sender and any part of the receiver is 0.7 m, with the wall between them.
- Sender: inside a space of 3 m x 3 m x 8 m (height), total mass of at most 3000 kg, mean electrical power of at most 5 kW.
- Receiver: at most 1 m3, 100 kg and 1 kW, at 20 C outside. The price of each side is at most 200 000 USD.
- Wall: 300 mm of brick (1900 kg/m3) and 100 mm of lead. The same lead surrounds the whole receiver room. What the wall does to each path:
  - electric and magnetic fields of every frequency, 0 Hz included: amplitude divided by 1e9;
  - sound and vibration, also through the floor and the ground: amplitude divided by 1e4;
  - heat: 0.01 W/(m2 K), with a delay of more than 1 h;
  - for any other path, calculate what the wall materials do.
- People stay in both rooms: at most 1 uSv/h from the design, outside a closed sender housing.
- Not allowed: holes, cables, people or objects that go from room to room, a message agreed before.
- Both sides may have clocks that agree within 0.1 s.

**Number to improve.** Bits per minute that pass with a probability of error of at most 1 % for each bit, before any correction code, as a mean over the whole message. More is better.

**Data**
- Noise inside the receiver room: vibration 1e-5 m/s2 per root Hz from 0.1 to 100 Hz; magnetic field 100 pT per root Hz under 1 Hz; ionizing background 100 counts per second in a detector of 1 kg of sodium iodide without shield, 5 counts per second behind the lead.
- Stiffness of the floor under the sender: 1e9 N/m.
- Attenuation of lead for photons of 1.3 MeV: 0.65 1/cm; of brick: 0.11 1/cm.
- For a binary signal with a distance d between its two levels and Gaussian noise s, the probability of error is 0.5 erfc(d / (2 sqrt(2) s)).

# Problem 5

**Wanted result.** Take the water out of wet cotton cloth, with as little electrical energy as possible, and leave that water as a liquid in a tank.

**Conditions**
- Load: 5.0 kg of cotton (dry mass), in pieces of up to 2 m2 and 0.2 to 1 mm thick, with 3.0 kg of clean water in it at the start (60 % of the dry mass). At the end at most 0.35 kg of water may remain (7 % of the dry mass), and no part of the cloth may hold more than 12 %.
- Time: at most 90 min for the full load, with loading and unloading not included.
- The machine fits in 0.6 m x 0.6 m x 0.85 m, in a closed room at 20 C, 60 % relative humidity, 1 atm. It weighs at most 80 kg.
- Only electricity from the grid, at most 2.5 kW. At most 5 % of the water taken out may go into the air of the room. The room may receive heat.
- The cloth may not go above 70 C, may not lose more than 0.1 % of its mass for each use and may not be torn. A tension of 5 MPa in the fibres is safe.
- Not allowed: heat or cold from outside the machine, consumables that must be bought again, stored energy or dried materials that are not restored within the same 90 min.

**Number to improve.** Electrical energy from the grid for the full load divided by the mass of water taken out, in kWh per kg of water, with fans, pumps, drives and losses included. Less is better.

**Data**
- Latent heat of water: 0.68 kWh/kg at 20 C, 0.66 kWh/kg at 50 C. Saturation pressure: 2.34 kPa at 20 C, 12.3 kPa at 50 C, 31.2 kPa at 70 C.
- Heat capacity: cotton 1.3 kJ/(kg K), water 4.18 kJ/(kg K), water vapour 1.9 kJ/(kg K), air 1.0 kJ/(kg K).
- Water held by cotton in equilibrium with air at 20 C: 5 % of the dry mass at 40 % relative humidity, 7 % at 60 %, 10 % at 80 %, about 20 % close to 100 %. Water above about 25 % lies between the fibres and the yarns, in gaps of 1 to 50 um; surface tension 0.072 N/m.
- Typical real efficiencies: small compressors 0.5 to 0.65 of the ideal, small fans 0.4, motors 0.85.

# Problem 6

**Wanted result.** On clear days, give light from the sun to the tables at the back of a deep room that has only one small opening, at the front.

**Conditions**
- Room: 4 m wide (x), 12 m deep (y), 3 m high (z). The only opening is in the front wall (y = 0): the full width of 4 m, from 2.5 m to 3.0 m in height. The other surfaces are closed, with other rooms behind them.
- Tables: horizontal plane at 0.8 m in height, from 8 m to 12 m in depth, full width (16 m2).
- Five positions of the sun, as (elevation, angle to the side of the direction that the front wall faces), in degrees: (25, 0), (45, 0), (65, 0), (40, 45), (20, -50). Direct sun: 80 000 lx on a surface that faces it, from a disc of 0.53 degrees. Uniform sky: 7500 lx on the vertical opening. Ignore light from the ground.
- The same installation must serve all five positions. The change from one to another may take up to 10 min and may be done by the installation, not by a person.
- Space: at most 0.3 m out from the front wall, only in front of the opening (4 m x 0.5 m). Inside, only the 0.4 m under the ceiling, and strips of 0.1 m along the walls. The space between 0.8 m and 2.6 m in height must stay free for people.
- At most 5 W of electrical power (mean), 150 kg in total, 15 years with cleaning once a year. Parts and materials that can be bought today.
- The light on the tables must be the light of the sun and the sky at that moment, with a colour rendering index of at least 90. Not allowed: lamps, change of light into electricity and back, new openings, light taken from outside the 4 m x 0.5 m.
- Each square metre of the tables must get between 0.4 and 2.5 times the mean.

**Number to improve.** Mean illuminance on the 16 m2 of tables, in lx, for the worst of the five positions of the sun, with all losses included. More is better.

**Data**
- Reflection of the room, all diffuse: ceiling 0.85, walls 0.6, floor and tables 0.3. These surfaces may be changed only inside the space allowed above.
- References, calculated by following rays: opening with clear glass only (transmission 0.9): 89 lx in the worst position (65, 0), and 374, 142, 124 and 159 lx in the others. With flat horizontal mirrors in the opening that turn all the light upward (reflection 0.9), and a mirror on the whole ceiling (0.95): 109 lx in the worst position.
- Light that arrives at the opening in the worst position: 82.6 klm. Spread over the tables it would be 5160 lx.
- Typical materials: silver film on polymer, reflection 0.95 to 0.98; polymer film with total internal reflection, 0.99 for each reflection; clear acrylic, absorption 0.02 to 0.1 1/m and index 1.49; uncoated surface of glass or acrylic, 4 % reflected.
