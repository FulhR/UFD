import json,sys
tyre=lambda h:[{"cylinder":["599 mm",f"{2*h-14} mm"],"turn":[0,"90 deg",0]}]
W=['front_left','front_right','rear_left','rear_right']
flex=[f'{p}_{k}' for k in W for p in('tyre','rim','disc','shaft','corner','caliper')]+['flap_front_left','flap_front_right','flap_rear_left','flap_rear_right','wing_left','wing_right','upright_left','upright_right','rack','rack_case','yoke','cover_left','cover_right','web_left','web_right','boot','canopy','skin_upper','skin_lower','cell','inverter','motor.left.flange','motor.right.flange']
R=.3;TR=229.13*8.2*.97;TF=114.5*8.2*.97
loop={"y":"spot.y","x":"spot.x","v":"smooth(sqrt(rate(x)^2 + rate(y)^2), 0.05 s)","want":"if(vt > 0.5, vt * 1 m/s, 999 m/s)","ease":"clamp((want - v) / 2 m/s, 0, 1)","go":"lit * not(stop)",
 "air":"0.5 * 1.2 kg/m3 * cda * v^2",
 "pull_r":"go * ease * min(2 * 1822 N·m / 0.3 m, min(rear_grip, 868 kW / max(v, 1 m/s)))",
 "pull_f":"go * ease * min(min(2 * 911 N·m / 0.3 m, front_grip), max(0 N, 868 kW / max(v, 1 m/s) - pull_r))",
 "power":"(pull_r + pull_f) * v / 0.97","net":"max(0, 1 - air / max(pull_r + pull_f, 1 N))",
 "u":"smooth(bend, 0.12 s)","side":"u * v^2 / 2.8 m / 9.81 m/s^2","push":"max(go * ease * (v > 25 m/s), (abs(side) > 0.35) * (v > 12 m/s))","air_brake":"stop * (v > 12 m/s)","inside":"min(1, abs(side)) * (v > 12 m/s) * not(stop)","clock":"if(go, clock + dt, clock)","t100":"if((t100 < 0.01 s) * (v > 100 km/h), clock, t100)","t200":"if((t200 < 0.01 s) * (v > 200 km/h), clock, t200)"}
def outs():
    o=[]
    for k in W:
        q='pull_r' if 'rear' in k else 'pull_f'
        o+=[{"motor":f"wheel_{k}","speed":"(v * 1.2 + 12 m/s) / 0.3 m * 1 rad","most":f"{q} * net * 0.3 m / 2 * GAIN","when":"go"},
            {"motor":f"wheel_{k}","speed":"0 rpm","most":("900 N·m" if 'rear' in k else "1150 N·m"),"when":"stop"}]
    for s,g in(('left',1),('right',-1)): o.append({"motor":f"motor.{s}.rotor_turn","speed":f"{g} * v / 0.3 m * 8.2 / 60 * 1 rad","most":"40 N·m"})
    # the wing obeys the car: flat in cruise, down force with power or in a bend (the outer half less), brake when braking
    for s,g,c in(('right',1,'(u < 0)'),('left',-1,'(u > 0)')): o.append({"motor":f"wing_{s}_turn","to":f"{g} * max(58 deg * air_brake, 16 deg * push - 6 deg * inside * push * {c})","speed":"220 deg/s","most":"400 N·m"})
    for k in('front','rear'):
      for s in('left','right'): o.append({"motor":f"flap_{k}_{s}_turn","to":"38 deg * max(push, air_brake)","speed":"220 deg/s","most":"60 N·m"})
    # front wheels: u is the wheelbase over the radius of the bend, so that both wheels roll about the same point
    o+=[{"motor":"steer_right","to":"57.3 deg * u + if(u > 0, 0.6 deg, 19 deg) * u^2","speed":"140 deg/s","most":"3000 N·m"},{"motor":"steer_left","to":"57.3 deg * u - if(u > 0, 19 deg, 0.6 deg) * u^2","speed":"140 deg/s","most":"3000 N·m"}]
    return o
WIDE={"sky":"alpine","land":[{"material":"asphalt","beyond":0},{"material":"meadow","beyond":"260 m"}],"scatter":[{"model":["oak_tree","slender_tree"],"path":[["-120 m","-262 m"],["150 m","-262 m"]],"every":"19 m"}]}
import math
RING={f"cono_{i}":{"model":"traffic_cone","at":[f"{4.04+6.5*math.cos(i*math.pi/6):.2f} m",f"{1.25+6.5*math.sin(i*math.pi/6):.2f} m",0]} for i in range(12)}
T={"title":"Try it","show":"world","format":"4.161","physics":8,"result":"simulated",
 "about":"Peso, agarre y potencia calculados. El motor gira 60 veces más despacio. Nada se ha construido.",
 "floor":{"material":"asphalt"},
 "place":{"sky":"alpine","land":[{"material":"meadow","beyond":"9 m"},{"material":"asphalt","path":[[0,"60 m"],[0,"-760 m"]],"width":"14 m"},{"decal":"road_lines","path":[["3.5 m","60 m"],["3.5 m","-760 m"]],"width":"7 m"}],
  "scatter":[{"model":"road_barrier","path":[["8.2 m","30 m"],["8.2 m","-740 m"]]},{"model":["oak_tree","slender_tree"],"path":[["-15 m","30 m"],["-15 m","-740 m"]],"every":"17 m"},{"model":"street_lamp","path":[["9.5 m","20 m"],["9.5 m","-740 m"]],"every":"30 m"}]},
 "design":{"friction":1.6,"flexible":flex,"finish":{"skin_upper":"gloss","skin_lower":"gloss","canopy":"glass","light_front":"glow","light_tail":"glow"},
  "standIns":{**{f'tyre_{k}':tyre(97.5 if 'front' in k else 122.5) for k in W},"skin_upper":[{"box":["700 mm","3000 mm","600 mm"],"at":[0,0,"500 mm"]}],"skin_lower":[],"canopy":[]}},
 "let":{"cda":"CDA m2","rear_grip":"1.17 * 6840 N","front_grip":"1.17 * 3530 N"},
 "actors":{"driver":{"model":"man","size":1.073,"at":["skin_upper",0,"-575 mm","198 mm"],"facing":"-90 deg","pose":"sit_drive","poses":{"sit_drive":{"hips":[0,0,"90 mm"],"chest":["-300 mm",0,"335 mm"],"hand_l":["250 mm","130 mm","440 mm"],"foot_l":["800 mm","90 mm","40 mm"]}}},
  "passenger":{"model":"man","size":1.073,"at":["skin_upper",0,"225 mm","198 mm"],"facing":"-90 deg","pose":"sit_back","poses":{"sit_back":{"hips":[0,0,"90 mm"],"chest":["-300 mm",0,"335 mm"],"hand_l":["230 mm","170 mm","230 mm"],"foot_l":["690 mm","255 mm","95 mm"]}}}},
 "electronics":{"sensors":{"spot":{"track":"skin_upper","from":[0,0,0]}},"loop":loop,"outputs":outs()+[
   {"mark":"Potencia","at":["skin_upper",0,"1250 mm","760 mm"],"text":"{power as power (hp)}","when":"go"},
   {"noise":"whine","spinSpeed":"v / 0.3 m * 8.2 * 1 rad","count":16,"level":"0.6 * go + 0.1 * (v > 1 m/s)"},{"noise":"rush","frequency":"500 Hz","level":"min(0.6, (v / 90 m/s)^2)"}]},
 "readouts":[{"name":"Velocidad","signal":"v","shownAs":"speed (km/h)"},{"name":"Alerón derecho","joint":"wing_right_turn"},{"name":"Rueda delantera","joint":"steer_right"}],
 "scenes":[
  {"title":"Acelerar","duration":"14 s","expect":["travel of design over 100 m","design stays upright"],"inputs":["all.zsize < 1.3 m"],
   "camera":{"from":["52 deg","9 deg"],"at":["skin_upper",0,0,"450 mm"],"span":"7.2 m"},
   "steps":[{"t":"0.6 s","for":"0.1 s","set":"lit","to":1,"button":"Acelerar"},{"t":"0.6 s","for":"0.05 s","set":"stop","to":0},
     {"t":"1.5 s","for":"3 s","camera":{"from":["80 deg","7 deg"]}},{"t":"7 s","for":"0.1 s","set":"stop","to":1,"button":"Frenar"},{"t":"7.2 s","for":"0.1 s","set":"lit","to":0}]},
  {"title":"Tomar curvas","duration":"13 s","expect":["design stays upright","travel of design over 100 m"],"inputs":["all.zsize < 1.3 m"],"place":WIDE,
   "camera":{"from":["38 deg","17 deg"],"at":["skin_upper",0,0,"450 mm"],"span":"7.4 m"},
   "steps":[{"t":"0.4 s","for":"0.05 s","set":"vt","to":19},{"t":"0.5 s","for":"0.1 s","set":"lit","to":1,"button":"Salir"},{"t":"0.5 s","for":"0.05 s","set":"stop","to":0},
     {"t":"2.6 s","for":"0.4 s","set":"bend","to":0.080,"button":"Curva a un lado"},{"t":"4.9 s","for":"0.7 s","set":"bend","to":-0.080,"button":"Curva al otro"},{"t":"8.4 s","for":"0.4 s","set":"bend","to":0},
     {"t":"9.4 s","for":"0.1 s","set":"stop","to":1,"button":"Frenar"},{"t":"9.6 s","for":"0.1 s","set":"lit","to":0}]},
  {"title":"Dar la vuelta","props":RING,"duration":"15 s","expect":["design stays upright"],"inputs":["all.zsize < 1.3 m"],"place":WIDE,
   "camera":{"from":["30 deg","48 deg"],"at":["4.1 m","1 m",0],"span":"17 m"},
   "steps":[{"t":"0.2 s","for":"0.05 s","set":"vt","to":3},{"t":"0.3 s","for":"0.8 s","set":"bend","to":0.69,"button":"Girar del todo"},{"t":"1.3 s","for":"0.1 s","set":"lit","to":1,"button":"Avanzar"},{"t":"1.3 s","for":"0.05 s","set":"stop","to":0},
     {"t":"13.2 s","for":"0.1 s","set":"stop","to":1},{"t":"13.4 s","for":"0.1 s","set":"lit","to":0}]},
  {"title":"Por dentro","duration":"14 s","expect":["travel of design over 60 m","design stays upright"],"inputs":["all.zsize < 1.3 m"],
   "camera":{"from":["58 deg","22 deg"],"at":["skin_upper",0,"100 mm","400 mm"],"span":"6 m"},
   "steps":[{"t":"0.2 s","for":"0.8 s","change":"skin_upper","opacity":0.05},{"t":"0.2 s","for":"0.8 s","change":"canopy","opacity":0.08},{"t":"0.2 s","for":"0.8 s","change":"skin_lower","opacity":0.25},{"t":"0.2 s","for":"0.8 s","change":"burst_shield","opacity":0.12},
     {"t":"0.2 s","for":"0.8 s","change":"motor.right.cover","opacity":0.08},{"t":"0.2 s","for":"0.8 s","change":"motor.right.carbon_plate_low","opacity":0.12},{"t":"0.2 s","for":"0.8 s","change":"motor.right.cap","opacity":0.15},
     {"t":"1.2 s","for":"0.1 s","set":"lit","to":1,"button":"Acelerar"},{"t":"1.2 s","for":"0.05 s","set":"stop","to":0},
     {"t":"2.2 s","for":"1.6 s","camera":{"from":["38 deg","36 deg"],"at":["skin_upper","70 mm","1230 mm","310 mm"],"span":"1.05 m"}},
     {"t":"7 s","for":"0.1 s","set":"stop","to":1,"button":"Frenar"},{"t":"7.2 s","for":"0.1 s","set":"lit","to":0}]},
  {"title":"Abrir la cabina","duration":"8 s","expect":["design stays upright"],"inputs":["all.zsize < 1.3 m"],
   "camera":{"from":["50 deg","20 deg"],"at":[0,"-200 mm","650 mm"],"span":"4.6 m"},
   "steps":[{"t":"0.8 s","for":"2 s","drive":"canopy_open","to":"-70 deg","hold":"999 s","most":"400 N·m","hand":False,"button":"Abrir la cúpula"},{"t":"5 s","for":"2 s","drive":"canopy_open","to":0,"hold":"999 s","most":"400 N·m","hand":False,"button":"Cerrar la cúpula"}]}]}
# the scene's own contact adds a rolling loss of about 2 kN: a gain and more friction make up for it, so that the scene repeats the calculated acceleration of vehicle.py
def write(p,cda,gain='1.2'): open(p,'w').write(json.dumps(T,ensure_ascii=False,indent=1).replace('GAIN',gain).replace('CDA m2',f'{cda} m2'))
if __name__=='__main__': write(*sys.argv[1:])
