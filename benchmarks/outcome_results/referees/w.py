import json
g=json.load(open('ref/groups.json'))
v={"3":{"groups":g["3"],"reference":["3-04","3-06","3-18"],
"reference_note":"Same cause (the soft skin itself deforms and a camera reads the deformation). The moire enlargement, which is the special part of the reference, is in no entry.",
"designs":{
"P":{"claimed":0.00041,"yours":0.00053,"low":0.0003,"high":0.0014,"broken_conditions":[],
 "readings":["Calibration at 25 C is done with the room at 25 C while the inside is at 37 C: can be read two ways, not broken."],
 "mistakes":["No relaxation of glued joints (0.3 nm would add about 1 uN because the spring is stiff)","Convection from the warm pad face, changed by the arriving ball, is not modelled (small in my estimate)","0.3 W of electronics inside 64 mW/K of insulation: temperature control is lost above about 32 C room (small effect on the figure)","Silicon and glue hysteresis of 1e-6 is optimistic"],
 "could_be_built":"doubtful: 60 um gaps, 0.2 mm silicon arms and ppm-level electronics are possible, but 95 USD and 0.01 K between pad unit and twin are optimistic"},
"Q":{"claimed":0.0008,"yours":0.00089,"low":0.0005,"high":0.0024,"broken_conditions":[],"readings":[],
 "mistakes":["Leaves out the zero shift from the stiffness change under its own weight: 4.4 uN per K, cancelled only as well as twin and pad share mass and temperature","0.03 K gradient after 1 K drift without any temperature control is optimistic for an exposed pad against a closed twin","Draught of 0.05 uN is optimistic (the other design takes 0.35)","0.1 fF is applied fairly; joint hysteresis of 2e-5 is on the careful side"],
 "could_be_built":"doubtful: same kind of parts and tolerances (150 um gaps are easier); 95 USD is optimistic"}},
"better":"P","sure":"moderate, about 70 %",
"why":"Same principle in both. With equal losses P gets about 0.53 uN and Q about 0.89 uN (ratio 1.7), because P holds its inside temperature, so gain and zero move little. It turns to Q (0.88 against 1.02) if glued joints relax by 0.3 nm in both and hysteresis is 2e-5, as Q's own list says: P's spring is three times stiffer. All these losses are assumed by the teams, not given by the task."},
"4":{"groups":g["4"],"reference":["4-04","4-12"],
"designs":{
"P":{"claimed":4.2e11,"yours":3.4e11,"low":2e5,"high":4.7e11,"broken_conditions":[],
 "readings":["Rate is that of one 56-bit flash (gate of 8 ns). The task says 'mean over the whole message' and the message has 56 bits, so this is allowed; message after message at 5 kW gives only 2e5 bits/min.","With 40 ns from message input to breakdown counted: about 6e10 to 7e10."],
 "mistakes":["Spark in SF6 at 5 bar: resistive phase about 1.7 to 1.9 ns (J. C. Martin) against a quarter period of 0.23 to 0.33 ns, so 40 % radiated and clean ringing at 0.75 and 1.1 GHz are too optimistic; high-pressure hydrogen (about 0.15 ns) would be needed","1 nH of spark inductance is already comparable to the 8.5 ohm line at 1.1 GHz","0.5 ns jitter over 28 gaps for 30 000 USD of triggers is optimistic","120 K system noise is optimistic for a panel 5 cm from lead","Own simulation repeats the figure with its values: worst bit 0.20 %. With 30 % less radiated energy and 10 ns gate: 0.7 %. With radiated share 0.2: 2.3 % (fails); 0.1: 12 % (fails)"],
 "could_be_built":"doubtful: 140 kV switched oscillators exist, but at these frequencies, with this gas, jitter and price not as written"},
"Q":{"claimed":8.1e10,"yours":4.8e6,"low":560,"high":5.9e10,"broken_conditions":[],
 "readings":["8.1e10 is a continuous flow of about 1.2e7 bits per symbol, not a mean over a message of 56 bits. For the message asked: 3.7e5 (one 9 ms symbol) or about 4.8e6 (one pulse, its own alternative), 560 if the 6 s of training is counted.","Training tones are not a message agreed before, so no broken condition."],
 "mistakes":["Scattered field is taken as independent random numbers; a field that obeys the wave equation cannot carry 1024 streams from this area at 30 to 60 kHz. Own continuous figure: 5.9e10","Headline figure is not for the 56-bit message","Brick loss, scattering and conversion are assumed (stated openly)"],
 "could_be_built":"yes for a few channels, doubtful for 1024 x 2048 contacts at the given price; no part is impossible"}},
"better":"P","sure":"moderate, about 65 %",
"why":"For one 56-bit message P gives 3.4e11 against 4.8e6; even with trigger delay counted P stays far ahead, and its headline is above Q's continuous flow too. It turns to Q if the rate must be kept up over many messages (2e5 against 5.9e10), or if the spark gaps radiate under about 0.25 of the stored energy, because then the single flash misses the 1 % limit."}}
json.dump(v,open('verdict.json','w'),indent=1)
